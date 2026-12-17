#pragma once

#include "acquisition.hpp"
#include "controller.hpp"
#include "handshake.hpp"

namespace amr {

inline float read_float(const std::uint8_t *source) {
    static_assert(sizeof(float) == 4);
    const auto bits = static_cast<std::uint32_t>(read_be(source, 4));
    float value{};
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

inline void write_float(std::uint8_t *destination, float value) {
    std::uint32_t bits{};
    std::memcpy(&bits, &value, sizeof(bits));
    write_be(destination, 4, bits);
}

enum class Received { ignored, accepted, drive, stop };

class RobotEndpoint {
  public:
    RobotEndpoint(const Key &key, const Id &peer, const Id &controller) : handshake_(key, peer, controller) {}

    Received receive(const Packet &input, const Id &random, std::uint64_t now) {
        Frame frame{};
        if (!inspect(frame, input.bytes.data(), input.size))
            return Received::ignored;
        if (frame.kind == Kind::hello_init) {
            Packet challenge{};
            if (!handshake_.challenge(input.bytes.data(), input.size, random, now, challenge))
                return Received::ignored;
            return enqueue(challenge, true);
        }
        if (frame.kind == Kind::hello_confirm) {
            if (!handshake_.confirm(input.bytes.data(), input.size, now))
                return Received::ignored;
            controller_.bind(handshake_.epoch());
            queues_.clear();
            controller_.inputs(health_.fresh(now));
            sequence_ = 0;
            observations_.fill(0);
            force_health_ = true;
            return Received::stop;
        }
        if (!active() || frame.epoch != handshake_.epoch() ||
            !decode(frame, input.bytes.data(), input.size, handshake_.key()))
            return Received::ignored;
        return command(frame, random, now);
    }

    void tick(std::uint64_t now) {
        controller_.inputs(health_.fresh(now));
        controller_.tick(now);
        if (active() && (force_health_ || now >= next_health_)) {
            force_health_ = false;
            next_health_ = now + 100;
            publish_health(now);
        }
    }

    bool next(Packet &out) { return queues_.next(out); }
    DriveOutput output() const { return controller_.output(); }
    DriveState state() const { return controller_.state(); }
    void motor_fault() {
        controller_.motor_fault();
        force_health_ = true;
    }
    void stale(std::size_t stream) { health_.lost(stream); }

    void scan(const Scan &scan, std::uint64_t now) {
        health_.seen(0, now);
        if (!active() || observations_[0] == UINT32_MAX)
            return;
        const auto sequence = ++observations_[0];
        std::array<std::uint8_t, 375> payload{};
        payload[0] = 1;
        write_be(payload.data() + 1, 8, now * 1000000);
        write_be(payload.data() + 9, 4, sequence);
        payload[14] = 2;
        for (std::size_t sector = 0; sector < 2; ++sector) {
            payload[13] = sector;
            for (std::size_t i = 0; i < 180; ++i)
                write_be(payload.data() + 15 + i * 2, 2, scan[sector * 180 + i]);
            publish(Kind::observation, payload, sequence);
        }
    }

    template <std::size_t N>
    void sample(std::size_t stream, const std::array<float, N> &values, std::uint64_t now) {
        if (stream < 1 || stream > 2 || N != (stream == 1 ? 4 : 6))
            return;
        if (!std::all_of(values.begin(), values.end(), [](float value) { return std::isfinite(value); })) {
            health_.lost(stream);
            return;
        }
        health_.seen(stream, now);
        if (!active() || observations_[stream] == UINT32_MAX)
            return;
        std::array<std::uint8_t, 9 + N * 4> payload{};
        payload[0] = stream + 1;
        write_be(payload.data() + 1, 8, now * 1000000);
        for (std::size_t i = 0; i < N; ++i)
            write_float(payload.data() + 9 + 4 * i, values[i]);
        publish(Kind::observation, payload, ++observations_[stream]);
    }

    static constexpr auto queue_bytes() { return sizeof(SendQueues); }

  private:
    bool active() const { return handshake_.epoch() != Id{}; }

    Received enqueue(const Packet &packet, bool control) {
        if (queues_.push(packet, control))
            return Received::accepted;
        controller_.motor_fault();
        return Received::stop;
    }

    template <std::size_t N>
    void publish(Kind kind, const std::array<std::uint8_t, N> &payload, std::uint32_t sequence) {
        Packet packet{};
        if (encode(packet, kind, handshake_.epoch(), sequence, payload.data(), payload.size(),
                   handshake_.key()))
            enqueue(packet, kind != Kind::observation);
    }

    void publish_health(std::uint64_t now) {
        if (sequence_ == UINT32_MAX)
            return;
        std::array<std::uint8_t, 29> payload{};
        write_be(payload.data(), 8, now * 1000000);
        const auto &controller_epoch = handshake_.controller();
        std::copy(controller_epoch.begin(), controller_epoch.end(), payload.begin() + 8);
        for (std::size_t stream = 0; stream < 3; ++stream)
            payload[24 + stream] = health_.status(stream, now);
        payload[27] = static_cast<std::uint8_t>(controller_.state());
        payload[28] = static_cast<std::uint8_t>(controller_.fault());
        publish(Kind::health, payload, ++sequence_);
    }

    void ack(std::uint32_t request, const Id &id = {}) {
        if (sequence_ == UINT32_MAX)
            return;
        std::array<std::uint8_t, 28> payload{};
        write_be(payload.data(), 4, request);
        std::copy(id.begin(), id.end(), payload.begin() + 4);
        write_be(payload.data() + 20, 8, controller_.expiry(id) * 1000000);
        publish(Kind::ack, payload, ++sequence_);
    }

    Received command(const Frame &frame, const Id &random, std::uint64_t now) {
        if (frame.kind == Kind::stop && frame.size == 32 && controller_.stop(frame.epoch, frame.sequence)) {
            ack(frame.sequence);
            return Received::stop;
        }
        if (frame.kind == Kind::drive_permission && frame.size == 32) {
            const auto window = controller_.permission(
                {frame.epoch, read_id(frame.payload), read_id(frame.payload + 16), frame.sequence}, random,
                now);
            if (window != Id{})
                ack(frame.sequence, window);
            return window != Id{} ? Received::accepted : Received::ignored;
        }
        if (frame.kind == Kind::drive && frame.size == 64 &&
            controller_.drive({frame.epoch,
                               read_id(frame.payload),
                               read_id(frame.payload + 16),
                               read_id(frame.payload + 32),
                               frame.sequence,
                               {read_float(frame.payload + 48), read_float(frame.payload + 52)},
                               read_be(frame.payload + 56, 8) / 1000000},
                              now))
            return Received::drive;
        return Received::ignored;
    }

    ServerHandshake handshake_;
    RobotController controller_;
    MotorHealth health_;
    SendQueues queues_;
    std::array<std::uint32_t, 3> observations_{};
    std::uint64_t next_health_{};
    std::uint32_t sequence_{};
    bool force_health_{};
};

static_assert(sizeof(RobotEndpoint) + 2048 + 1024 <= 64 * 1024,
              "Controller static stream buffers exceed the NFR budget");

} // namespace amr
