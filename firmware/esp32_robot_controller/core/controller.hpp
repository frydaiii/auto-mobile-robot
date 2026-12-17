#pragma once

#include "codec.hpp"

#include <cmath>

namespace amr {

enum class DriveState : std::uint8_t { stopped, authorized, inhibited };
enum class Fault : std::uint8_t { none, required_input, watchdog, window, motor_driver };

struct DriveOutput {
    float linear{};
    float angular{};
};
struct DriveAuthority {
    Id epoch, session, authorization;
    std::uint32_t sequence{};
};
struct DriveCommand {
    Id epoch, session, authorization, window;
    std::uint32_t sequence{};
    DriveOutput output{};
    std::uint64_t valid_until{};
};
struct ControllerDriveWindow {
    Id id{};
    std::uint64_t expires_at{};
    std::uint32_t last_drive{};
};

class RobotController {
  public:
    static constexpr std::uint64_t watchdog_ms = 250;
    static constexpr std::uint64_t window_ms = 2000;
    static constexpr std::uint64_t renewal_ms = 500;

    void bind(const Id &epoch) {
        clear(DriveState::stopped, Fault::none);
        epoch_ = epoch;
        session_ = authority_ = {};
        last_sequence_ = last_permission_ = last_stop_ = 0;
        last_grant_ = {};
    }

    void inputs(bool fresh) {
        fresh_ = fresh;
        if (!fresh && (state_ == DriveState::authorized || fault_ == Fault::none))
            clear(DriveState::inhibited, Fault::required_input);
    }

    void motor_fault() {
        fresh_ = false;
        clear(DriveState::inhibited, Fault::motor_driver);
    }

    Id permission(const DriveAuthority &request, const Id &id, std::uint64_t now) {
        tick(now);
        if (!fresh_ || request.epoch != epoch_ || epoch_ == Id{} || request.session == Id{} ||
            request.authorization == Id{} || request.sequence == 0 || id == Id{})
            return {};
        const bool same = request.session == session_ && request.authorization == authority_;
        if (same && request.sequence == last_permission_ &&
            (current_.id == last_grant_ || successor_.id == last_grant_))
            return last_grant_;
        if (current_.id != Id{}) {
            // An early renewal can be retried after a newer drive arrived.
            // Only the current authority may use the permission sequence fence.
            if (!same || request.sequence <= last_permission_ || successor_.id != Id{} ||
                now + renewal_ms < current_.expires_at || id == current_.id)
                return {};
            successor_ = {id, now + window_ms, 0};
        } else {
            if (same || request.sequence <= last_sequence_)
                return {};
            current_ = {id, now + window_ms, 0};
            session_ = request.session;
            authority_ = request.authorization;
            state_ = DriveState::authorized;
            fault_ = Fault::none;
        }
        last_permission_ = request.sequence;
        last_sequence_ = std::max(last_sequence_, request.sequence);
        last_grant_ = id;
        return id;
    }

    bool drive(const DriveCommand &command, std::uint64_t now) {
        tick(now);
        if (!fresh_ || command.epoch != epoch_ || command.session != session_ ||
            command.authorization != authority_ || command.sequence <= last_sequence_ ||
            now >= command.valid_until || !std::isfinite(command.output.linear) ||
            !std::isfinite(command.output.angular))
            return false;
        if (command.window != Id{} && command.window == successor_.id) {
            current_ = successor_;
            successor_ = {};
        }
        if (current_.id == Id{} || command.window != current_.id || now >= current_.expires_at ||
            command.sequence <= current_.last_drive)
            return false;
        last_sequence_ = current_.last_drive = command.sequence;
        watchdog_until_ = std::min(now + watchdog_ms, command.valid_until);
        output_ = command.output;
        return true;
    }

    bool stop(const Id &epoch, std::uint32_t sequence) {
        if (epoch != epoch_ || epoch_ == Id{} || sequence == 0)
            return false;
        if (sequence == last_stop_)
            return sequence == last_sequence_;
        if (sequence <= last_sequence_)
            return false;
        last_sequence_ = last_stop_ = sequence;
        clear(state_ == DriveState::inhibited ? state_ : DriveState::stopped, fault_);
        return true;
    }

    void tick(std::uint64_t now) {
        if (watchdog_until_ != 0 && now >= watchdog_until_) {
            clear(DriveState::inhibited, Fault::watchdog);
        } else if (current_.id != Id{} && now >= current_.expires_at) {
            if (successor_.id == Id{} || now >= successor_.expires_at) {
                clear(DriveState::inhibited, Fault::window);
            } else {
                current_ = successor_;
                successor_ = {};
            }
        }
    }

    DriveOutput output() const { return output_; }
    DriveState state() const { return state_; }
    Fault fault() const { return fault_; }
    std::uint64_t expiry(const Id &id) const {
        if (id == current_.id)
            return current_.expires_at;
        return id == successor_.id ? successor_.expires_at : 0;
    }

  private:
    void clear(DriveState state, Fault fault) {
        current_ = successor_ = {};
        watchdog_until_ = 0;
        output_ = {};
        state_ = state;
        fault_ = fault;
    }

    Id epoch_{}, session_{}, authority_{}, last_grant_{};
    ControllerDriveWindow current_{}, successor_{};
    std::uint32_t last_sequence_{}, last_permission_{}, last_stop_{};
    std::uint64_t watchdog_until_{};
    DriveOutput output_{};
    DriveState state_{DriveState::stopped};
    Fault fault_{};
    bool fresh_{};
};

} // namespace amr
