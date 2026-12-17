#include "acquisition.hpp"
#include "motor_protocol.hpp"

#include <cmath>
#include <cstdio>

#define check(condition)                                                                                     \
    do {                                                                                                     \
        if (!(condition)) {                                                                                  \
            std::fprintf(stderr, "Line %d: %s\n", __LINE__, #condition);                                     \
            return 1;                                                                                        \
        }                                                                                                    \
    } while (false)

static std::array<std::uint8_t, 47> packet(unsigned start, unsigned end) {
    std::array<std::uint8_t, 47> raw{0x54, 0x2c};
    raw[4] = start & 0xff;
    raw[5] = start >> 8;
    raw[42] = end & 0xff;
    raw[43] = end >> 8;
    for (unsigned i = 0; i < 12; ++i) {
        raw[6 + 3 * i] = 0xe8;
        raw[7 + 3 * i] = 3;
        raw[8 + 3 * i] = 100;
    }
    raw.back() = amr::lidar_crc(raw.data(), raw.size() - 1);
    return raw;
}

int main() {
    using namespace amr;
    auto corrupt = packet(0, 1100);
    check(corrupt.back() == 0x78);
    corrupt.back() ^= 2;
    LidarReceiver lidar;
    for (auto b : corrupt)
        check(!lidar.push(b));
    for (unsigned revolution = 0; revolution < 2; ++revolution) {
        for (unsigned angle = 0; angle < 36000; angle += 1200) {
            bool complete = false;
            for (auto b : packet(angle, angle + 1100))
                complete |= lidar.push(b);
            if (revolution && angle == 0) {
                check(complete && lidar.scan()[0] == 1000 && lidar.scan()[359] == 1000);
            } else
                check(!complete);
        }
    }

    Encoder encoder(100, -1);
    check(!encoder.read(10, 1000).valid);
    const auto current = encoder.read(35, 1500);
    check(current.valid && std::abs(current.position + 1.5707963f) < 0.0001f);
    check(std::abs(current.velocity + 3.1415926f) < 0.0001f);

    std::array<std::uint8_t, 14> raw_imu{0xc0, 0, 0, 0, 0x40, 0, 0, 0, 0, 131, 0xff, 0x7d};
    const auto imu = decode_imu(raw_imu);
    check(std::abs(imu[0] - 0.0174533f) < 0.0001f && std::abs(imu[1] + 0.0174533f) < 0.0001f);
    check(std::abs(imu[3] + 9.80665f) < 0.0001f && std::abs(imu[5] - 9.80665f) < 0.0001f);

    SendQueues queues;
    Packet telemetry{}, control{};
    telemetry.bytes[0] = 11;
    telemetry.size = 1;
    control.bytes[0] = 99;
    control.size = 1;
    for (unsigned value = 0; value < 33; ++value) {
        telemetry.bytes[0] = value;
        check(queues.push(telemetry, false));
    }
    check(queues.push(control, true));
    Packet selected{};
    check(queues.next(selected) && selected.bytes[0] == 99);
    check(queues.next(selected) && selected.bytes[0] == 1);
    check(sizeof(queues) <= 45 * 1024);

    MotorHealth healthy;
    check(!healthy.fresh(100));
    healthy.seen(0, 100);
    healthy.seen(1, 100);
    healthy.seen(2, 100);
    check(healthy.fresh(299));
    check(!healthy.fresh(300));
    healthy.lost(0);
    check(!healthy.fresh(201));
    check(motor_packet(0, 20) == (MotorPacket{5, 106, 0, 100, 0, 20}));
    check(motor_packet(1, -40) == (MotorPacket{5, 109, 0, 100, 0, 40}));
    check(motor_packet(0, 0) == (MotorPacket{5, 110, 0, 0, 0, 0}));
    check(motor_packet(1, 0) == (MotorPacket{5, 111, 0, 0, 0, 0}));
    return 0;
}
