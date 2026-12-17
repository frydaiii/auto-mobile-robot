# Developer Code Scan — `auto-mobile-robot`

## Developer Code Scan Results

### Scan Coverage
- **Analyzed deeply**:
  - `./`
  - `README.md`
  - `.gitignore`
  - `.gitattributes`
  - `ruff.toml`
  - `.clang-format`
  - `.github/workflows/amr-release.yml`
  - `.agents/skills/run-amr-project/`
  - `docs/`
  - `scripts/`
  - `tests/`
  - `ros2_ws/.coveragerc`
  - `ros2_ws/VALIDATION.md`
  - `ros2_ws/src/amr_bringup/`
  - `ros2_ws/src/amr_description/`
  - `ros2_ws/src/amr_simulation/`
  - `firmware/esp32_robot_controller/`
- **Skimmed only**:
  - `docs/superpowers/`
- **Left out**:
  - `.git/`
  - `.antigravity/`
  - `.codex/`
  - `.agents/agents/`
  - `.agents/plugins/`
  - `.agents/skills/aidlc*`
  - `aidlc/`
  - `ros2_ws/aidlc/`
  - `ros2_ws/build/`
  - `ros2_ws/install/`
  - `ros2_ws/log/`
  - `firmware/esp32_robot_controller/build/`
  - `log/`
  - `.pytest_cache/`
  - `__pycache__/`

### Packages Found
- `amr_bringup` (`ros2_ws/src/amr_bringup/`) — ROS 2 `ament_python` package (`0.1.0`, Apache-2.0) — Launch entry points (`mapping.launch.py`, `simulation_profiles.launch.py`, `laptop_mapping.launch.py`, `physical_mapping.launch.py`, `nav2_planner.launch.py`), Stage 1 command gating and hardware sensor adaptation, switchable simulation mode gate and Unix SEQPACKET profile server, multi-session `LaptopMappingService` (`MapStore`, `SessionCoordinator`, `SlamToolboxBackendAdapter`, `ExplorationPlanner`, `Nav2PlannerClient`, `RecoveryController`), authenticated C3 UDP `PhysicalRobotAdapter`/`PhysicalMotionGate`, operator CLIs (`simulation_operator`, `laptop_mapping_operator`), YAML/RViz configurations, and 24 pytest regression/integration suites.
- `amr_description` (`ros2_ws/src/amr_description/`) — ROS 2 `ament_cmake` package (`0.1.0`, Apache-2.0) — Parameterized URDF/Xacro differential-drive robot model (`urdf/amr.urdf.xacro`) configuring chassis geometry, wheels, passive caster, LDROBOT LD14 2D LiDAR, MPU-6050 IMU, dual front VL53L0X ToF fans, three contact bumper zones, `amr_simulation::BumperState`, and conditional `gz::sim::systems::DiffDrive` vs. `amr_simulation::ModeProfile` actuation.
- `amr_simulation` (`ros2_ws/src/amr_simulation/`) — ROS 2 `ament_cmake` C++17 package (`0.1.0`, Apache-2.0) — Indoor 6 m × 6 m Gazebo Sim world (`worlds/indoor.sdf`), `ros_gz_bridge` topic mapping (`config/bridge.yaml`), native Gazebo contact snapshot plugin (`src/bumper_state.cpp` -> `libamr_bumper_state.so`), and native Gazebo lease-enforced actuator/sensor capture plugin (`src/mode_profile_system.cpp` -> `libamr_mode_profile.so`).
- `amr_robot_controller` (`firmware/esp32_robot_controller/`) — ESP-IDF v6.1.1 C++17 firmware project (`esp32s3` target) — Header-only zero-heap protocol/controller core (`core/*.hpp`), ESP32-S3 FreeRTOS runtime for Wi-Fi station + authenticated C3 UDP + I²C MKE-M18/MPU-6050 + UART1 LD14 + PCNT quadrature encoders (`main/*`), OpenSSL-backed host CTest verification and loopback fixture (`host/*`), and Arduino USB serial hardware diagnostic sketch (`bench_diag/bench_diag.ino`).
- `scripts` (`scripts/`) — Root Python 3 and Bash operational/release package — USB serial hardware verification runner (`hw_verify.py`), multi-tier CI/qualification runner (`amr_release_checks.sh`), GitHub Actions qualification fetcher and validator (`release_evidence.py`), allowlisted relocatable tarball builder/verifier (`release_archive.py`), and release CLI (`amr_release.py`).

### Build System
- **Type**: Multi-toolchain hybrid — `colcon` (`ament_python` + `ament_cmake`) for `ros2_ws/src/`, ESP-IDF v6.1.1 CMake (`idf.py`, `esp32s3`) for `firmware/esp32_robot_controller/`, standalone CMake 3.20 + CTest (`OpenSSL::Crypto`, C++17) for `firmware/esp32_robot_controller/host/`, `arduino-cli` (`esp32:esp32:esp32s3`) for `bench_diag/bench_diag.ino`, and direct Python 3 module execution for `scripts/` and `tests/`.
- **Config Files**:
  - `ros2_ws/src/amr_bringup/package.xml`, `setup.py`, `setup.cfg`
  - `ros2_ws/src/amr_description/package.xml`, `CMakeLists.txt`
  - `ros2_ws/src/amr_simulation/package.xml`, `CMakeLists.txt`, `.clang-format`
  - `ros2_ws/.coveragerc`
  - `firmware/esp32_robot_controller/CMakeLists.txt`, `main/CMakeLists.txt`, `main/Kconfig.projbuild`, `sdkconfig.defaults`, `sdkconfig.physical-bench`, `host/CMakeLists.txt`
  - `ruff.toml`, `.clang-format`, `.github/workflows/amr-release.yml`
- **Build Dependencies**:
  - `amr_bringup` (exec) -> `amr_description`, `amr_simulation`, `rclpy`, `geometry_msgs`, `nav_msgs`, `nav2_msgs`, `nav2_costmap_2d`, `nav2_lifecycle_manager`, `nav2_navfn_planner`, `nav2_planner`, `ros_gz_bridge`, `ros_gz_interfaces`, `ros_gz_sim`, `robot_state_publisher`, `rviz2`, `sensor_msgs`, `slam_toolbox`, `std_msgs`, `teleop_twist_keyboard`, `tf2_msgs`, `xacro`, `python3-yaml`
  - `amr_description` (exec) -> `xacro` (references `libamr_bumper_state.so` and `libamr_mode_profile.so` from `amr_simulation` at runtime)
  - `amr_simulation` (build/exec) -> `gz_sim_vendor`, `gz-sim`, `ros_gz_sim`, `ros_gz_bridge`, `ros_gz_interfaces`, `sensor_msgs`, `nav_msgs`, `geometry_msgs`, `rosgraph_msgs`, `tf2_msgs`
  - `amr_robot_controller` -> ESP-IDF `v6.1.1` (`esp_driver_gpio`, `esp_driver_i2c`, `esp_driver_pcnt`, `esp_driver_uart`, `esp_wifi`, `lwip`, `mbedtls`, `nvs_flash`); host suite -> `OpenSSL::Crypto`

### APIs Discovered
- **ROS 2 Topics & Actions (`amr_bringup`, `amr_simulation`)** — `ros2_ws/src/amr_simulation/config/bridge.yaml`, `ros2_ws/src/amr_bringup/amr_bringup/` — 19 topics (`/cmd_vel`, `/cmd_vel_safe`, `/simulation_unused_drive`, `/scan`, `/odom`, `/tf`, `/tf_static`, `/robot_description`, `/joint_states`, `/map`, `/global_costmap/costmap`, `/plan`, `/imu/data_raw`, `/encoder_ticks`, `/range/{left,right}`, `/bumper/{left,center,right}`, `/simulation_profile/{observation,status,fault}`) plus 1 ROS 2 action (`/compute_path_to_pose` via `nav2_msgs/action/ComputePathToPose`).
- **Simulation Operator & Coordinator Unix `SOCK_SEQPACKET` IPC (C4/C1)** — `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py` — 2 UID-checked (`SO_PEERCRED`, `0700` `runtime_dir`) sockets:
  - `operator.sock`: 4 JSON operations (`state`, `mode`, `drive`, `stop`)
  - `coordinator.sock`: 6 JSON operations (`state`, `ack`, `resume`, `authorize`, `drive`, `stop`)
- **Native Gazebo Actuator & Capture Unix `SOCK_SEQPACKET` IPC** — `ros2_ws/src/amr_simulation/src/mode_profile_system.cpp` — `actuator.sock` supporting 2 inbound commands (`bind <epoch>`, `lease <epoch> <seq> <expires_ns> <linear> <angular>`) and 6 outbound text messages (`bound`, `rejected binding`, `rejected lease`, `applied motion|zero`, `epoch`, `sample`).
- **Laptop Mapping Operator & Status Unix `SOCK_SEQPACKET` IPC (C7 v1.1.0)** — `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py` — 2 UID-checked (`SO_PEERCRED`, `0700` `runtime_dir`) JSON sockets:
  - `laptop_operator.sock`: 8 commands (`create-map`, `select-map`, `start`, `resume`, `pause`, `stop`, `inspect-map`, `status`)
  - `laptop_status.sock`: 2 read-only commands (`status`, `inspect-map` returning `visualization_snapshot()` with occupancy cells, dimensions, resolution, pose, and `poseValidity`)
- **Physical Link C3 Authenticated Binary UDP Protocol (v1)** — `ros2_ws/src/amr_bringup/amr_bringup/physical_link.py`, `firmware/esp32_robot_controller/core/codec.hpp`, `C3-WIRE.md` — 9 HMAC-SHA256 authenticated UDP frame kinds (`HELLO_INIT=1`, `HELLO_CHALLENGE=2`, `HELLO_CONFIRM=3`, `OBSERVATION=4` [streams `1=lidar`, `2=wheel_feedback`, `3=imu`], `HEALTH=5`, `DRIVE_PERMISSION=6`, `DRIVE=7`, `STOP=8`, `ACK=9`) on ports `31415` (laptop) <-> `31414` (ESP32-S3).
- **MakerEdu MKE-M18 Raw I²C Protocol & Bench Serial Diagnostic JSON Protocol** — `core/motor_protocol.hpp` (6-byte I²C motor packet with 100 ms driver timeout at `0x40`), `bench_diag/bench_diag.ino` + `scripts/hw_verify.py` (8 USB serial 115200-baud commands: `PING`, `I2C`, `IMU`, `LIDAR [ms]`, `ENC`, `ZERO`, `STOP`, `MOTOR <ch> <duty> <ms>`).
- **CLI Entry Points** — 7 ROS 2 executables in `setup.py` (`command_gate`, `hardware_feedback`, `simulation_profile`, `simulation_operator`, `laptop_mapping`, `laptop_mapping_operator`, `physical_mapping`) plus 3 root scripts (`scripts/amr_release.py`, `scripts/amr_release_checks.sh`, `scripts/hw_verify.py`) and `.agents/skills/run-amr-project/scripts/run.sh`.

### Frameworks & Libraries
- **Python**: `3.14` target on Ubuntu 26.04 LTS (compatibility floor `>=3.12` in `ruff.toml`) — application services, ROS 2 nodes, IPC servers, planners, release tooling.
- **ROS 2**: `Lyrical` (`/opt/ros/lyrical`) — `rclpy`, `launch`, `launch_ros`, `ament_python`, `ament_cmake`, `slam_toolbox` (`CeresSolver`), `nav2_planner` (`NavfnPlanner`), `nav2_costmap_2d`, `nav2_lifecycle_manager`, `robot_state_publisher`, `xacro`, `rviz2`, `teleop_twist_keyboard`.
- **Gazebo**: `Gazebo Sim 10 (Jetty)` (`gz-sim`, `ros_gz_sim`, `ros_gz_bridge`, `ros_gz_interfaces`) — physics, sensors (`gpu_lidar`, `imu`, `contact`), custom C++17 system plugins.
- **ESP-IDF**: `v6.1.1` (exact version enforced in `firmware/esp32_robot_controller/CMakeLists.txt`) — FreeRTOS 1000 Hz runtime, hardware SHA-256 HMAC, `lwip` UDP sockets, `nvs_flash`, `esp_wifi`, `i2c_master`, `pulse_cnt`, `uart`.
- **OpenSSL**: `OpenSSL::Crypto` (system `libssl-dev`) — host C++17 HMAC-SHA256 verification for firmware `core/` headers.
- **PyYAML**: `python3-yaml` — runtime and launch configuration parsing.
- **Testing & Quality**: `pytest`, `unittest` (stdlib), `coverage.py` (`branch = True`, `fail_under = 90`), `CTest`, `ruff`, `clang-format`, `shellcheck`.

### User Interface
- **UI library**: None (no web, desktop GUI, or mobile frontend code exists in the repository; visualization today relies exclusively on upstream desktop `rviz2` configured by `ros2_ws/src/amr_bringup/config/mapping.rviz`, while control uses terminal CLIs `teleop_twist_keyboard`, `simulation_operator`, and `laptop_mapping_operator`).
- **Shared components**: None
- **Screen patterns**: None
- **Theme tokens**: None

### Test Coverage
- **Test Directories**:
  - `ros2_ws/src/amr_bringup/test/` (24 pytest files covering C1–C7 unit, ROS node, Gazebo launch/plugin, Nav2 planner, frontier explorer, session persistence, relocalization, 100 m² mapping workload, and physical C3 UDP link/profile tests)
  - `tests/` (5 test files: 4 `unittest` suites for release evidence/archive/CLI and `run.sh` relocation + 1 `pytest` suite `test_physical_hardware.py` with unit fakes and opt-in `AMR_HW_TEST=1` hardware checks)
  - `firmware/esp32_robot_controller/host/` (3 C++17 CTest executables `u3_codec`, `u3_controller`, `u3_acquisition` + `u3_robot_fixture` loopback emulator)
- **Test Frameworks**: `pytest` (ROS/application Python), Python `unittest` (root release/runner tests), `CTest` (host firmware C++17 tests).
- **Coverage Config**: Present at `ros2_ws/.coveragerc` (`branch = True`, `source = src/amr_bringup/amr_bringup, src/amr_bringup/launch`, `fail_under = 90`).

### Code Quality Indicators
- **Linting**:
  - Python: `ruff.toml` (`line-length = 120`, `target-version = "py312"`, rules `E4, E7, E9, F, B`, `E501` ignored), checked across `scripts`, `tests`, and `ros2_ws/src/amr_bringup` in CI.
  - C++: `.clang-format` (root: LLVM 4-space, `ColumnLimit: 100`) and `ros2_ws/src/amr_simulation/.clang-format` (Google-derived 2-space, `ColumnLimit: 100`), enforced with `clang-format --dry-run --Werror` in CI.
  - Shell: `shellcheck scripts/*.sh` plus custom Python LF-line-ending and `#!` shebang check in `.github/workflows/amr-release.yml` and `.gitattributes` (`*.sh text eol=lf`).
- **CI/CD**: `.github/workflows/amr-release.yml` running on `ubuntu-26.04` (`lint` and `quick` on `push`/`pull_request`; `authorize`, `c4`, self-hosted `c5`/`c6` on `amr-qualification`, and `package` on `workflow_dispatch`).
- **Documentation**: Comprehensive operational and protocol documentation across `README.md`, `ros2_ws/VALIDATION.md`, `docs/physical-robot-hardware.md`, `docs/release-packaging.md`, `firmware/esp32_robot_controller/C3-WIRE.md`, and `COMMISSIONING.md`, with clear separation between software simulation evidence and supervised hardware checks.

### Technical Debt Signals
- **Physical manual-mode exclusion (`F-I01`)**: `PhysicalMotionGate` (`ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py:416–471`) hardcodes `self.mode = 'autonomous'`, `request_mode(mode)` returns `mode == 'autonomous'` (rejecting `'manual'`), and `admit()` requires `_authorized_drive()` before forwarding `observations.drive()`, which itself requires an active C3 `DRIVE_PERMISSION` window (`self._window != ZERO_ID`). Moreover, `physical_mapping_node.py` does not expose `operator.sock`.
- **Fragmented simulation entry points**: Three overlapping simulation launch paths coexist (`mapping.launch.py` with legacy `CommandGate` + `teleop_twist_keyboard`; `simulation_profiles.launch.py` with `SimulationProfile` + `operator.sock`; and `laptop_mapping.launch.py with_sim:=true with_slam:=true` wrapping `simulation_profiles.launch.py` + `LaptopMappingService`). Both `README.md` and `.agents/skills/run-amr-project/scripts/run.sh` still launch `mapping.launch.py` + `teleop_twist_keyboard`.
- **Dual-socket split between driving/mode and map/status in simulation**: In `laptop_mapping.launch.py with_sim:=true`, manual driving and `manual`/`autonomous` mode switching live on `SimulationProfile`'s `operator.sock` (`simulation_profile_node.py`), whereas session status and `visualization_snapshot()` (`inspect-map`) live on `LaptopMappingService`'s `laptop_operator.sock` / `laptop_status.sock` (`laptop_mapping_node.py`), and `LaptopMappingService.status_snapshot()` does not currently expose the active `SimulationModeGate` mode (`manual` vs. `autonomous`) or manual control lock state.
- **Release archive strict filename allowlist**: `scripts/release_archive.py:16–78` enforces a strict regex/set allowlist (`ROS_COMMANDS`, `_allowed()`) that currently rejects `.html`, `.js`, `.css`, `.svg`, `.json`, or new asset subdirectories under `ros/share/` as well as any un-registered console script names under `ros/lib/amr_bringup/`.
- **Stale release documentation note**: `docs/release-packaging.md:64–66` states that `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py` is "currently absent", whereas that file is now implemented and tracked in the repository (688 lines).
- **Physical vs. simulation kinematic parameter divergence**: `config/hardware.yaml` models `wheel_separation: 0.220` m and `encoder_counts_per_revolution: 1440` for simulation, while the assembled ESP32-S3 bench robot (`docs/physical-robot-hardware.md`, `sdkconfig.physical-bench`) measures a `160 mm` (`0.160 m`) wheel track and `~4532` quadrature counts/rev (`OdometryPoseTracker` in `laptop_mapping_node.py` defaults to `0.220 m` unless parameterized).
- **Upstream ROS/Gazebo shutdown quirk**: `ros2_ws/VALIDATION.md:33–35,86–91` documents `ros_gz_bridge` SIGINT crash (signal 11) and occasional Gazebo SIGTERM escalation during launch teardown.

## Handoff Summary
- **Intent-relevant finding**:
  1. **Physical manual-mode & C3 permission gap (`ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py:345–471`, `physical_mapping_node.py:216–329`)**: `PhysicalMotionGate` currently hardcodes `mode = 'autonomous'` and rejects `request_mode('manual')` (`line 424`), while `PhysicalRobotAdapter.drive()` (`lines 385–397`) and ESP32 `RobotController::drive()` (`firmware/esp32_robot_controller/core/controller.hpp:79–95`) require an active controller-acknowledged C3 `DRIVE_PERMISSION` window (`2000 ms` lease renewed `500 ms` early via `maintain_authority()`) bound to `(epoch, session_id, authorization_id)` before any C3 `DRIVE` packet is accepted by the ESP32-S3 firmware. Enabling web-based `manual` driving and stationary `manual <-> autonomous` switching on the physical robot without modifying C3 wire safety requires `PhysicalMotionGate` to support `manual`/`autonomous` stationary transitions and acquire/renew a supervised manual-mode C3 `DRIVE_PERMISSION` authority on the laptop side (revoking it immediately on `STOP`, tab lock loss/expiry, fault, or mode transition) while keeping `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
  2. **Map visualization & IPC integration surface (`ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py:397–477`, `simulation_profile_node.py:249–327`)**: `LaptopMappingService` already computes a clean `visualization_snapshot()` (`inspect-map` on `laptop_status.sock`, lines `424–448`) containing `{mapId, frameId, width, height, resolution, occupancy, pose, poseValidity}` (note: `origin` `(x, y)` is present on `OccupancyGrid` in `laptop_mapping_models.py:55` / `live.occupancy.origin` and `saved.occupancySnapshot.origin`, though `visualization_snapshot()` currently omits `origin` from the returned dict — adding `origin` will let the web canvas align world-frame `pose.x, pose.y` accurately to grid cells!), while `SimulationProfile` owns `operator.sock` (`state`, `mode`, `drive`, `stop`) in simulation and `physical_mapping_node.py` owns `PhysicalMotionGate` in-process with `LaptopMappingService`.
- **Risks / follow-up**:
  - **Release bundler & CI gates (`scripts/release_archive.py`, `.github/workflows/amr-release.yml`, `ros2_ws/.coveragerc`)**: Any new Python modules/launch files in `ros2_ws/src/amr_bringup/` are automatically subject to Ruff (`ruff.toml`) and the `>=90%` branch-coverage gate in `scripts/amr_release_checks.sh quick`, AND any new executables or static web UI files installed into `ros/share/amr_bringup/` must be allowlisted in `scripts/release_archive.py` (`ROS_COMMANDS` and `_allowed()`).
  - **Primary simulation runner replacement (`.agents/skills/run-amr-project/scripts/run.sh`, `tests/test_run_skill.py`, `README.md`)**: Replacing legacy Stage 1 `mapping.launch.py` + `teleop_twist_keyboard` as the primary simulation workflow directly impacts `run.sh` and its unit test `tests/test_run_skill.py`.
