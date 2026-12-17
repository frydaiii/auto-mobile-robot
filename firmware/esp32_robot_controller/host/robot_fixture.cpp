#include "endpoint.hpp"

#include <arpa/inet.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <netinet/in.h>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>

namespace {

using namespace amr;

std::uint64_t now_ms() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}

struct LoopbackPeer {
    int socket{-1};
    sockaddr_in address{};

    explicit LoopbackPeer(int remote_port) {
        socket = ::socket(AF_INET, SOCK_DGRAM, 0);
        address.sin_family = AF_INET;
        address.sin_port = htons(remote_port);
        address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    }

    int start() {
        sockaddr_in local = address;
        local.sin_port = 0;
        socklen_t length = sizeof(local);
        if (socket < 0 || bind(socket, reinterpret_cast<sockaddr *>(&local), length) ||
            getsockname(socket, reinterpret_cast<sockaddr *>(&local), &length) ||
            connect(socket, reinterpret_cast<const sockaddr *>(&address), sizeof(address)))
            return -1;
        return ntohs(local.sin_port);
    }

    bool receive(Packet &packet) {
        std::array<std::uint8_t, max_packet + 1> wire{};
        const auto size = recv(socket, wire.data(), wire.size(), MSG_DONTWAIT);
        if (size <= 0)
            return false;
        packet.size = size <= static_cast<long>(max_packet) ? static_cast<std::size_t>(size) : 0;
        std::copy_n(wire.begin(), packet.size, packet.bytes.begin());
        return true;
    }

    void send(const Packet &packet) { ::send(socket, packet.bytes.data(), packet.size, MSG_DONTWAIT); }

    ~LoopbackPeer() {
        if (socket >= 0)
            close(socket);
    }
};

} // namespace

int main(int argc, char **argv) {
    if (argc != 2)
        return 1;
    LoopbackPeer peer(std::atoi(argv[1]));
    const int port = peer.start();
    if (port <= 0)
        return 1;
    Key key{};
    for (std::uint8_t i = 0; i < key.size(); ++i)
        key[i] = i; // Loopback fixture only.
    RobotEndpoint endpoint(key, Id{'l', 'a', 'p', 't', 'o', 'p'}, Id{1, 2});
    Packet packet{};
    Scan scan{};
    scan.fill(1000);
    std::printf("READY %d %zu\n", port, sizeof(endpoint) + 2048 + 1024);
    std::fflush(stdout);
    auto next_scan = now_ms(), next_motion = next_scan;
    std::uint64_t random_counter = 1;
    float position = 0;
    for (;;) {
        const auto now = now_ms();
        if (now >= next_scan) {
            endpoint.scan(scan, now);
            next_scan += 100;
        }
        if (now >= next_motion) {
            const auto motor = endpoint.output();
            position += motor.linear * 0.02f;
            endpoint.sample(1, std::array{position, position, motor.linear, motor.linear}, now);
            endpoint.sample(2, std::array{0.0f, 0.0f, motor.angular, 0.0f, 0.0f, 9.8f}, now);
            next_motion += 20;
        }
        endpoint.tick(now);
        for (unsigned i = 0; i < 16 && peer.receive(packet); ++i) {
            Id id{};
            write_be(id.data() + 8, 8, ++random_counter);
            endpoint.receive(packet, id, now);
        }
        for (unsigned i = 0; i < 16 && endpoint.next(packet); ++i)
            peer.send(packet);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}
