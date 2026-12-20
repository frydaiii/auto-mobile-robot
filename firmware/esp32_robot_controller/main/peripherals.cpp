#include "peripherals.hpp"
#include "motor_protocol.hpp"

#include "driver/gpio.h"
#include "driver/uart.h"

namespace amr {
namespace {
constexpr uart_port_t lidar_uart = UART_NUM_1;
constexpr int io_timeout_ms = 5;

bool transmit(i2c_master_dev_handle_t device, const MotorPacket &packet) {
    return device && i2c_master_transmit(device, packet.data(), packet.size(), io_timeout_ms) == ESP_OK;
}

bool add_device(i2c_master_bus_handle_t bus, int address, i2c_master_dev_handle_t &out) {
    i2c_device_config_t config{};
    config.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    config.device_address = address;
    config.scl_speed_hz = 100000;
    return i2c_master_bus_add_device(bus, &config, &out) == ESP_OK;
}

bool configure_pcnt_channel(pcnt_unit_handle_t unit, int edge, int level, bool inverted) {
    pcnt_chan_config_t config{};
    config.edge_gpio_num = edge;
    config.level_gpio_num = level;
    pcnt_channel_handle_t channel{};
    const auto positive = inverted ? PCNT_CHANNEL_EDGE_ACTION_DECREASE : PCNT_CHANNEL_EDGE_ACTION_INCREASE;
    const auto negative = inverted ? PCNT_CHANNEL_EDGE_ACTION_INCREASE : PCNT_CHANNEL_EDGE_ACTION_DECREASE;
    return pcnt_new_channel(unit, &config, &channel) == ESP_OK &&
           pcnt_channel_set_edge_action(channel, positive, negative) == ESP_OK &&
           pcnt_channel_set_level_action(channel, PCNT_CHANNEL_LEVEL_ACTION_KEEP,
                                         PCNT_CHANNEL_LEVEL_ACTION_INVERSE) == ESP_OK;
}

bool configure_encoder(int a, int b, pcnt_unit_handle_t &out) {
    pcnt_unit_config_t config{};
    config.low_limit = -30000;
    config.high_limit = 30000;
    config.flags.accum_count = true;
    if (pcnt_new_unit(&config, &out) != ESP_OK || !configure_pcnt_channel(out, a, b, false) ||
        !configure_pcnt_channel(out, b, a, true))
        return false;
    const pcnt_glitch_filter_config_t filter{1000};
    return pcnt_unit_set_glitch_filter(out, &filter) == ESP_OK &&
           pcnt_unit_add_watch_point(out, config.low_limit) == ESP_OK &&
           pcnt_unit_add_watch_point(out, config.high_limit) == ESP_OK && pcnt_unit_enable(out) == ESP_OK &&
           pcnt_unit_clear_count(out) == ESP_OK && pcnt_unit_start(out) == ESP_OK;
}

bool configured_pins() {
    const std::array<int, 7> pins{CONFIG_AMR_I2C_SDA, CONFIG_AMR_I2C_SCL, CONFIG_AMR_LIDAR_RX,
                                  CONFIG_AMR_LEFT_A,  CONFIG_AMR_LEFT_B,  CONFIG_AMR_RIGHT_A,
                                  CONFIG_AMR_RIGHT_B};
    for (std::size_t i = 0; i < pins.size(); ++i) {
        if (pins[i] < 0 || !GPIO_IS_VALID_GPIO(pins[i]))
            return false;
        for (std::size_t prior = 0; prior < i; ++prior)
            if (pins[i] == pins[prior])
                return false;
    }
    return GPIO_IS_VALID_OUTPUT_GPIO(pins[0]) && GPIO_IS_VALID_OUTPUT_GPIO(pins[1]);
}

} // namespace

bool Peripherals::start() {
    if (!configured_pins() || CONFIG_AMR_IMU_I2C == CONFIG_AMR_MOTOR_I2C)
        return false;
    if (!start_bus() || !stop())
        return false;
    if (!CONFIG_AMR_LEFT_COUNTS || !CONFIG_AMR_RIGHT_COUNTS || !CONFIG_AMR_WHEEL_BASE_MM ||
        !CONFIG_AMR_LINEAR_LIMIT_MM_S)
        return false;
    return start_sensors();
}

bool Peripherals::start_bus() {
    i2c_master_bus_config_t config{};
    config.i2c_port = I2C_NUM_0;
    config.sda_io_num = static_cast<gpio_num_t>(CONFIG_AMR_I2C_SDA);
    config.scl_io_num = static_cast<gpio_num_t>(CONFIG_AMR_I2C_SCL);
    config.clk_source = I2C_CLK_SRC_DEFAULT;
    config.glitch_ignore_cnt = 7;
    return i2c_new_master_bus(&config, &bus_) == ESP_OK && add_device(bus_, CONFIG_AMR_MOTOR_I2C, motor_) &&
           add_device(bus_, CONFIG_AMR_IMU_I2C, imu_);
}

bool Peripherals::start_sensors() {
    const std::uint8_t identity_register = 0x75;
    std::uint8_t identity{};
    const std::array<std::uint8_t, 2> power{0x6b, 0x01};
    const std::array<std::uint8_t, 5> format{0x19, 19, 3, 0, 0};
    if (i2c_master_transmit_receive(imu_, &identity_register, 1, &identity, 1, io_timeout_ms) != ESP_OK ||
        identity != 0x68 || i2c_master_transmit(imu_, power.data(), power.size(), io_timeout_ms) != ESP_OK ||
        i2c_master_transmit(imu_, format.data(), format.size(), io_timeout_ms) != ESP_OK)
        return false;

    uart_config_t serial{};
    serial.baud_rate = 115200; // LD14, not LD14P.
    serial.data_bits = UART_DATA_8_BITS;
    serial.parity = UART_PARITY_DISABLE;
    serial.stop_bits = UART_STOP_BITS_1;
    serial.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    serial.source_clk = UART_SCLK_DEFAULT;
    return uart_param_config(lidar_uart, &serial) == ESP_OK &&
           uart_set_pin(lidar_uart, UART_PIN_NO_CHANGE, CONFIG_AMR_LIDAR_RX, UART_PIN_NO_CHANGE,
                        UART_PIN_NO_CHANGE) == ESP_OK &&
           uart_driver_install(lidar_uart, 2048, 0, 0, nullptr, 0) == ESP_OK &&
           configure_encoder(CONFIG_AMR_LEFT_A, CONFIG_AMR_LEFT_B, left_counter_) &&
           configure_encoder(CONFIG_AMR_RIGHT_A, CONFIG_AMR_RIGHT_B, right_counter_);
}

void Peripherals::sample(RobotEndpoint &endpoint, std::uint64_t now) {
    sample_lidar(endpoint, now);
    if (now >= next_motion_) {
        sample_motion(endpoint, now);
        next_motion_ = now + 20;
    }
}

void Peripherals::sample_lidar(RobotEndpoint &endpoint, std::uint64_t now) {
    std::array<std::uint8_t, 256> bytes{};
    const auto size = uart_read_bytes(lidar_uart, bytes.data(), bytes.size(), 0);
    if (size < 0)
        endpoint.stale(0);
    for (int i = 0; i < size; ++i)
        if (lidar_.push(bytes[i]))
            endpoint.scan(lidar_.scan(), now);
}

void Peripherals::sample_motion(RobotEndpoint &endpoint, std::uint64_t now) {
    int left{}, right{};
    if (pcnt_unit_get_count(left_counter_, &left) == ESP_OK &&
        pcnt_unit_get_count(right_counter_, &right) == ESP_OK) {
        const auto a = left_.read(left, now);
        const auto b = right_.read(right, now);
        if (a.valid && b.valid)
            endpoint.sample(1, std::array{a.position, b.position, a.velocity, b.velocity}, now);
    } else
        endpoint.stale(1);

    const std::uint8_t measure_register = 0x3b;
    std::array<std::uint8_t, 14> bytes{};
    if (i2c_master_transmit_receive(imu_, &measure_register, 1, bytes.data(), bytes.size(), io_timeout_ms) ==
        ESP_OK)
        endpoint.sample(2, decode_imu(bytes), now);
    else
        endpoint.stale(2);
}

namespace {
int wheel_duty(float ratio) {
    const float magnitude = std::abs(ratio);
    if (magnitude <= 1e-4f)
        return 0;
    constexpr int max_duty = CONFIG_AMR_MAX_DUTY;
    constexpr int min_duty = CONFIG_AMR_MIN_DUTY < max_duty ? CONFIG_AMR_MIN_DUTY : max_duty;
    const int duty =
        min_duty > 0 ? std::lround(min_duty + magnitude * (max_duty - min_duty)) : std::lround(magnitude * max_duty);
    return ratio < 0 ? -duty : duty;
}
} // namespace

bool Peripherals::drive(DriveOutput output) {
    if (!CONFIG_AMR_MAX_DUTY) {
        stop();
        return false;
    }
    constexpr auto limit = std::max(1, CONFIG_AMR_LINEAR_LIMIT_MM_S) * 0.001f;
    const auto half_track = CONFIG_AMR_WHEEL_BASE_MM * 0.0005f;
    const auto left = (output.linear - output.angular * half_track) / limit;
    const auto right = (output.linear + output.angular * half_track) / limit;
    if (!std::isfinite(left) || !std::isfinite(right) || std::abs(left) > 1 || std::abs(right) > 1) {
        stop();
        return false;
    }
    const int a = wheel_duty(left);
    const int b = wheel_duty(right);
    if (!transmit(motor_, motor_packet(0,
#ifdef CONFIG_AMR_LEFT_MOTOR_REVERSED
                                       -a
#else
                                       a
#endif
                                       )) ||
        !transmit(motor_, motor_packet(1,
#ifdef CONFIG_AMR_RIGHT_MOTOR_REVERSED
                                       -b
#else
                                       b
#endif
                                       ))) {
        stop();
        return false;
    }
    return true;
}

bool Peripherals::stop() {
    const bool left = transmit(motor_, motor_packet(0, 0));
    const bool right = transmit(motor_, motor_packet(1, 0));
    return left && right;
}

} // namespace amr
