#pragma once

#include "codec.hpp"

namespace amr {

using MotorPacket = std::array<std::uint8_t, 6>;

// MakerEdu MKE-M18 raw protocol. Every nonzero command expires at the
// driver as well, even if a subsequent I2C stop transaction cannot reach it.
inline MotorPacket motor_packet(unsigned channel, int signed_duty) {
    const int duty = std::clamp(signed_duty, -255, 255);
    const auto mode = duty == 0 ? 110 + channel : 106 + 2 * channel + (duty < 0);
    const auto speed = static_cast<std::uint32_t>(duty < 0 ? -duty : duty);
    MotorPacket packet{5, static_cast<std::uint8_t>(mode)};
    write_be(packet.data() + 2, 4, (duty == 0 ? 0 : 100u << 16) | speed);
    return packet;
}

}  // namespace amr
