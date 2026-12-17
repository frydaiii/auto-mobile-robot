#pragma once

#include "codec.hpp"

#include <cmath>
#include <limits>

namespace amr {

constexpr float pi = 3.14159265358979323846f;
constexpr std::uint16_t lidar_min_mm = 150, lidar_max_mm = 8000;
using Scan = std::array<std::uint16_t, 360>;

inline std::uint16_t read_le16(const std::uint8_t *bytes) {
    return std::uint16_t(bytes[0]) | (std::uint16_t(bytes[1]) << 8);
}

inline std::uint8_t lidar_crc(const std::uint8_t *bytes, std::size_t size) {
    // LDROBOT LD14 polynomial from the manufacturer's protocol.
    std::uint8_t crc = 0;
    while (size--) {
        crc ^= *bytes++;
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = static_cast<std::uint8_t>((crc << 1) ^ ((crc & 0x80) ? 0x4d : 0));
    }
    return crc;
}

class LidarReceiver {
  public:
    explicit LidarReceiver(int offset_bins = 0) : offset_bins_(offset_bins) {}

    bool push(std::uint8_t byte) {
        if (used_ == 0 && byte != 0x54)
            return false;
        if (used_ == 1 && byte != 0x2c) {
            used_ = byte == 0x54 ? 1 : 0;
            return false;
        }
        packet_[used_++] = byte;
        if (used_ != packet_.size())
            return false;
        used_ = 0;
        if (lidar_crc(packet_.data(), packet_.size() - 1) != packet_.back()) {
            intact_ = false;
            return false;
        }
        const auto first = read_le16(packet_.data() + 4);
        const auto last = read_le16(packet_.data() + 42);
        const unsigned span = (last + 36000u - first) % 36000u;
        if (first >= 36000 || last >= 36000 || span == 0 || span > 4000) {
            intact_ = false;
            return false;
        }
        bool complete = false;
        for (unsigned i = 0; i < 12; ++i)
            complete |= point((first + (span * i + 5) / 11) % 36000u, packet_.data() + 6 + i * 3);
        return complete;
    }

    const Scan &scan() const { return completed_; }

  private:
    bool point(unsigned angle, const std::uint8_t *bytes) {
        bool ready = false;
        if (seen_) {
            const auto gap = (angle + 36000u - prior_) % 36000u;
            if (gap > 500)
                intact_ = false;
            if (angle < prior_ && prior_ - angle > 18000) {
                ready = intact_ && (started_ || first_ <= 100) && count_ >= 60;
                if (ready)
                    completed_ = samples_;
                started_ = true;
                intact_ = true;
                samples_.fill(0);
                count_ = 0;
            }
        } else {
            first_ = angle;
            seen_ = true;
            intact_ = true;
        }
        prior_ = angle;
        const auto range = read_le16(bytes);
        if (range >= lidar_min_mm && range <= lidar_max_mm && bytes[2]) {
            const auto bin = std::size_t((720 + offset_bins_ - int(angle / 100)) % 360);
            auto &old = samples_[bin];
            if (old == 0)
                ++count_;
            old = old == 0 ? range : std::min(old, range);
        }
        return ready;
    }

    std::array<std::uint8_t, 47> packet_{};
    Scan samples_{}, completed_{};
    std::size_t used_{}, count_{};
    unsigned first_{}, prior_{};
    int offset_bins_{};
    bool seen_{}, started_{}, intact_{true};
};

struct EncoderReading {
    bool valid{};
    float position{};
    float velocity{};
};

class Encoder {
  public:
    Encoder(std::uint32_t counts_per_turn, int direction)
        : scale_(counts_per_turn ? (2 * pi * direction) / counts_per_turn : 0) {}

    EncoderReading read(std::int32_t count, std::uint64_t now_ms) {
        if (!started_) {
            started_ = true;
            previous_ = count;
            last_ms_ = now_ms;
            return {};
        }
        if (now_ms <= last_ms_ || scale_ == 0)
            return {};
        const auto delta = std::int64_t(count) - previous_;
        position_ += delta;
        const auto dt = now_ms - last_ms_;
        last_ms_ = now_ms;
        previous_ = count;
        return {true, position_ * scale_, (delta * scale_ * 1000) / dt};
    }

  private:
    std::int64_t position_{};
    std::int32_t previous_{};
    std::uint64_t last_ms_{};
    float scale_{};
    bool started_{};
};

inline std::int32_t imu_signed(const std::uint8_t *bytes) {
    const auto value = static_cast<std::int32_t>(read_be(bytes, 2));
    return value < 32768 ? value : value - 65536;
}

inline std::array<float, 6> decode_imu(const std::array<std::uint8_t, 14> &bytes) {
    std::array<float, 6> result{};
    for (std::size_t axis = 0; axis < 3; ++axis) {
        result[axis] = imu_signed(bytes.data() + 8 + axis * 2) * (pi / (180 * 131));
        result[3 + axis] = imu_signed(bytes.data() + axis * 2) * (9.80665f / 16384);
    }
    return result;
}

class MotorHealth {
  public:
    void seen(std::size_t stream, std::uint64_t now) {
        timestamps_[stream] = now;
        present_[stream] = true;
        invalid_[stream] = false;
    }

    void lost(std::size_t stream) { invalid_[stream] = true; }

    std::uint8_t status(std::size_t stream, std::uint64_t now) const {
        if (invalid_[stream])
            return 3;
        if (!present_[stream])
            return 0;
        return now - timestamps_[stream] < limits_[stream] ? 1 : 2;
    }

    bool fresh(std::uint64_t now) const {
        return status(0, now) == 1 && status(1, now) == 1 && status(2, now) == 1;
    }

  private:
    static constexpr std::array<std::uint64_t, 3> limits_{500, 200, 200};
    std::array<std::uint64_t, 3> timestamps_{};
    std::array<bool, 3> present_{}, invalid_{};
};

template <std::size_t Capacity, std::size_t MaxBytes> class PacketQueue {
  public:
    void clear() { start_ = count_ = 0; }
    bool push(const Packet &packet, bool drop_oldest) {
        if (packet.size > MaxBytes)
            return false;
        if (count_ == Capacity) {
            if (!drop_oldest)
                return false;
            start_ = (start_ + 1) % Capacity;
            --count_;
        }
        auto &slot = slots_[(start_ + count_) % Capacity];
        std::copy_n(packet.bytes.begin(), packet.size, slot.bytes.begin());
        slot.size = packet.size;
        ++count_;
        return true;
    }

    bool pop(Packet &out) {
        if (!count_)
            return false;
        const auto &slot = slots_[start_];
        out.size = slot.size;
        std::copy_n(slot.bytes.begin(), slot.size, out.bytes.begin());
        start_ = (start_ + 1) % Capacity;
        --count_;
        return true;
    }

  private:
    struct Slot {
        std::array<std::uint8_t, MaxBytes> bytes{};
        std::uint16_t size{};
    };
    std::array<Slot, Capacity> slots_{};
    std::size_t start_{}, count_{};
};

class SendQueues {
  public:
    void clear() {
        control_.clear();
        telemetry_.clear();
    }
    bool push(const Packet &packet, bool control) {
        return control ? control_.push(packet, false) : telemetry_.push(packet, true);
    }
    bool next(Packet &out) { return control_.pop(out) || telemetry_.pop(out); }

  private:
    PacketQueue<16, control_packet> control_;
    PacketQueue<32, max_packet> telemetry_;
};

} // namespace amr
