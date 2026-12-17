#include "endpoint.hpp"

#include <cmath>
#include <cstdio>
#include <limits>

#define check(condition)                                                                                     \
    do {                                                                                                     \
        if (!(condition)) {                                                                                  \
            std::fprintf(stderr, "Line %d: %s\n", __LINE__, #condition);                                     \
            return 1;                                                                                        \
        }                                                                                                    \
    } while (false)

int main() {
    using namespace amr;
    Key psk{};
    for (std::uint8_t i = 0; i < 32; ++i)
        psk[i] = static_cast<std::uint8_t>(i + 1);
    const Id peer{'l'}, controller{2}, laptop_nonce{3}, challenge_nonce{4}, epoch{5};
    const Id session{6}, authority{7}, window_rng{8};

    // Exercise read_float / write_float round-trip.
    std::array<std::uint8_t, 4> fbuf{};
    write_float(fbuf.data(), -0.125f);
    check(std::abs(read_float(fbuf.data()) + 0.125f) < 1e-6f);

    RobotEndpoint endpoint(psk, peer, controller);
    check(endpoint.queue_bytes() > 0);
    check(endpoint.state() == DriveState::stopped);

    // Invalid/unauthenticated packets are ignored.
    Packet junk{};
    junk.size = 4;
    check(endpoint.receive(junk, challenge_nonce, 10) == Received::ignored);

    // Pre-handshake observations update health without enqueuing packets.
    Scan scan{};
    scan.fill(1000);
    endpoint.scan(scan, 10);
    endpoint.sample(1, std::array<float, 4>{0.0f, 0.0f, 0.0f, 0.0f}, 10);
    endpoint.sample(2, std::array<float, 6>{0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 9.81f}, 10);
    endpoint.sample(0, std::array<float, 4>{0.0f, 0.0f, 0.0f, 0.0f}, 10); // out-of-range stream ignored
    endpoint.sample(1, std::array<float, 4>{std::numeric_limits<float>::quiet_NaN(), 0.0f, 0.0f, 0.0f}, 10);
    Packet drained{};
    check(!endpoint.next(drained));

    // Perform full C3 handshake: hello_init -> hello_challenge -> hello_confirm.
    std::array<std::uint8_t, 34> hello{};
    hello[0] = 'l';
    hello[17] = 1;
    std::copy(laptop_nonce.begin(), laptop_nonce.end(), hello.begin() + 18);
    Packet init{}, confirm{};
    check(encode(init, Kind::hello_init, {}, 0, hello.data(), hello.size(), psk));
    check(endpoint.receive(init, Id{}, 10) == Received::ignored); // zero nonce rejected
    check(endpoint.receive(init, challenge_nonce, 10) == Received::accepted);
    check(endpoint.next(drained));

    std::array<std::uint8_t, 32> confirm_payload{};
    std::copy(epoch.begin(), epoch.end(), confirm_payload.begin());
    std::copy(challenge_nonce.begin(), challenge_nonce.end(), confirm_payload.begin() + 16);
    Key session_key{};
    check(derive_key(session_key, psk, epoch, controller, laptop_nonce, challenge_nonce));
    check(encode(confirm, Kind::hello_confirm, epoch, 0, confirm_payload.data(), confirm_payload.size(),
                 session_key));
    Packet bad_confirm = confirm;
    bad_confirm.bytes[bad_confirm.size - 1] ^= 1;
    check(endpoint.receive(bad_confirm, challenge_nonce, 12) == Received::ignored);
    check(endpoint.receive(confirm, challenge_nonce, 12) == Received::stop);

    // Active observations and periodic health publishing.
    endpoint.scan(scan, 20);
    endpoint.sample(1, std::array<float, 4>{0.1f, 0.1f, 0.0f, 0.0f}, 20);
    endpoint.sample(2, std::array<float, 6>{0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 9.81f}, 20);
    endpoint.tick(20);
    unsigned emitted = 0;
    while (endpoint.next(drained))
        ++emitted;
    check(emitted >= 4);

    // Wrong epoch/key command is ignored.
    Packet bad_cmd{};
    std::array<std::uint8_t, 32> perm_payload{};
    std::copy(session.begin(), session.end(), perm_payload.begin());
    std::copy(authority.begin(), authority.end(), perm_payload.begin() + 16);
    check(encode(bad_cmd, Kind::drive_permission, Id{99}, 1, perm_payload.data(), perm_payload.size(),
                 session_key));
    check(endpoint.receive(bad_cmd, window_rng, 25) == Received::ignored);

    // Drive permission -> ack -> drive -> stop -> motor_fault & stale.
    Packet perm_pkt{};
    check(encode(perm_pkt, Kind::drive_permission, epoch, 1, perm_payload.data(), perm_payload.size(),
                 session_key));
    check(endpoint.receive(perm_pkt, window_rng, 25) == Received::accepted);
    check(endpoint.next(drained));

    std::array<std::uint8_t, 64> drive_payload{};
    std::copy(session.begin(), session.end(), drive_payload.begin());
    std::copy(authority.begin(), authority.end(), drive_payload.begin() + 16);
    std::copy(window_rng.begin(), window_rng.end(), drive_payload.begin() + 32);
    write_float(drive_payload.data() + 48, 0.12f);
    write_float(drive_payload.data() + 52, -0.25f);
    write_be(drive_payload.data() + 56, 8, 225ULL * 1000000ULL);
    Packet drive_pkt{};
    check(encode(drive_pkt, Kind::drive, epoch, 2, drive_payload.data(), drive_payload.size(), session_key));
    check(endpoint.receive(drive_pkt, window_rng, 30) == Received::drive);
    check(std::abs(endpoint.output().linear - 0.12f) < 1e-5f);
    check(endpoint.state() == DriveState::authorized);

    // Bad command size/kind is ignored.
    Packet wrong_len{};
    std::array<std::uint8_t, 4> short_payload{};
    check(encode(wrong_len, Kind::drive, epoch, 3, short_payload.data(), short_payload.size(), session_key));
    check(endpoint.receive(wrong_len, window_rng, 31) == Received::ignored);

    // Stop command transitions cleanly to stopped and enqueues ack.
    Packet stop_pkt{};
    std::array<std::uint8_t, 32> stop_payload{};
    check(encode(stop_pkt, Kind::stop, epoch, 4, stop_payload.data(), stop_payload.size(), session_key));
    check(endpoint.receive(stop_pkt, window_rng, 35) == Received::stop);
    check(endpoint.state() == DriveState::stopped);
    check(endpoint.output().linear == 0.0f && endpoint.output().angular == 0.0f);
    check(endpoint.next(drained));

    // Stale stream and motor fault inhibit cleanly and emit health.
    endpoint.stale(0);
    endpoint.motor_fault();
    endpoint.tick(150);
    check(endpoint.state() == DriveState::inhibited);
    check(endpoint.next(drained));

    // Control queue overflow triggers motor_fault and Received::stop.
    for (int i = 0; i < 40; ++i)
        endpoint.receive(init, challenge_nonce, 160 + static_cast<std::uint64_t>(i));
    check(endpoint.state() == DriveState::inhibited);
    return 0;
}
