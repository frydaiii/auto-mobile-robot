# U3 Robot Integration Logical Components

## Component Inventory and Failure Domains

| Component | Host / Failure Domain | Responsibilities | Blast Radius & Isolation |
| --- | --- | --- | --- |
| `C3CodecAndAuth` | Shared protocol spec (Python on laptop + C++17 on ESP32-S3) | Compact binary framing (<= 1200 B), `hello` HMAC-SHA256 handshake, epoch session key derivation, per-message MAC verification | Stateless pure codec; malformed frames dropped before state mutation |
| `PhysicalRobotAdapter` (`RobotInterface`) | Off-robot laptop (`ros2_ws/src/amr_bringup`) | UDP socket I/O, per-stream C1 freshness/health tracking, C1 drive result validation, `ControllerDriveWindow` renewal, `gateEpoch` inhibition latch & resync | Isolated from U2 mapping/storage; WiFi loss latches `inhibited` without crashing U2 |
| `PhysicalProfileLaunch` | Off-robot laptop (`ros2_ws/src/amr_bringup/launch`) | C2 fail-closed composition injecting `PhysicalRobotAdapter` into U2 `LaptopMappingService` with `charging_return_supported=False` | Startup failure leaves robot stopped and does not alter simulation launch |
| `RobotControllerCore` (`RobotController`) | ESP32-S3 firmware (`firmware/esp32_robot_controller`, host-testable C++17 core) | LD14/encoder/IMU acquisition, strict-priority control queue, `ControllerDriveWindow` sequence & monotonic watchdog, MKE-M18 zero-PWM local stop | Independent hardware safety domain; stops motors even if laptop freezes or WiFi drops |
| `PhysicalFixturesAndC6Evidence` | Development / CI host (`ros2_ws/src/amr_bringup/test`) | Deterministic `physical-profile-fixture` and `physical-link-fixture` tests, C6 evidence generator separating software vs `pending-physical-check` | Offline test-only; zero live hardware credentials or endpoints |

## Sources

- [U3 functional spec](../functional-design/functional-spec.md), [performance requirements](../nfr-requirements/performance-requirements.md), [security requirements](../nfr-requirements/security-requirements.md), [scalability requirements](../nfr-requirements/scalability-requirements.md), [reliability requirements](../nfr-requirements/reliability-requirements.md), [observability requirements](../nfr-requirements/observability-requirements.md), [tech stack](../nfr-requirements/tech-stack-decisions.md), and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
