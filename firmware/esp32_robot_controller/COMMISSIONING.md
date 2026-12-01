# U3 physical profile commissioning

## Build and software verification

Use Ubuntu 26.04 with ROS 2 Lyrical, ESP-IDF v6.1.1 for ESP32-S3, and a C++17
host compiler with CMake, CTest and OpenSSL development headers. From the
repository root, activate ESP-IDF and build the ESP32-S3 artifact. The default
hardware settings deliberately leave motion disabled. Build separately with
the verified settings for the board used during commissioning.

```bash
idf.py -C firmware/esp32_robot_controller build
cmake -S firmware/esp32_robot_controller/host -B firmware/esp32_robot_controller/build/host
cmake --build firmware/esp32_robot_controller/build/host
ctest --test-dir firmware/esp32_robot_controller/build/host --output-on-failure -R '^u3_(codec|controller|acquisition)$'
```

Use the recorded U3 test instructions for the Python and ROS fixtures. The
named two-hour test must be selected by node name or enabled with
`AMR_RUN_ENDURANCE=1`. It sends 10 complete scans, 50 samples each of encoder
and IMU data, and 20 drive proposals per second to the loopback fixture.
This is a software workload. The installed LD14 normally delivers 6 Hz and
must be measured separately. Measure its actual cadence and orientation on
the physical unit.

## Prepare the dedicated Wi-Fi link

1. Disconnect the access point's internet uplink and verify it permits local
   peer-to-peer traffic. Give the laptop and controller stable private
   addresses on that subnet. Join both to the access point.
2. Copy `physical_mapping.template.yaml` to a local file. Set the laptop's
   Wi-Fi interface, both reserved addresses, and the actual network prefix.
   The default C3 ports are 31415 on the laptop and 31414 on the controller.
3. In an owner-only runtime directory, create `robot.psk` containing 32
   cryptographically random binary bytes and set its mode to `0600`. Keep
   the runtime and map roots private. Provision the same key into the
   controller's ESP-IDF NVS partition under namespace `amr_robot`. The
   table lists the required entries.

   | Entry | NVS type | Value |
   | --- | --- | --- |
   | `ssid` | string | Dedicated access point SSID |
   | `wifi_password` | string | Its WPA2 passphrase |
   | `laptop_ip` | string | Reserved laptop IPv4 address |
   | `peer_identity` | string | Identity matching the laptop configuration, at most 16 UTF-8 bytes |
   | `psk` | blob | The exact 32 key bytes |
   | `boot_count` | u64 | Created on first startup. Preserve it on compatible updates. |

   Use Espressif's NVS partition generator and the device's actual partition
   table when provisioning. Keep the local provisioning inputs and image out
   of source control, release bundles and logs. Fresh or intentionally erased
   NVS requires explicit credential provisioning again.

## Supervised checks

Verify the exact ESP32-S3 pinout, I²C addresses, electrical levels, wheel
track, encoder counts and polarity, motor polarity, and duty limits before
enabling motion. Use the LD14's 115200-baud stream and check scan orientation
with a known target. For stopped network and sensor checks, build with the
verified pinout and encoder configuration, keep the motors isolated, and
leave `AMR_MAX_DUTY` at zero. The default build leaves the pinout unset.

Source the built ROS workspace and use the dedicated physical entry point.
Substitute the actual absolute paths in this command.

```bash
ros2 launch amr_bringup physical_mapping.launch.py \
  runtime_dir:=/absolute/private/runtime \
  map_root:=/absolute/private/maps \
  physical_config:=/absolute/private/physical_mapping.yaml
```

Verify the authenticated stopped handshake and fresh LD14, encoder, and IMU
data before considering the drive check. With the chassis supported in a
controlled test area and an independent way to remove motor power, measure
stopping after laptop commands cease, after Wi-Fi loss, and after loss of
ESP32-to-driver communication. The ESP32 controller expires drive after
at most 250 ms and requests zero output within the following 100 ms. The
MKE-M18 requests also carry a 100 ms driver-side time limit. Neither a log
line nor an I²C acknowledgement measures actual motor output. Measure that
output independently and retain the timing evidence.

Rejoin Wi-Fi with the robot stopped. Confirm that expired commands, old
authorization, and traffic recovery alone do not restart motion. Use the
operator's explicit resume path only once inputs, pose, and map state are
eligible. Keep the last usable map if a check fails. Reinstall the previous
compatible laptop and controller pair when a firmware or profile rollback
is needed. Automated verification builds an image and exercises a host
fixture. Physical outcomes remain pending until the supervised checks pass.

## Evidence handoff

Record the software fixture outcomes using the versioned C6
`CommissioningRecord` type. Include check, profile, environment, source
revision, interface versions, and outcome. Record the hardware checks in
the `physical-robot` environment. Provide the app image digest, SDK version,
test results and matching revision to release packaging. A disabled-default
firmware build is evidence that the target compiles. Hardware commissioning
uses a separate verified configuration and does not inherit a software pass.

## Hardware references

- [LDROBOT LD14 vendor launch defaults](https://github.com/ldrobotSensorTeam/ldlidar_ros2/blob/master/launch/ld14.launch.py)
- [MakerEdu raw MKE-M18 protocol](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE)
- [InvenSense MPU6050 register map](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Register-Map.pdf)
- [Espressif ESP32-S3 SDK v6.1.1](https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32s3/get-started/)
