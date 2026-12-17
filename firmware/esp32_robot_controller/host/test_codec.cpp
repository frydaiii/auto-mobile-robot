#include "codec.hpp"
#include "handshake.hpp"

#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#define check(condition)                                                                                     \
    do {                                                                                                     \
        if (!(condition)) {                                                                                  \
            std::fprintf(stderr, "Line %d: %s\n", __LINE__, #condition);                                     \
            return 1;                                                                                        \
        }                                                                                                    \
    } while (false)

int main(int argc, char **argv) {
    using namespace amr;
    check(argc == 2);
    std::ifstream fixture(argv[1]);
    std::string hex;
    check(bool(fixture >> hex));
    std::vector<std::uint8_t> expected;
    for (std::size_t i = 0; i < hex.size(); i += 2)
        expected.push_back(std::stoi(hex.substr(i, 2), nullptr, 16));
    Key key{};
    Id epoch{};
    std::array<std::uint8_t, 32> payload{};
    for (std::uint8_t i = 0; i < 32; ++i) {
        key[i] = i;
        payload[i] = i + 16;
        if (i < 16)
            epoch[i] = i;
    }
    Packet packet{};
    check(encode(packet, Kind::stop, epoch, 42, payload.data(), payload.size(), key));
    check(std::vector<std::uint8_t>(packet.bytes.begin(), packet.bytes.begin() + packet.size) == expected);
    Frame frame{};
    check(decode(frame, packet.bytes.data(), packet.size, key));
    check(frame.kind == Kind::stop && frame.epoch == epoch && frame.sequence == 42);
    check(!decode(frame, packet.bytes.data(), packet.size - 1, key));
    check(!decode(frame, packet.bytes.data(), packet.size + max_packet, key));
    auto wrong = key;
    wrong[0] ^= 1;
    check(!decode(frame, packet.bytes.data(), packet.size, wrong));
    packet.bytes[0] = 0x20;
    check(!decode(frame, packet.bytes.data(), packet.size, key));

    const Id controller{1}, laptop_nonce{2}, challenge_nonce{3}, second_connection{4};
    std::array<std::uint8_t, 34> hello{};
    hello[0] = 'l';
    hello[17] = 1;
    std::copy(laptop_nonce.begin(), laptop_nonce.end(), hello.begin() + 18);
    Packet init{}, challenge{}, confirm{};
    check(encode(init, Kind::hello_init, {}, 0, hello.data(), hello.size(), key));
    ServerHandshake handshake(key, Id{'l'}, controller);
    check(handshake.challenge(init.bytes.data(), init.size, challenge_nonce, 10, challenge));
    check(decode(frame, challenge.bytes.data(), challenge.size, key));
    check(frame.size == 49 && read_id(frame.payload + 33) == laptop_nonce);
    std::array<std::uint8_t, 32> confirm_payload{};
    std::copy(second_connection.begin(), second_connection.end(), confirm_payload.begin());
    std::copy(challenge_nonce.begin(), challenge_nonce.end(), confirm_payload.begin() + 16);
    Key session_key{};
    check(derive_key(session_key, key, second_connection, controller, laptop_nonce, challenge_nonce));
    check(encode(confirm, Kind::hello_confirm, second_connection, 0, confirm_payload.data(),
                 confirm_payload.size(), session_key));
    check(!handshake.confirm(confirm.bytes.data(), confirm.size - 1, 11));
    check(handshake.confirm(confirm.bytes.data(), confirm.size, 11));
    check(handshake.epoch() == second_connection && handshake.key() == session_key);
    check(!handshake.confirm(confirm.bytes.data(), confirm.size, 12));
    check(handshake.challenge(init.bytes.data(), init.size, Id{5}, 12, challenge));
    check(!handshake.confirm(confirm.bytes.data(), confirm.size, 13));
    check(handshake.epoch() == second_connection);
    return 0;
}
