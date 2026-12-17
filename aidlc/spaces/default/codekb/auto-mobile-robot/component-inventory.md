# Component Inventory

This inventory catalogues all hand-authored components in `auto-mobile-robot`. Every `##` heading below is a canonical component name matched verbatim in `reverse-engineering-timestamp.md`. No graphical or web user interface exists in the codebase today (`User Interface: None`).

## Launch Composition

- **Source**: `ros2_ws/src/amr_bringup/launch/mapping.launch.py`, `simulation_profiles.launch.py`, `laptop_mapping.launch.py`, `physical_mapping.launch.py`, and `nav2_planner.launch.py`.
- **Responsibility**: Compose the five ROS 2 operational topologies — legacy Stage 1 standalone simulation (`mapping.launch.py`), switchable lease-enforced simulation (`simulation_profiles.launch.py`), multi-session laptop mapping with optional Gazebo/SLAM/Nav2/RViz (`laptop_mapping.launch.py`), localhost-isolated physical robot mapping (`physical_mapping.launch.py`), and Nav2 `NavfnPlanner` global path planning (`nav2_planner.launch.py`). Enforces private `0700` `runtime_dir` validation prior to node spawn.
- **Dependencies**: `amr_description`, `amr_simulation`, `ament_index_python`, `launch`, `launch_ros`, `xacro`, `PyYAML`, `ros_gz_sim`, `ros_gz_bridge`, `robot_state_publisher`, `slam_toolbox`, `nav2_planner`, `nav2_lifecycle_manager`, `rviz2`.
- **Consumers**: Operators via `ros2 launch`, `.agents/skills/run-amr-project/scripts/run.sh`, and automated live integration tests (`test_mapping_launch.py`, `test_simulation_profile.py`, `test_u2_laptop_mapping_profile.py`, `test_u3_physical_profile.py`).

## Command Gate

- **Source**: `ros2_ws/src/amr_bringup/amr_bringup/command_gate.py` and `command_gate_node.py`.
- **Responsibility**: ROS-independent velocity validation, body linear/angular clamping (`0.15 m/s`, `0.6 rad/s`), differential-drive 60 RPM wheel speed scaling, `0.5 s` receipt-time watchdog, and 3-zone bumper freshness/clear interlock (`require_bumpers`, `0.5 s` timeout), wrapped in `CommandGateNode` (`/cmd_vel` -> `/cmd_vel_safe` on a 20 ms `STEADY_TIME` timer) and reused inside `SimulationProfile` as its output limiter.
- **Dependencies**: Python `math`/`time`, `rclpy`, `geometry_msgs`, `std_msgs`, `config/hardware.yaml`.
- **Consumers**: `mapping.launch.py` (`ros_gz_bridge` -> Gazebo `DiffDrive`) and `SimulationProfile` (`simulation_profile_node.py`). Physical robot builds currently have no physical bumper switches installed (`README.md`, `docs/physical-robot-hardware.md`).

## Hardware Feedback

- **Source**: `ros2_ws/src/amr_bringup/amr_bringup/hardware_feedback.py` and `hardware_feedback_node.py`.
- **Responsibility**: Convert simulated continuous wheel joint positions into integer quadrature encoder counts (`EncoderTicks`, `1440` CPR default), strip unavailable orientation from simulated MPU-6050 IMU messages (`orientation_covariance[0] = -1.0`), reduce 9-ray ToF LaserScan fans to `sensor_msgs/Range` (`nearest_range`), and convert Gazebo contact messages to `/bumper/{left,center,right}` `Bool` topics.
- **Dependencies**: `rclpy`, `sensor_msgs`, `std_msgs`, `ros_gz_interfaces`.
- **Consumers**: `CommandGateNode`, `SimulationProfile` bumper subscriptions, and ROS diagnostic tools.

## Robot Description

- **Source**: `ros2_ws/src/amr_description/urdf/amr.urdf.xacro`, `package.xml`, `CMakeLists.txt`.
- **Responsibility**: Define parameterized differential-drive robot geometry, rearward-stabilized center of mass (`chassis_com_x=-0.040`), wheel/caster inertias, LDROBOT LD14 383-ray 6 Hz LiDAR, noisy MPU-6050 IMU, dual angled VL53L0X ToF sensors, 3 contact bumper links, `amr_simulation::BumperState`, and conditional actuation (`gz::sim::systems::DiffDrive` when `mode_profile:=false` vs. `amr_simulation::ModeProfile` when `mode_profile:=true`).
- **Dependencies**: `ament_cmake`, `xacro`, Gazebo Sim system plugins, `amr_simulation` shared libraries.
- **Consumers**: `mapping.launch.py`, `simulation_profiles.launch.py`, `robot_state_publisher`, Gazebo Sim, and `test_hardware_model.py` / `test_robot_stability.py`.

## Bumper State Plugin

- **Source**: `ros2_ws/src/amr_simulation/src/bumper_state.cpp` (`libamr_bumper_state.so`).
- **Responsibility**: Publish 50 Hz three-zone Gazebo `Contacts` snapshots (`/sim/bumper/{left,center,right}`), including explicit clear snapshots that native Gazebo `Contact` sensors omit, while latching brief impacts between snapshot intervals and resetting cleanly on simulation-time reversal.
- **Dependencies**: C++17, `gz-sim`, `gz-transport`, `gz-msgs`, `gz-plugin`.
- **Consumers**: `ros_gz_bridge` -> `HardwareFeedbackNode`.

## Mode Profile Plugin

- **Source**: `ros2_ws/src/amr_simulation/src/mode_profile_system.cpp` (`libamr_mode_profile.so`).
- **Responsibility**: Bind an owner-only (`0700` parent, `SO_PEERCRED` UID check) `AF_UNIX` `SOCK_SEQPACKET` server at `actuator.sock` once simulated LiDAR, IMU, and wheel streams start; enforce one-time epoch binding (up to 256 retired epochs) and `<= 60 ms` expiring wheel-velocity leases (`200 ms` connection timeout); stream monotonic-stamped `wheel_feedback`, `lidar`, and `imu` samples; and publish `/model/amr/odometry` and `/model/amr/tf`.
- **Dependencies**: C++17, POSIX Unix sockets, `gz-sim`, `gz-math` (`DiffDriveOdometry`), `gz-transport`, `gz-msgs`.
- **Consumers**: `SimulationProfile` (`simulation_profile_node.py`).

## Simulation World and Bridges

- **Source**: `ros2_ws/src/amr_simulation/worlds/indoor.sdf`, `config/bridge.yaml`, `package.xml`, `CMakeLists.txt`.
- **Responsibility**: Provide the self-contained 6 m × 6 m enclosed indoor Gazebo world (`floor`, `north`/`south`/`east`/`west` walls, `block_a`, `block_b`, `partition`) with 1 ms physics steps and `ogre2` sensor rendering, plus the 12-entry `ros_gz_bridge` topic configuration.
- **Dependencies**: `ament_cmake`, `gz_sim_vendor`, `ros_gz_sim`, `ros_gz_bridge`, `ros_gz_interfaces`.
- **Consumers**: `mapping.launch.py`, `simulation_profiles.launch.py`, `laptop_mapping.launch.py`.

## Simulation Mode Gate and Profile Service

- **Source**: `ros2_ws/src/amr_bringup/amr_bringup/simulation_adapter.py`, `simulation_fixture.py`, `simulation_mode_gate.py`, `simulation_profile_node.py`, `simulation_operator.py`.
- **Responsibility**: Implement `C1` `RobotObservations` stream health tracking (`500 ms` LiDAR, `200 ms` wheels/IMU), `C2` `SimulationModeGate` (`manual`/`autonomous` stationary mode switching within `2.0 s` at `<= 0.01 rad/s`, fault latching/acknowledgement, explicit `ResumeRequest`, `MotionAuthorization`, and `ModeDriveAdmission`), the `SimulationProfile` node bridging `actuator.sock` to UID-checked `operator.sock` and `coordinator.sock` (renewing `50 ms` leases at 100 Hz), and the `simulation_operator` CLI.
- **Dependencies**: Python stdlib (`socket`, `struct`, `json`, `dataclasses`), `rclpy`, `std_msgs`, `CommandGate`.
- **Consumers**: Operators (`simulation_operator`), `LaptopMappingService` (`RemoteSimulationGate`), and `PhysicalMotionGate` (subclasses `SimulationModeGate`).

## Laptop Mapping Runtime and Session Store

- **Source**: `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_models.py`, `laptop_mapping_store.py`, `laptop_mapping_backend.py`, `laptop_mapping_planner.py`, `nav2_planner_client.py`, `laptop_mapping_recovery.py`, `laptop_mapping_session.py`, `laptop_mapping_node.py`, `laptop_mapping_operator.py`.
- **Responsibility**: Provide crash-consistent versioned map storage (`MapStore`), `SessionCoordinator` lifecycle and 20 s/45 s/60 s `CheckpointBudgetTracker`, `OdometryPoseTracker` and `SlamToolboxBackendAdapter` (separating persistent occupancy from `extract_live_obstacles`), frontier-clustering `ExplorationPlanner` with `Nav2PlannerClient` (`/compute_path_to_pose`) and BFS/escape fallbacks, coarse-to-fine stationary scan-to-map `RecoveryController`, `RosSlamBridge` (`slam_toolbox` integration), UID-checked `C7 v1.1.0` `laptop_operator.sock` and read-only `laptop_status.sock` (`status_snapshot()`, `visualization_snapshot()`), and `laptop_mapping_operator` CLI.
- **Dependencies**: Python stdlib, `PyYAML`, optional `rclpy`, `nav_msgs`, `nav2_msgs`, `sensor_msgs`, `geometry_msgs`, `tf2_msgs`, `std_msgs`, `SimulationModeGate`, `RobotObservations`.
- **Consumers**: `laptop_mapping.launch.py`, `physical_mapping_node.py`, `laptop_mapping_operator`.

## Physical Robot Link and Adapter

- **Source**: `ros2_ws/src/amr_bringup/amr_bringup/physical_link.py`, `physical_robot_adapter.py`, `physical_mapping_node.py`, `commissioning_evidence.py`.
- **Responsibility**: Encode/decode HMAC-SHA256 authenticated C3 v1 UDP frames (`physical_link.py`); run the laptop-side 3-way handshake, controller clock offset tracking, 2-sector LiDAR reassembly, `DRIVE_PERMISSION` window acquisition/renewal, `STOP` retry loop, and rate-limited JSON diagnostic log (`PhysicalRobotAdapter`); enforce physical motion admission (`PhysicalMotionGate`, currently hardcoded to `autonomous`-only); validate `0600` `robot.psk`, wireless sysfs/ioctl private IPv4 subnet binding (`ConnectedUdp` with `SO_BINDTODEVICE`), and `LOCALHOST` ROS DDS isolation (`physical_mapping_node.py`); and generate `C6` `CommissioningRecord` software/hardware evidence (`commissioning_evidence.py`).
- **Dependencies**: Python `hmac`, `hashlib`, `socket`, `fcntl`, `ipaddress`, `rclpy`, `PyYAML`, `LaptopMappingService`, `SimulationModeGate`, `RobotObservations`.
- **Consumers**: `physical_mapping.launch.py` and `C6` release qualification checks.

## ESP32-S3 Robot Controller Firmware

- **Source**: `firmware/esp32_robot_controller/core/*.hpp`, `main/*`, `host/*`, `bench_diag/bench_diag.ino`, `CMakeLists.txt`, `sdkconfig.defaults`, `sdkconfig.physical-bench`, `C3-WIRE.md`, `COMMISSIONING.md`.
- **Responsibility**: Run on the physical robot's ESP32-S3 MCU under ESP-IDF v6.1.1: load WPA2 and 32-byte PSK credentials plus monotonic `boot_count` from NVS (`amr_robot`), authenticate the laptop peer over C3 UDP (`ServerHandshake` + hardware SHA-256 HMAC), stream LD14 UART LiDAR (~6 Hz) and 50 Hz PCNT quadrature encoder + I²C MPU-6050 IMU observations, enforce `MotorHealth` freshness, 2000 ms drive windows, and 250 ms command watchdogs (`RobotController`), and drive the MakerEdu MKE-M18 I²C motor controller with 100 ms hardware-expiring packets (`Peripherals`). Also includes host CTest executables (`host/`) and the Arduino USB serial bench diagnostic sketch (`bench_diag.ino`).
- **Dependencies**: ESP-IDF `v6.1.1` (target) or `OpenSSL::Crypto` (host CTest), Arduino ESP32 core (`bench_diag.ino` only).
- **Consumers**: `PhysicalRobotAdapter` over dedicated Wi-Fi C3 UDP; `scripts/hw_verify.py` over USB serial (`bench_diag.ino`).

## Mapping and Visualization Configuration

- **Source**: `ros2_ws/src/amr_bringup/config/hardware.yaml`, `slam.yaml`, `laptop_mapping.yaml`, `laptop_mapping_fixtures.yaml`, `nav2_planner.yaml`, `physical_mapping.template.yaml`, `mapping.rviz`.
- **Responsibility**: Centralize robot geometry/noise defaults (`hardware.yaml`), `slam_toolbox` Ceres async mapping parameters (`slam.yaml`), checkpoint/recovery/planner parameters (`laptop_mapping.yaml`), frozen acceptance tolerances (`laptop_mapping_fixtures.yaml`), Nav2 `NavfnPlanner` + `global_costmap` layers (`nav2_planner.yaml`), physical Wi-Fi template (`physical_mapping.template.yaml`), and top-down `map`-frame RViz displays (`mapping.rviz`).
- **Dependencies**: Consumed by `PyYAML`, `slam_toolbox`, `nav2_planner`, and `rviz2`.
- **Consumers**: Launch files, `LaptopMappingService`, `PhysicalSettings`, `rviz2`, and acceptance tests.

## Hardware Verification and Release Packaging

- **Source**: `scripts/hw_verify.py`, `scripts/amr_release_checks.sh`, `scripts/release_evidence.py`, `scripts/release_archive.py`, `scripts/amr_release.py`, `.github/workflows/amr-release.yml`, `docs/physical-robot-hardware.md`, `docs/release-packaging.md`.
- **Responsibility**: Automate USB serial physical wiring/peripheral/motor/encoder diagnostics (`hw_verify.py`), run CI lint/quick/C4/C5/C6 checks (`amr_release_checks.sh` and `amr-release.yml`), validate GitHub Actions C4–C6 qualification artifacts and firmware SHA-256 digests (`release_evidence.py`), and assemble/verify allowlisted relocatable release tarballs (`release_archive.py`, `amr_release.py`).
- **Dependencies**: Python 3 stdlib (`termios`, `tarfile`, `hashlib`, `urllib`, `json`), Bash, `colcon`, `pytest`, `coverage`, `cmake`/`ctest`, `idf.py`, optional `arduino-cli`.
- **Consumers**: Developers, operators commissioning the 2WD robot, and GitHub Actions release pipeline.

## Repository Runner

- **Source**: `.agents/skills/run-amr-project/scripts/run.sh`, `SKILL.md`, `agents/openai.yaml`.
- **Responsibility**: Resolve `ros2_ws` relative to the checkout, source `/opt/ros/lyrical/setup.bash`, run `colcon build --symlink-install`, set `QT_QPA_PLATFORM=xcb`, and execute legacy `mapping.launch.py` (`launch` mode) or `teleop_twist_keyboard` (`keyboard` mode) on Ubuntu or Windows WSL.
- **Dependencies**: Bash, ROS 2 Lyrical, `colcon`, `teleop_twist_keyboard`.
- **Consumers**: Developers and AI coding agents operating the legacy Stage 1 simulation.

## Verification Suite

- **Source**: 24 pytest modules in `ros2_ws/src/amr_bringup/test/`, 5 test modules in `tests/`, 3 C++17 CTest executables + `robot_fixture.cpp` in `firmware/esp32_robot_controller/host/`, `ros2_ws/.coveragerc`, and `ros2_ws/VALIDATION.md`.
- **Responsibility**: Enforce `>= 90%` Python statement+branch coverage (`ros2_ws/.coveragerc`), pure unit and real ROS/Gazebo regression checks, Nav2 and frontier exploration tests, 3-cycle persistence and relocalization acceptance, 2-hour 100 m² offline C5 endurance, C3 wire-vector and 2-hour UDP transport endurance, hardware diagnostic fault-hint unit tests, relocated `run.sh` tests, and tamper-resistant release archive/evidence verification.
- **Dependencies**: `pytest`, `unittest`, `coverage.py`, `CTest`, `OpenSSL::Crypto`, ROS 2 Lyrical, Gazebo Sim 10, `xacro`.
- **Consumers**: Local developer runs and `.github/workflows/amr-release.yml`.
