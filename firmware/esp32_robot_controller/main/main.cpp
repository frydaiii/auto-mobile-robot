#include "local_link.hpp"
#include "peripherals.hpp"

#include "esp_log.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <optional>

namespace {
const char *tag = "amr_controller";

amr::Id random_id() {
    amr::Id id{};
    esp_fill_random(id.data(), id.size());
    return id;
}

std::uint64_t clock_ms() {
    return esp_timer_get_time() / 1000;
}

void fault(amr::RobotEndpoint &endpoint, amr::Peripherals &hardware) {
    endpoint.motor_fault();
    if (!hardware.stop())
        ESP_LOGE(tag, "Motor stop was not acknowledged by the driver");
}

} // namespace

extern "C" void app_main() {
    static amr::Peripherals hardware;
    if (!hardware.start()) {
        hardware.stop();
        ESP_LOGE(tag, "Physical outputs remain disabled because hardware initialization failed");
        return;
    }

    static amr::LocalLink link;
    amr::LinkSettings settings{};
    if (!amr::load_settings(settings) || !link.start(settings)) {
        ESP_LOGE(tag, "Robot network configuration or startup failed");
        return;
    }
    // The radio is active before the random part of the boot epoch is sampled.
    esp_fill_random(settings.controller_epoch.data() + 8, 8);
    static std::optional<amr::RobotEndpoint> endpoint;
    endpoint.emplace(settings.psk, settings.peer, settings.controller_epoch);

    static amr::Packet packet{};
    bool transport_ready = false;
    bool motor_fault = false;
    std::uint64_t next_network_check = 0;
    for (;;) {
        const auto now = clock_ms();
        if (now >= next_network_check) {
            transport_ready = link.ready();
            next_network_check = now + 100;
        }
        const auto before = endpoint->output();
        hardware.sample(*endpoint, now);
        endpoint->tick(clock_ms());
        const auto expired = endpoint->state() != amr::DriveState::authorized;
        if ((!transport_ready || expired) && (before.linear != 0 || before.angular != 0)) {
            if (!hardware.stop())
                motor_fault = true;
        }
        if (!transport_ready) {
            endpoint->stale(0);
            endpoint->tick(clock_ms());
        }
        if (motor_fault)
            endpoint->motor_fault();

        if (transport_ready) {
            for (unsigned i = 0; i < 8 && link.receive(packet); ++i) {
                const auto previous = endpoint->output();
                const auto result = endpoint->receive(packet, random_id(), clock_ms());
                const auto current = endpoint->output();
                if (result == amr::Received::stop ||
                    (result != amr::Received::drive && (previous.linear != 0 || previous.angular != 0) &&
                     current.linear == 0 && current.angular == 0)) {
                    if (!hardware.stop())
                        motor_fault = true;
                } else if (result == amr::Received::drive && !motor_fault &&
                           !hardware.drive(endpoint->output())) {
                    motor_fault = true;
                }
                if (motor_fault) {
                    fault(*endpoint, hardware);
                    break;
                }
            }
            for (unsigned i = 0; i < 8 && endpoint->next(packet); ++i)
                if (!link.send(packet))
                    break;
        }
        vTaskDelay(1);
    }
}
