#include <Arduino.h>
#include <Wire.h>
#include <driver/pulse_cnt.h>
#include <math.h>

// Verified ESP32-S3 hardware pinout (docs/physical-robot-hardware.md)
constexpr int PIN_SDA = 8;
constexpr int PIN_SCL = 9;
constexpr int PIN_LEFT_A = 4;
constexpr int PIN_LEFT_B = 5;
constexpr int PIN_RIGHT_A = 6;
constexpr int PIN_RIGHT_B = 7;
constexpr int PIN_LIDAR_RX = 18;
constexpr int PIN_LIDAR_PWM = 16;

constexpr uint8_t ADDR_MOTOR = 0x40;
constexpr uint8_t ADDR_IMU = 0x68;

constexpr int MAX_SAFE_DUTY = 120;
constexpr unsigned long MAX_SAFE_MS = 1000;
constexpr uint16_t LIDAR_MIN_MM = 150;
constexpr uint16_t LIDAR_MAX_MM = 8000;

pcnt_unit_handle_t leftPcnt = nullptr;
pcnt_unit_handle_t rightPcnt = nullptr;
bool encodersOk = false;

bool sendMotor(uint8_t channel, int signedDuty) {
    int duty = constrain(signedDuty, -255, 255);
    uint8_t mode = (duty == 0) ? (110 + channel) : (106 + 2 * channel + (duty < 0 ? 1 : 0));
    uint32_t speed = (duty < 0) ? -duty : duty;
    uint32_t payload = (duty == 0 ? 0u : (100u << 16)) | speed;
    uint8_t buf[6] = {
        5,
        mode,
        static_cast<uint8_t>((payload >> 24) & 0xFF),
        static_cast<uint8_t>((payload >> 16) & 0xFF),
        static_cast<uint8_t>((payload >> 8) & 0xFF),
        static_cast<uint8_t>(payload & 0xFF),
    };
    Wire.beginTransmission(ADDR_MOTOR);
    Wire.write(buf, sizeof(buf));
    return Wire.endTransmission() == 0;
}

bool stopMotors() {
    bool a = sendMotor(0, 0);
    bool b = sendMotor(1, 0);
    return a && b;
}

bool configurePcntChannel(pcnt_unit_handle_t unit, int edge, int level, bool inverted) {
    pcnt_chan_config_t cfg = {};
    cfg.edge_gpio_num = edge;
    cfg.level_gpio_num = level;
    pcnt_channel_handle_t ch = nullptr;
    auto pos = inverted ? PCNT_CHANNEL_EDGE_ACTION_DECREASE : PCNT_CHANNEL_EDGE_ACTION_INCREASE;
    auto neg = inverted ? PCNT_CHANNEL_EDGE_ACTION_INCREASE : PCNT_CHANNEL_EDGE_ACTION_DECREASE;
    return pcnt_new_channel(unit, &cfg, &ch) == ESP_OK &&
           pcnt_channel_set_edge_action(ch, pos, neg) == ESP_OK &&
           pcnt_channel_set_level_action(ch, PCNT_CHANNEL_LEVEL_ACTION_KEEP,
                                         PCNT_CHANNEL_LEVEL_ACTION_INVERSE) == ESP_OK;
}

bool configureEncoder(int pinA, int pinB, pcnt_unit_handle_t &out) {
    pcnt_unit_config_t cfg = {};
    cfg.low_limit = -30000;
    cfg.high_limit = 30000;
    cfg.flags.accum_count = true;
    if (pcnt_new_unit(&cfg, &out) != ESP_OK || !configurePcntChannel(out, pinA, pinB, false) ||
        !configurePcntChannel(out, pinB, pinA, true)) {
        return false;
    }
    pcnt_glitch_filter_config_t filter = {1000};
    return pcnt_unit_set_glitch_filter(out, &filter) == ESP_OK &&
           pcnt_unit_add_watch_point(out, cfg.low_limit) == ESP_OK &&
           pcnt_unit_add_watch_point(out, cfg.high_limit) == ESP_OK &&
           pcnt_unit_enable(out) == ESP_OK && pcnt_unit_clear_count(out) == ESP_OK &&
           pcnt_unit_start(out) == ESP_OK;
}

uint8_t lidarCrc(const uint8_t *bytes, size_t size) {
    uint8_t crc = 0;
    while (size--) {
        crc ^= *bytes++;
        for (unsigned bit = 0; bit < 8; ++bit) {
            crc = static_cast<uint8_t>((crc << 1) ^ ((crc & 0x80) ? 0x4d : 0));
        }
    }
    return crc;
}

void cmdPing() {
    Serial.printf(
        "{\"cmd\":\"PING\",\"ok\":true,\"chip\":\"ESP32-S3\",\"fw\":\"bench_diag_v1\","
        "\"encoders_ok\":%s,\"pins\":{\"sda\":%d,\"scl\":%d,\"left_a\":%d,\"left_b\":%d,"
        "\"right_a\":%d,\"right_b\":%d,\"lidar_rx\":%d,\"lidar_pwm\":%d}}\n",
        encodersOk ? "true" : "false", PIN_SDA, PIN_SCL, PIN_LEFT_A, PIN_LEFT_B, PIN_RIGHT_A,
        PIN_RIGHT_B, PIN_LIDAR_RX, PIN_LIDAR_PWM);
}

void cmdI2C() {
    bool motorFound = false;
    bool imuFound = false;
    Serial.print("{\"cmd\":\"I2C\",\"addrs\":[");
    bool first = true;
    for (uint8_t addr = 0x08; addr <= 0x77; ++addr) {
        Wire.beginTransmission(addr);
        if (Wire.endTransmission() == 0) {
            if (!first) {
                Serial.print(",");
            }
            first = false;
            Serial.print(addr);
            if (addr == ADDR_MOTOR) {
                motorFound = true;
            }
            if (addr == ADDR_IMU) {
                imuFound = true;
            }
        }
    }
    Serial.printf("],\"motor_found\":%s,\"imu_found\":%s,\"ok\":%s}\n",
                  motorFound ? "true" : "false", imuFound ? "true" : "false",
                  (motorFound && imuFound) ? "true" : "false");
}

bool readImuRaw(float &ax, float &ay, float &az, float &gx, float &gy, float &gz) {
    Wire.beginTransmission(ADDR_IMU);
    Wire.write(0x3B);
    if (Wire.endTransmission(false) != 0) {
        return false;
    }
    if (Wire.requestFrom(ADDR_IMU, static_cast<uint8_t>(14)) != 14) {
        return false;
    }
    uint8_t b[14];
    for (int i = 0; i < 14; ++i) {
        b[i] = Wire.read();
    }
    auto s16 = [&](int idx) -> int16_t { return static_cast<int16_t>((b[idx] << 8) | b[idx + 1]); };
    constexpr float ACCEL_SCALE = 9.80665f / 16384.0f;
    constexpr float GYRO_SCALE = (PI / 180.0f) / 131.0f;
    ax = s16(0) * ACCEL_SCALE;
    ay = s16(2) * ACCEL_SCALE;
    az = s16(4) * ACCEL_SCALE;
    gx = s16(8) * GYRO_SCALE;
    gy = s16(10) * GYRO_SCALE;
    gz = s16(12) * GYRO_SCALE;
    return true;
}

void cmdImu() {
    Wire.beginTransmission(ADDR_IMU);
    Wire.write(0x75);
    if (Wire.endTransmission(false) != 0 || Wire.requestFrom(ADDR_IMU, static_cast<uint8_t>(1)) != 1) {
        Serial.println("{\"cmd\":\"IMU\",\"ok\":false,\"error\":\"i2c_read_who_am_i_failed\"}");
        return;
    }
    uint8_t who = Wire.read();
    if (who != 0x68) {
        Serial.printf("{\"cmd\":\"IMU\",\"ok\":false,\"who_am_i\":%u,\"error\":\"bad_who_am_i\"}\n", who);
        return;
    }

    // Match peripherals.cpp initialization exactly.
    Wire.beginTransmission(ADDR_IMU);
    Wire.write(0x6B);
    Wire.write(0x01);
    bool initOk = (Wire.endTransmission() == 0);
    Wire.beginTransmission(ADDR_IMU);
    Wire.write(0x19);
    Wire.write(19);
    Wire.write(3);
    Wire.write(0);
    Wire.write(0);
    initOk = initOk && (Wire.endTransmission() == 0);
    if (!initOk) {
        Serial.printf("{\"cmd\":\"IMU\",\"ok\":false,\"who_am_i\":%u,\"error\":\"init_failed\"}\n", who);
        return;
    }

    delay(40);
    constexpr int N = 20;
    float sumAx = 0, sumAy = 0, sumAz = 0, sumGx = 0, sumGy = 0, sumGz = 0;
    float azVals[N];
    int valid = 0;
    for (int i = 0; i < N; ++i) {
        float ax = 0, ay = 0, az = 0, gx = 0, gy = 0, gz = 0;
        if (readImuRaw(ax, ay, az, gx, gy, gz)) {
            sumAx += ax;
            sumAy += ay;
            sumAz += az;
            sumGx += gx;
            sumGy += gy;
            sumGz += gz;
            azVals[valid++] = az;
        }
        delay(10);
    }
    if (valid < N / 2) {
        Serial.printf("{\"cmd\":\"IMU\",\"ok\":false,\"who_am_i\":%u,\"samples\":%d,\"error\":\"sample_read_failed\"}\n",
                      who, valid);
        return;
    }
    float ax = sumAx / valid;
    float ay = sumAy / valid;
    float az = sumAz / valid;
    float gx = sumGx / valid;
    float gy = sumGy / valid;
    float gz = sumGz / valid;
    float norm = sqrtf(ax * ax + ay * ay + az * az);
    float var = 0.0f;
    for (int i = 0; i < valid; ++i) {
        float d = azVals[i] - az;
        var += d * d;
    }
    float azStd = sqrtf(var / valid);
    Serial.printf(
        "{\"cmd\":\"IMU\",\"ok\":true,\"who_am_i\":%u,\"samples\":%d,"
        "\"ax\":%.4f,\"ay\":%.4f,\"az\":%.4f,\"accel_norm\":%.4f,\"az_std\":%.5f,"
        "\"gx\":%.5f,\"gy\":%.5f,\"gz\":%.5f}\n",
        who, valid, ax, ay, az, norm, azStd, gx, gy, gz);
}

void cmdLidar(unsigned long durationMs) {
    if (durationMs < 500) {
        durationMs = 500;
    }
    if (durationMs > 5000) {
        durationMs = 5000;
    }
    // Flush stale buffered bytes first.
    while (Serial1.available()) {
        Serial1.read();
    }

    uint8_t pkt[47];
    int idx = 0;
    unsigned long rawBytes = 0;
    unsigned long packets = 0;
    unsigned long crcErrors = 0;
    unsigned long validPoints = 0;
    double sumHz = 0.0;
    uint16_t minMm = 65535;
    uint16_t maxMm = 0;

    unsigned long start = millis();
    while (millis() - start < durationMs) {
        while (Serial1.available()) {
            uint8_t b = Serial1.read();
            rawBytes++;
            if (idx == 0 && b != 0x54) {
                continue;
            }
            if (idx == 1 && b != 0x2C) {
                idx = (b == 0x54) ? 1 : 0;
                continue;
            }
            pkt[idx++] = b;
            if (idx == 47) {
                idx = 0;
                if (lidarCrc(pkt, 46) != pkt[46]) {
                    crcErrors++;
                    continue;
                }
                packets++;
                uint16_t speedDegPerSec = pkt[2] | (pkt[3] << 8);
                sumHz += speedDegPerSec / 360.0;
                for (int i = 0; i < 12; ++i) {
                    const uint8_t *p = pkt + 6 + i * 3;
                    uint16_t dist = p[0] | (p[1] << 8);
                    uint8_t conf = p[2];
                    if (dist >= LIDAR_MIN_MM && dist <= LIDAR_MAX_MM && conf > 0) {
                        validPoints++;
                        if (dist < minMm) {
                            minMm = dist;
                        }
                        if (dist > maxMm) {
                            maxMm = dist;
                        }
                    }
                }
            }
        }
        delay(1);
    }

    double secs = durationMs / 1000.0;
    double pktPerSec = packets / secs;
    double avgHz = (packets > 0) ? (sumHz / packets) : 0.0;
    if (validPoints == 0) {
        minMm = 0;
    }
    Serial.printf(
        "{\"cmd\":\"LIDAR\",\"ok\":true,\"duration_ms\":%lu,\"raw_bytes\":%lu,"
        "\"packets\":%lu,\"crc_errors\":%lu,\"pkt_per_sec\":%.2f,\"hz\":%.2f,"
        "\"valid_points\":%lu,\"min_mm\":%u,\"max_mm\":%u}\n",
        durationMs, rawBytes, packets, crcErrors, pktPerSec, avgHz, validPoints, minMm, maxMm);
}

void cmdEnc() {
    int l = 0;
    int r = 0;
    bool ok = encodersOk && pcnt_unit_get_count(leftPcnt, &l) == ESP_OK &&
              pcnt_unit_get_count(rightPcnt, &r) == ESP_OK;
    Serial.printf(
        "{\"cmd\":\"ENC\",\"ok\":%s,\"left\":%d,\"right\":%d,"
        "\"levels\":{\"la\":%d,\"lb\":%d,\"ra\":%d,\"rb\":%d}}\n",
        ok ? "true" : "false", l, r, digitalRead(PIN_LEFT_A), digitalRead(PIN_LEFT_B),
        digitalRead(PIN_RIGHT_A), digitalRead(PIN_RIGHT_B));
}

void cmdZero() {
    bool ok = encodersOk && pcnt_unit_clear_count(leftPcnt) == ESP_OK &&
              pcnt_unit_clear_count(rightPcnt) == ESP_OK;
    Serial.printf("{\"cmd\":\"ZERO\",\"ok\":%s}\n", ok ? "true" : "false");
}

void cmdMotor(int channel, int duty, unsigned long durationMs) {
    if (channel != 0 && channel != 1) {
        Serial.println("{\"cmd\":\"MOTOR\",\"ok\":false,\"error\":\"invalid_channel\"}");
        return;
    }
    if (abs(duty) > MAX_SAFE_DUTY || durationMs == 0 || durationMs > MAX_SAFE_MS) {
        Serial.printf(
            "{\"cmd\":\"MOTOR\",\"ok\":false,\"error\":\"bounds_exceeded\","
            "\"max_duty\":%d,\"max_ms\":%lu}\n",
            MAX_SAFE_DUTY, MAX_SAFE_MS);
        return;
    }

    int l0 = 0, r0 = 0, l1 = 0, r1 = 0, l2 = 0, r2 = 0;
    pcnt_unit_get_count(leftPcnt, &l0);
    pcnt_unit_get_count(rightPcnt, &r0);

    bool i2cOk = true;
    unsigned long start = millis();
    while (millis() - start < durationMs) {
        int leftCmd = (channel == 0) ? duty : 0;
        int rightCmd = (channel == 1) ? duty : 0;
        i2cOk = i2cOk && sendMotor(0, leftCmd) && sendMotor(1, rightCmd);
        delay(40);
    }
    bool stopOk = stopMotors();
    delay(400);
    pcnt_unit_get_count(leftPcnt, &l1);
    pcnt_unit_get_count(rightPcnt, &r1);

    // Confirm wheels actually came to rest after stop command.
    delay(250);
    pcnt_unit_get_count(leftPcnt, &l2);
    pcnt_unit_get_count(rightPcnt, &r2);

    Serial.printf(
        "{\"cmd\":\"MOTOR\",\"ok\":%s,\"channel\":%d,\"duty\":%d,\"duration_ms\":%lu,"
        "\"i2c_ok\":%s,\"stop_ok\":%s,\"delta_left\":%d,\"delta_right\":%d,"
        "\"post_stop_drift_left\":%d,\"post_stop_drift_right\":%d}\n",
        (i2cOk && stopOk) ? "true" : "false", channel, duty, durationMs, i2cOk ? "true" : "false",
        stopOk ? "true" : "false", l1 - l0, r1 - r0, l2 - l1, r2 - r1);
}

void handleLine(String line) {
    line.trim();
    if (line.length() == 0) {
        return;
    }
    if (line == "PING") {
        cmdPing();
    } else if (line == "I2C") {
        cmdI2C();
    } else if (line == "IMU") {
        cmdImu();
    } else if (line.startsWith("LIDAR")) {
        unsigned long ms = 1500;
        int sp = line.indexOf(' ');
        if (sp > 0) {
            ms = static_cast<unsigned long>(line.substring(sp + 1).toInt());
        }
        cmdLidar(ms);
    } else if (line == "ENC") {
        cmdEnc();
    } else if (line == "ZERO") {
        cmdZero();
    } else if (line == "STOP") {
        bool ok = stopMotors();
        Serial.printf("{\"cmd\":\"STOP\",\"ok\":%s}\n", ok ? "true" : "false");
    } else if (line.startsWith("MOTOR ")) {
        int ch = -1;
        int duty = 0;
        unsigned long ms = 0;
        if (sscanf(line.c_str(), "MOTOR %d %d %lu", &ch, &duty, &ms) == 3) {
            cmdMotor(ch, duty, ms);
        } else {
            Serial.println("{\"cmd\":\"MOTOR\",\"ok\":false,\"error\":\"bad_syntax\"}");
        }
    } else {
        Serial.printf("{\"cmd\":\"UNKNOWN\",\"ok\":false,\"input\":\"%s\"}\n", line.c_str());
    }
}

String rxBuf;

void setup() {
    Serial.begin(115200);
    delay(200);
    Wire.begin(PIN_SDA, PIN_SCL);
    Wire.setClock(100000);
    stopMotors();

    bool leftOk = configureEncoder(PIN_LEFT_A, PIN_LEFT_B, leftPcnt);
    bool rightOk = configureEncoder(PIN_RIGHT_A, PIN_RIGHT_B, rightPcnt);
    encodersOk = leftOk && rightOk;

    Serial1.begin(115200, SERIAL_8N1, PIN_LIDAR_RX, -1);
    cmdPing();
}

void loop() {
    while (Serial.available()) {
        char c = Serial.read();
        if (c == '\r') {
            continue;
        }
        if (c == '\n') {
            handleLine(rxBuf);
            rxBuf = "";
        } else if (rxBuf.length() < 96) {
            rxBuf += c;
        }
    }
}
