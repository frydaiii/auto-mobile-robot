# Tech Stack Decisions — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| Decision | Choice | Rationale | Alternatives Rejected |
|---|---|---|---|
| Language & Runtime | Python 3 (`target-version = "py312"`, running on Ubuntu 26.04 Python 3.14) inside existing `amr_bringup` package | Matches existing brownfield `LaptopMappingService`, `SimulationProfile`, and `PhysicalRuntime` with zero new build/packaging dependencies | Adding a separate C++ daemon for IPC bridging (unnecessary complexity) |
| Map Transfer Socket | Stdlib `socket.AF_UNIX` `SOCK_STREAM` with `uint32_be` length-prefixed JSON + `zlib` level 1 + `base64` | Eliminates Linux `SOCK_SEQPACKET` `16 KiB` / `~212 KiB` `EMSGSIZE` truncation using 100% stdlib offline primitives | Increasing `PACKET_MAX` on `SOCK_SEQPACKET` (still kernel-capped) or adding gRPC/protobuf (heavy third-party deps) |
| Physical Manual Limiter | Reuse existing pure-Python `CommandGate(require_bumpers=False)` inside `PhysicalMotionGate` | Single source of truth for `±0.15 m/s`, `±0.60 rad/s`, and `60 RPM` differential-drive clamping; aligns with assembled 2WD robot lacking physical bumpers | Duplicating clamping arithmetic ad hoc in `physical_robot_adapter.py` |
| C3 Firmware Protocol | Keep `firmware/esp32_robot_controller/core/controller.hpp` unchanged | Verified `RobotController::stop()` transitions cleanly to `DriveState::stopped` (`Fault::none`) and `permission()` accepts fresh `authorization_id`; zero firmware flashing required | Modifying ESP32-S3 C3 wire format or watchdog firmware |
