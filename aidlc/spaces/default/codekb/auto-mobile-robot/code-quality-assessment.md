# Code Quality Assessment

## Test Suite & Coverage

- **Breadth & Structure**:
  - **24 ROS/Application `pytest` modules** (`ros2_ws/src/amr_bringup/test/`): Cover pure domain logic, real `rclpy` node timers/subscriptions, Xacro-to-SDFormat validation, center-of-mass pitch stability, `SimulationProfile` Unix SEQPACKET peer-credential security, live Gazebo `actuator.sock` lease expiration (`<= 100 ms` stop after `SIGKILL`), `MapStore` crash recovery, `SessionCoordinator` checkpoint budgets, `Nav2PlannerClient` blocking/async replanning, `ExplorationPlanner` frontier clustering/blacklisting, scan-to-map relocalization, 100 m² live mapping & 2-hour endurance (`test_u2_laptop_mapping_live_acceptance.py`), and C3 UDP handshake/replay/flood/permission-window safety.
  - **5 Root Python test modules** (`tests/`): Cover tamper-evident release archive packing/extraction (`test_release_archive.py`), C4–C6 qualification validation and GitHub redirect token stripping (`test_release_evidence.py`), release CLI atomic promotion (`test_release_cli.py`), relocated `run.sh` workspace execution (`test_run_skill.py`), and USB serial hardware diagnostics (`test_physical_hardware.py`).
  - **3 C++17 Host `CTest` executables + Loopback Fixture** (`firmware/esp32_robot_controller/host/`): Verify C3 binary wire conformance (`wire_vector.txt`), out-of-order window renewal sequence fences (`u3_controller`), LD14 CRC/revolution assembly & MKE-M18 motor framing (`u3_acquisition`), and 2-hour loopback UDP endurance (`u3_robot_fixture`).
- **Enforced Coverage Policy**: `ros2_ws/.coveragerc` enables branch coverage (`branch = True`) across `src/amr_bringup/amr_bringup` and `src/amr_bringup/launch` with a hard **`fail_under = 90`** gate executed on every push/PR in `scripts/amr_release_checks.sh quick`.

## Linting, Formatting & CI/CD Rigor

- **Automated Lint Gate (`.github/workflows/amr-release.yml` `lint` job)**:
  - Enforces LF line endings and `#!` shebangs on `scripts/*.sh` (backed by `.gitattributes`).
  - Runs `shellcheck scripts/*.sh`.
  - Runs `ruff check` and `ruff format --check` across `scripts`, `tests`, and `ros2_ws/src/amr_bringup` (`ruff.toml`).
  - Runs `clang-format --dry-run --Werror` across all C++ sources/headers in `ros2_ws/src/amr_simulation/src` and `firmware/esp32_robot_controller`.
- **Supply-Chain & Security Hygiene**:
  - GitHub Actions are pinned by full 40-char commit SHA (`persist-credentials: false`, least-privilege `contents: read`).
  - `ros2-apt-source` `.deb` download in `amr_release_checks.sh` verifies an exact SHA-256 checksum (`sha256sum --check --strict`).
  - `_GitHubRedirect` in `scripts/release_evidence.py` strips `Authorization` bearer headers on cross-origin HTTPS artifact storage redirects.
  - Firmware zeroizes HMAC inner/outer SHA pads with `mbedtls_platform_zeroize` and enforces a compile-time `<= 64 KiB` static buffer budget (`endpoint.hpp:175`).

## Documentation Quality

- High-signal, evidence-oriented documentation in `README.md`, `ros2_ws/VALIDATION.md`, `docs/physical-robot-hardware.md`, `docs/release-packaging.md`, `firmware/esp32_robot_controller/C3-WIRE.md`, and `COMMISSIONING.md`.
- Consistently distinguishes software fixture checks from supervised physical hardware measurements (`CommissioningRecord` `pending-physical-check`).
- **Minor Documentation Drift Found**: `docs/release-packaging.md:64–66` still states that `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py` is absent, whereas that acceptance suite now exists in the repository.

## Technical Debt & Architectural Hotspots for Upcoming Work

1. **Physical Manual-Mode Lockout (`physical_robot_adapter.py:416–471`)**: `PhysicalMotionGate` hardcodes `mode = 'autonomous'` and `request_mode(mode)` rejects `'manual'`, while `PhysicalRobotAdapter.drive()` requires an active C3 `DRIVE_PERMISSION` window (`self._window != ZERO_ID`). Supporting supervised web-based `manual` driving and stationary `manual <-> autonomous` switching on the physical robot requires extending `PhysicalMotionGate` and `physical_mapping_node.py` without weakening C3's 250 ms watchdog or 2000 ms permission window.
2. **Three Coexisting Simulation Launch Paths & Legacy Runner (`launch/*.launch.py`, `run.sh`)**: `mapping.launch.py` (Stage 1 `CommandGate` + `teleop_twist_keyboard`), `simulation_profiles.launch.py` (`SimulationProfile`), and `laptop_mapping.launch.py` (`with_sim:=true`) overlap; `README.md` and `.agents/skills/run-amr-project/scripts/run.sh` (tested by `tests/test_run_skill.py`) still point to `mapping.launch.py` + `teleop_twist_keyboard`.
3. **Split Control vs. Visualization IPC & Missing Grid Origin in Visualization Snapshot**:
   - In simulation, manual drive and mode switching live on `SimulationProfile`'s `operator.sock`, whereas session state and `visualization_snapshot()` live on `LaptopMappingService`'s `laptop_operator.sock` / `laptop_status.sock`.
   - `LaptopMappingService.visualization_snapshot()` (`laptop_mapping_node.py:424–448`) returns `width`, `height`, `resolution`, `occupancy`, and world-frame `pose`, but omits `origin` (`(origin_x, origin_y)` from `OccupancyGrid`), which a map canvas needs to project world-frame `(pose.x, pose.y)` onto grid pixel coordinates accurately when `origin != (0.0, 0.0)`.
4. **Strict Release Archive Allowlist (`scripts/release_archive.py:16–78`)**: `_allowed()` and `ROS_COMMANDS` reject any file path or extension not explicitly listed (such as web UI `.html`, `.js`, `.css`, `.svg`, or new console scripts), so release packaging rules must be updated in lockstep with new web UI assets or executables.
5. **Dual C++ Formatting Styles**: Root `.clang-format` uses 4-space LLVM style (applied to `firmware/`), whereas `ros2_ws/src/amr_simulation/.clang-format` uses 2-space Google-derived style (applied to `amr_simulation/src/`). Contributors must format C++ files from their respective directory context so CI `clang-format --dry-run --Werror` passes.
6. **Simulation vs. Physical Wheel Track Defaults**: `config/hardware.yaml` and `OdometryPoseTracker` default to `wheel_separation = 0.220 m`, while the assembled 2WD robot measures `160 mm` (`0.160 m` in `sdkconfig.physical-bench`).
