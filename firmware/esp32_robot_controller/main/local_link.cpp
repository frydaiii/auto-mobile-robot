#include "local_link.hpp"

#include <cstdio>

#include "esp_event.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_wifi.h"
#include "lwip/inet.h"
#include "nvs.h"
#include "nvs_flash.h"

namespace amr {
namespace {
esp_netif_t *sta{};

template <std::size_t N> bool read_string(nvs_handle_t nvs, const char *key, std::array<char, N> &value) {
    std::size_t size = value.size();
    return nvs_get_str(nvs, key, value.data(), &size) == ESP_OK && size > 1;
}

} // namespace

bool load_settings(LinkSettings &settings) {
    if (nvs_flash_init() != ESP_OK)
        return false;
    nvs_handle_t nvs{};
    if (nvs_open("amr_robot", NVS_READWRITE, &nvs) != ESP_OK)
        return false;
    std::array<char, 17> identity{};
    std::size_t key_size = settings.psk.size();
    std::uint64_t boot{};
    const auto boot_result = nvs_get_u64(nvs, "boot_count", &boot);
    const bool valid = (boot_result == ESP_OK || boot_result == ESP_ERR_NVS_NOT_FOUND) && boot < UINT64_MAX &&
                       read_string(nvs, "ssid", settings.ssid) &&
                       read_string(nvs, "wifi_password", settings.wifi_password) &&
                       read_string(nvs, "laptop_ip", settings.laptop_ip) &&
                       read_string(nvs, "peer_identity", identity) &&
                       nvs_get_blob(nvs, "psk", settings.psk.data(), &key_size) == ESP_OK &&
                       key_size == settings.psk.size() && settings.psk != Key{} &&
                       nvs_set_u64(nvs, "boot_count", boot + 1) == ESP_OK && nvs_commit(nvs) == ESP_OK;
    nvs_close(nvs);
    if (!valid)
        return false;
    std::memcpy(settings.peer.data(), identity.data(), settings.peer.size());
    write_be(settings.controller_epoch.data(), 8, boot + 1);
    return true;
}

namespace {
void wifi_event(void *, esp_event_base_t, std::int32_t event, void *) {
    if (event == WIFI_EVENT_STA_START || event == WIFI_EVENT_STA_DISCONNECTED)
        esp_wifi_connect();
}
} // namespace

bool LocalLink::start(const LinkSettings &settings) {
    peer_.sin_family = AF_INET;
    peer_.sin_port = htons(CONFIG_AMR_C3_PEER_PORT);
    if (inet_pton(AF_INET, settings.laptop_ip.data(), &peer_.sin_addr) != 1)
        return false;
    if (esp_netif_init() != ESP_OK || esp_event_loop_create_default() != ESP_OK)
        return false;
    sta = esp_netif_create_default_wifi_sta();
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    if (!sta || esp_wifi_init(&init) != ESP_OK ||
        esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_event, nullptr) != ESP_OK)
        return false;

    wifi_config_t config{};
    std::memcpy(config.sta.ssid, settings.ssid.data(), sizeof(config.sta.ssid));
    std::memcpy(config.sta.password, settings.wifi_password.data(), sizeof(config.sta.password));
    config.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;
#ifdef CONFIG_AMR_WIFI_BSSID
    if (CONFIG_AMR_WIFI_BSSID[0] != '\0') {
        unsigned int mac[6]{};
        if (std::sscanf(CONFIG_AMR_WIFI_BSSID, "%2x:%2x:%2x:%2x:%2x:%2x", &mac[0], &mac[1], &mac[2], &mac[3],
                        &mac[4], &mac[5]) != 6)
            return false;
        for (int i = 0; i < 6; ++i)
            config.sta.bssid[i] = static_cast<std::uint8_t>(mac[i]);
        config.sta.bssid_set = true;
    }
#endif
    return esp_wifi_set_storage(WIFI_STORAGE_RAM) == ESP_OK && esp_wifi_set_mode(WIFI_MODE_STA) == ESP_OK &&
           esp_wifi_set_config(WIFI_IF_STA, &config) == ESP_OK && esp_wifi_start() == ESP_OK &&
           esp_wifi_set_ps(WIFI_PS_NONE) == ESP_OK;
}

bool LocalLink::ready() {
    wifi_ap_record_t record{};
    esp_netif_ip_info_t ip{};
    const bool on_lan = sta && esp_wifi_sta_get_ap_info(&record) == ESP_OK &&
                        esp_netif_get_ip_info(sta, &ip) == ESP_OK && ip.ip.addr && ip.netmask.addr &&
                        ip.ip.addr != peer_.sin_addr.s_addr &&
                        (ip.ip.addr & ip.netmask.addr) == (peer_.sin_addr.s_addr & ip.netmask.addr);
    if (socket_ >= 0 && (!on_lan || bound_address_ != ip.ip.addr)) {
        close(socket_);
        socket_ = -1;
    }
    if (!on_lan)
        return false;
    if (socket_ >= 0)
        return true;
    socket_ = socket(AF_INET, SOCK_DGRAM, 0);
    if (socket_ < 0)
        return false;
    sockaddr_in local{};
    local.sin_family = AF_INET;
    local.sin_port = htons(CONFIG_AMR_C3_PORT);
    local.sin_addr.s_addr = ip.ip.addr;
    if (bind(socket_, reinterpret_cast<sockaddr *>(&local), sizeof(local)) != 0) {
        close(socket_);
        socket_ = -1;
        return false;
    }
    bound_address_ = ip.ip.addr;
    return true;
}

bool LocalLink::receive(Packet &packet) {
    if (socket_ < 0)
        return false;
    sockaddr_in source{};
    socklen_t len = sizeof(source);
    std::array<std::uint8_t, max_packet + 1> bytes{};
    const auto size = recvfrom(socket_, bytes.data(), bytes.size(), MSG_DONTWAIT,
                               reinterpret_cast<sockaddr *>(&source), &len);
    if (size <= 0)
        return false;
    packet.size = 0;
    if (size <= static_cast<int>(max_packet) && source.sin_addr.s_addr == peer_.sin_addr.s_addr &&
        source.sin_port == peer_.sin_port) {
        packet.size = size;
        std::copy_n(bytes.begin(), packet.size, packet.bytes.begin());
    }
    return true;
}

bool LocalLink::send(const Packet &packet) {
    return socket_ >= 0 &&
           sendto(socket_, packet.bytes.data(), packet.size, MSG_DONTWAIT,
                  reinterpret_cast<const sockaddr *>(&peer_), sizeof(peer_)) == static_cast<int>(packet.size);
}

} // namespace amr
