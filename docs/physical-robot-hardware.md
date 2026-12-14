# Physical Robot Hardware Configuration

Current wiring and bench configuration for the assembled 2WD physical robot.

> Keep `firmware/esp32_robot_controller/sdkconfig.defaults` unchanged (pinout unset, `AMR_MAX_DUTY=0`) so default/CI builds remain disabled-by-default as required by `firmware/esp32_robot_controller/COMMISSIONING.md`. Use `firmware/esp32_robot_controller/sdkconfig.physical-bench` as an ESP-IDF overlay for this unit.

## Components

| Subsystem | Part / Model | Notes |
| --- | --- | --- |
| Chassis | 2WD acrylic differential-drive platform | — |
| Controller | ESP32-S3 | Target: `esp32s3` |
| Battery | 3S Li-ion/LiPo pack (11.1 V nominal / 12.6 V full, 10 A discharge) | 5.5×2.1 mm barrel cable → XT60 harness |
| Main protection | Inline automotive blade fuse holder + **5 A** fuse (orange) | In series on positive (`+`) battery rail, 18 AWG harness |
| 5 V regulator | LM2596S buck converter with digital voltmeter | Calibrated to **5.0 V** (`OUT` display `4.9`–`5.1 V`) |
| Motor driver | MakerEdu MKE-M18 (BD62130 dual-channel I²C) | I²C address `0x40`, raw 6-byte protocol (`motor_protocol.hpp`) |
| Drive motors | 2× JGA25-370 DC geared motors w/ integrated encoder (red V2.3 PCB) | 6-wire bundle per motor |
| IMU | GY-521 (MPU-6050 6-axis) | I²C address `0x68`, 3.3 V logic, `AD0` unconnected |
| LiDAR | LDROBOT LD14 (`LDS14_TRANS_V1.4`) | 4-wire harness, 115200 baud UART, ~6 Hz scan rate |

## Power Distribution & Safety Rules

- **12 V rail:** Battery → 5 A inline fuse → XT60 split →
  - MKE-M18 `8-13V` / `GND` screw terminals
  - LM2596S `IN+` / `IN-` screw terminals
- **5.0 V rail:** LM2596S `OUT+` / `OUT-` (calibrated to `5.0 V`) → LD14 Red (`P5V_A`) and Black (`GND1`).
- **Ground topology:**
  - Route LD14 Black (`GND1`, ~250–600 mA motor return) **directly** to LM2596S `OUT-` so LiDAR motor current does not cross the ESP32 PCB.
  - Tie low-current grounds together on a single hub connected to ESP32-S3 `GND`: MKE-M18 I²C `GND`, GY-521 `GND`, Left & Right encoder Black (`GND`), and one reference jumper from LM2596S `OUT-`.
- **USB safety (`J1` jumper):** Keep the **MKE-M18 `J1` jumper set to `OFF`** whenever the ESP32-S3 is plugged into a computer via USB to prevent 5 V back-feeding into the USB port.
- **Encoder / IMU voltage:** Power GY-521 `VCC` and both JGA25-370 encoder Blue (`VCC`) wires from ESP32-S3 **`3V3`** (never 5 V or motor power).

## ESP32-S3 Pinout & Wire Colors

| Component | Wire Color / Pin | ESP32-S3 Pin | Firmware Kconfig Key |
| --- | --- | --- | --- |
| MKE-M18 (`0x40`) I²C | Black (`GND`) | `GND` (hub) | — |
| MKE-M18 (`0x40`) I²C | Red (`5V`) | `5V` / `VBUS` (`J1 = OFF`) | — |
| MKE-M18 (`0x40`) I²C | Yellow (`SDA`) | **`GPIO 8`** (shared) | `CONFIG_AMR_I2C_SDA=8` |
| MKE-M18 (`0x40`) I²C | Green (`SCL`) | **`GPIO 9`** (shared) | `CONFIG_AMR_I2C_SCL=9` |
| GY-521 MPU-6050 (`0x68`) | `VCC` / `GND` | `3V3` / `GND` (hub) | — |
| GY-521 MPU-6050 (`0x68`) | `SDA` / `SCL` | **`GPIO 8`** / **`GPIO 9`** (shared) | `CONFIG_AMR_IMU_I2C=0x68` |
| Left JGA25-370 Motor | Red (`M1`), White (`M2`) | MKE-M18 motor block 1 | — |
| Left JGA25-370 Encoder | Blue (`VCC`), Black (`GND`) | `3V3` / `GND` (hub) | — |
| Left JGA25-370 Encoder | Yellow (`C1`/A), Green (`C2`/B) | **`GPIO 4`** / **`GPIO 5`** | `CONFIG_AMR_LEFT_A=4`, `CONFIG_AMR_LEFT_B=5` |
| Right JGA25-370 Motor | Red (`M1`), White (`M2`) | MKE-M18 motor block 2 | — |
| Right JGA25-370 Encoder | Blue (`VCC`), Black (`GND`) | `3V3` / `GND` (hub) | — |
| Right JGA25-370 Encoder | Yellow (`C1`/A), Green (`C2`/B) | **`GPIO 6`** / **`GPIO 7`** | `CONFIG_AMR_RIGHT_A=6`, `CONFIG_AMR_RIGHT_B=7` |
| LD14 LiDAR (`LDS14_TRANS_V1.4`) | Red (`P5V_A`), Black (`GND1`) | LM2596S `OUT+` (5.0 V) / `OUT-` | — |
| LD14 LiDAR | Yellow (`TX`, 3.3 V UART) | **`GPIO 18`** (`UART1 RX`, 115200 8N1) | `CONFIG_AMR_LIDAR_RX=18` |
| LD14 LiDAR | Green (`PWM1`) | **`GPIO 16`** (SW start/stop) or `GND` (6 Hz auto-spin) | *(see LD14 PWM note below)* |

### LD14 Software Start/Stop PWM Note

`firmware/esp32_robot_controller/main/peripherals.cpp` currently configures only `CONFIG_AMR_LIDAR_RX` (`UART_NUM_1` at 115200 baud) and does not drive a PWM output pin:

- For **automatic 6 Hz spin** with unmodified firmware, connect LD14 Green (`PWM1`) to `GND` (`OUT-`).
- For **software start/stop on `GPIO 16`**, add LEDC PWM support (24 kHz, 8-bit; 50% duty = `128` for >100 ms to unlock external PWM mode, ~45% duty = `115` to run at ~6 Hz, `0` to stop) to `peripherals.cpp`.

## Calibration Status (Pending Bench Measurement)

Update `firmware/esp32_robot_controller/sdkconfig.physical-bench` once measured on the lifted chassis:

| Parameter | Current Value | Status | How to Measure |
| --- | --- | --- | --- |
| `CONFIG_AMR_MOTOR_I2C` | `0x40` | Needs I²C scan confirmation | Run I²C scanner on `GPIO 8`/`9` |
| `CONFIG_AMR_IMU_I2C` | `0x68` | Needs I²C scan confirmation | Verify `WHO_AM_I` (`0x75`) == `0x68` |
| `CONFIG_AMR_LEFT_COUNTS` | `0` *(unset)* | Pending | Spin left wheel 1 exact turn forward (4× quadrature PCNT) |
| `CONFIG_AMR_RIGHT_COUNTS` | `0` *(unset)* | Pending | Spin right wheel 1 exact turn forward (4× quadrature PCNT) |
| `CONFIG_AMR_LEFT_REVERSED` | `n` | Pending | Set `y` if forward wheel rotation counts negative |
| `CONFIG_AMR_RIGHT_REVERSED` | `n` | Pending | Set `y` if forward wheel rotation counts negative |
| `CONFIG_AMR_LEFT_MOTOR_REVERSED` | `n` | Pending | Set `y` if positive command spins left wheel backward |
| `CONFIG_AMR_RIGHT_MOTOR_REVERSED` | `n` | Pending | Set `y` if positive command spins right wheel backward |
| `CONFIG_AMR_WHEEL_BASE_MM` | `0` *(unset)* | Pending | Measure center-to-center distance between left & right tires (mm) |
| `CONFIG_AMR_LINEAR_LIMIT_MM_S` | `0` *(unset)* | Pending | Measure calibrated maximum wheel linear speed (mm/s) |
| `CONFIG_AMR_LIDAR_OFFSET_BINS` | `0` | Pending | Verify LD14 0° heading against a known front target (whole degrees) |
| `CONFIG_AMR_MAX_DUTY` | `0` *(motion disabled)* | Keep `0` until stopped sensor/link checks pass | Raise conservatively only during supervised drive checks |

## Building Firmware with This Hardware Overlay

Once ESP-IDF v6.1.1 is activated and the calibration values above are filled in:

```bash
idf.py -C firmware/esp32_robot_controller \
  -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.physical-bench" \
  build
```
