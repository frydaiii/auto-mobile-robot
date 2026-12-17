#pragma once

#include "endpoint.hpp"
#include "lwip/sockets.h"

namespace amr {

struct LinkSettings {
    Key psk{};
    Id peer{};
    Id controller_epoch{};
    std::array<char, 33> ssid{};
    std::array<char, 65> wifi_password{};
    std::array<char, 16> laptop_ip{};
};

bool load_settings(LinkSettings &settings);

class LocalLink {
  public:
    bool start(const LinkSettings &settings);
    bool ready();
    bool receive(Packet &packet);
    bool send(const Packet &packet);

  private:
    sockaddr_in peer_{};
    int socket_{-1};
    std::uint32_t bound_address_{};
};

} // namespace amr
