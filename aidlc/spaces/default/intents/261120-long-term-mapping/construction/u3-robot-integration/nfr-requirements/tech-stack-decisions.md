# U3 Robot Integration Tech Stack Decisions

## Decisions

| Layer | Selection | Rationale | Source |
| --- | --- | --- | --- |
| Laptop physical adapter & C3 client | Python 3 in `ros2_ws/src/amr_bringup` (stdlib `socket`, `hmac`, `hashlib`, `struct`, `rclpy`) | Matches existing `amr_bringup` stack, requires zero external cloud/third-party runtime dependencies, and integrates directly into the existing 90% branch-coverage pytest suite (`ros2_ws/.coveragerc`). | [technology-stack.md](../../../../../codekb/auto-mobile-robot/technology-stack.md), NFR6, NFR7 |
| ESP32-S3 firmware (`RobotController`) | C++17 (ESP-IDF / PlatformIO-compatible portable C++ core with host-compilable CMake/ctest unit-testable state machine) | Runs natively on ESP32-S3 for deterministic UART (LD14), PCNT/GPIO (encoders), I2C (MPU6050), and PWM (MKE-M18) control, while keeping the C3 protocol and watchdog state machine testable offline on the development host with zero dynamic heap allocation in the control loop. | [requirements.md](../../../inception/requirements-analysis/requirements.md), FR9, NFR1.1, NFR6.1 |
| Local WiFi transport (C3) | Authenticated UDP datagrams (single MTU-safe <= 1200-byte compact binary framing with fixed 24-byte header + typed payload + 32-byte HMAC-SHA256 tag); application-level ack/retry for `hello`, `drivePermission`, and `stop` | Avoids TCP head-of-line blocking and kernel retransmission stalls that violate `NFR1.2` freshness/watchdog bounds; binary framing eliminates JSON heap allocation on ESP32-S3 (`NFR1.1`); fits 10 Hz LD14 scan packets (segmented by scan sector if needed) within single-datagram MTU; per-message HMAC-SHA256 satisfies `NFR7.2`. | [contract-summary.md](../../../inception/contract-design/contract-summary.md), NFR1.1–NFR1.3, NFR7.2 |
| Physical profile launch (C2) | ROS 2 Python launch file (`physical_mapping.launch.py`) injecting the U3 physical adapter into U2's `LaptopMappingService` | Preserves explicit U3-to-U2 C2 composition without making U2 depend on hardware. | [functional-spec.md](../functional-design/functional-spec.md), C2 |

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
