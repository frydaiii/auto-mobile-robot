# Code Structure

## Repository Layout

The workspace is a single Git repository (`auto-mobile-robot`) containing a ROS 2 colcon workspace (`ros2_ws/`), an ESP-IDF v6.1.1 firmware project (`firmware/esp32_robot_controller/`), operational and release verification tooling (`scripts/`, `.github/workflows/`), project documentation (`docs/`, `README.md`), a simulation helper skill (`.agents/skills/run-amr-project/`), and root-level unit tests (`tests/`).

```text
auto-mobile-robot/
├── .agents/skills/run-amr-project/     # Simulation launch/teleop helper skill & run.sh
├── .clang-format                       # Root C++17 formatting rules (4-space, 100-col)
├── .gitattributes                      # Enforces LF endings on *.sh
├── .github/workflows/amr-release.yml   # Lint, quick, C4/C5/C6 qualification & packaging CI
├── .gitignore                          # Build/install/log, NVS/PSK secrets, runtime excludes
├── README.md                           # Prerequisites, build/run/test & hardware notes
├── ruff.toml                           # Ruff lint & formatting config (py312+, 120-col)
├── docs/
│   ├── physical-robot-hardware.md      # Assembled 2WD ESP32-S3 wiring, power & calibration
│   ├── release-packaging.md            # Qualification, verification & installation guide
│   └── superpowers/                    # Historical Stage 1 simulation hardware spec & plan
├── firmware/esp32_robot_controller/
│   ├── CMakeLists.txt                  # ESP-IDF v6.1.1 esp32s3 project definition
│   ├── C3-WIRE.md                      # C3 v1 binary UDP protocol specification
│   ├── COMMISSIONING.md                # Supervised physical robot commissioning guide
│   ├── sdkconfig.defaults              # Safe disabled-motion default firmware settings
│   ├── sdkconfig.physical-bench        # Calibrated pinout & duty overlay for physical unit
│   ├── core/                           # Portable zero-heap C++17 protocol & controller headers
│   ├── main/                           # ESP32-S3 FreeRTOS app, Wi-Fi/NVS link & drivers
│   ├── host/                           # Linux CMake/CTest unit tests & loopback UDP fixture
│   └── bench_diag/bench_diag.ino       # Arduino USB serial hardware diagnostic sketch
├── ros2_ws/
│   ├── .coveragerc                     # Branch-enabled >=90% Python coverage policy
│   ├── VALIDATION.md                   # Historical Stage 1 simulation validation record
│   └── src/
│       ├── amr_bringup/                # Python ROS 2 runtime, mapping, gates, IPC & tests
│       ├── amr_description/            # Parameterized robot URDF/Xacro package
│       └── amr_simulation/             # Gazebo indoor world, bridge config & C++17 plugins
├── scripts/                            # Hardware verifier & C4-C6 release packaging CLI
└── tests/                              # Root unittest/pytest suites for scripts & runner
```

## File Classification by Subsystem

### 1. `ros2_ws/src/amr_bringup/` (`ament_python`)

| File | Classification | Role |
| --- | --- | --- |
| `launch/mapping.launch.py` | Launch entry | Legacy Stage 1 standalone simulation (`DiffDrive` + `CommandGate` + `slam_toolbox` + `rviz2`) |
| `launch/simulation_profiles.launch.py` | Launch entry | Switchable simulation profile (`libamr_mode_profile.so` + `SimulationProfile` + `actuator.sock`/`operator.sock`/`coordinator.sock`) |
| `launch/laptop_mapping.launch.py` | Launch entry | `LaptopMappingService` launcher with optional `with_sim`, `with_slam`, `with_nav2_planner`, `rviz`, `gui` composition |
| `launch/physical_mapping.launch.py` | Launch entry | Localhost-isolated physical mapping launcher (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) |
| `launch/nav2_planner.launch.py` | Launch entry | Standalone Nav2 `planner_server` (`NavfnPlanner`) + `lifecycle_manager_planner` launcher |
| `amr_bringup/command_gate.py` | Pure domain | Velocity clamping, 60 RPM wheel scaling, 0.5 s command watchdog, 3-zone bumper freshness interlock |
| `amr_bringup/command_gate_node.py` | ROS 2 node | Wraps `CommandGate` on `/cmd_vel` -> `/cmd_vel_safe` with 20 ms `STEADY_TIME` timer |
| `amr_bringup/hardware_feedback.py` | Pure domain | Continuous wheel angle -> quadrature tick conversion (`EncoderTicks`) and ToF nearest-range helper |
| `amr_bringup/hardware_feedback_node.py` | ROS 2 node | Adapts Gazebo raw topics (`/sim/imu`, `/joint_states`, `/sim/tof/*`, `/sim/bumper/*`) to hardware-style ROS topics |
| `amr_bringup/simulation_adapter.py` | Pure domain (`C1`) | Immutable `Lidar`, `WheelFeedback`, `Imu`, `Observation`, `StreamHealth`, and epoch-checked `RobotObservations` |
| `amr_bringup/simulation_fixture.py` | Test/fixture helper | Deterministic nanosecond clock + synthetic `C1` observation generator |
| `amr_bringup/simulation_mode_gate.py` | Pure domain (`C2`) | `SimulationModeGate` (`manual`/`autonomous` stationary switching, fault latching, `ResumeRequest`, `MotionAuthorization`, `ModeDriveAdmission`) |
| `amr_bringup/simulation_profile_node.py` | ROS 2 node & IPC | Connects to Gazebo `actuator.sock`, runs `SimulationModeGate`, serves UID-checked `operator.sock` & `coordinator.sock`, publishes `/simulation_profile/*` |
| `amr_bringup/simulation_operator.py` | CLI tool | Local SEQPACKET client for `operator.sock` (`state`, `mode`, `drive`, `stop`) |
| `amr_bringup/laptop_mapping_models.py` | Pure domain (`U2`) | Typed dataclasses & validators for `OccupancyGrid`, `PoseEstimate`, `ResumeState`, `SavedMapVersion`, `SavedMapMetadata`, `RecoveryAttempt`, `OperatorCommand`, `OperatorCommandAck` |
| `amr_bringup/laptop_mapping_store.py` | Persistence (`U2`) | Crash-consistent `MapStore` (versioned directories, staging cleanup, `fsync` + atomic replace, `catalogue.json`) |
| `amr_bringup/laptop_mapping_backend.py` | Pure domain (`U2`) | `OdometryPoseTracker`, Bresenham LiDAR occupancy integrator `SlamToolboxBackendAdapter`, `extract_live_obstacles`, Hausdorff wall-deviation check |
| `amr_bringup/laptop_mapping_planner.py` | Pure domain (`U2`) | `ExplorationPlanner` (frontier clustering, log-gain/distance/heading/commitment utility, progress watchdog & blacklist, Nav2 + BFS + escape paths) |
| `amr_bringup/nav2_planner_client.py` | ROS 2 action client | Blocking and non-blocking `/compute_path_to_pose` client for `nav2_navfn_planner::NavfnPlanner` |
| `amr_bringup/laptop_mapping_recovery.py` | Pure domain (`U2`) | Coarse-to-fine stationary LiDAR scan-to-map matcher (`match_scan_to_map`) and 60 s `RecoveryController` |
| `amr_bringup/laptop_mapping_session.py` | Pure domain (`U2`) | `CheckpointBudgetTracker` (20 s/45 s/60 s) and `SessionCoordinator` lifecycle (`stopped`, `running`, `paused`, `recovering`, `faulted`) |
| `amr_bringup/laptop_mapping_node.py` | Service & ROS bridge | `LaptopMappingService`, `RemoteSimulationGate`, `RosSlamBridge`, UID-checked `laptop_operator.sock` & `laptop_status.sock`, CLI `main()` |
| `amr_bringup/laptop_mapping_operator.py` | CLI tool (`C7`) | Local SEQPACKET client for `laptop_operator.sock` / `laptop_status.sock` |
| `amr_bringup/physical_link.py` | Pure domain (`C3`) | Big-endian binary C3 v1 datagram encoder/decoder and HMAC-SHA256 authenticator |
| `amr_bringup/physical_robot_adapter.py` | Adapter & gate (`U3`) | `PhysicalRobotAdapter` (3-way C3 handshake, telemetry reassembly, `DRIVE_PERMISSION` renewal, rate-limited audit log) and `PhysicalMotionGate` |
| `amr_bringup/physical_mapping_node.py` | ROS 2 node (`U3`) | `PhysicalSettings`, `read_key` (`0600` `robot.psk`), Wi-Fi sysfs/ioctl `ConnectedUdp` (`SO_BINDTODEVICE`), localhost DDS isolation, 2 ms poll loop |
| `amr_bringup/commissioning_evidence.py` | Pure domain (`C6`) | `CommissioningRecord` and `software_evidence()` separating software fixture checks from `pending-physical-check` outcomes |
| `config/*.yaml`, `config/mapping.rviz` | Configuration | Hardware geometry, `laptop_mapping.yaml`, acceptance fixtures, Nav2 costmap/planner, `physical_mapping.template.yaml`, `slam.yaml`, RViz layout |
| `test/test_*.py` (24 files) | Verification | Unit, ROS node, launch, Nav2, SLAM, 2-hour endurance, and physical C3 adapter/profile pytest suites |

### 2. `ros2_ws/src/amr_description/` & `ros2_ws/src/amr_simulation/` (`ament_cmake`)

| File | Classification | Role |
| --- | --- | --- |
| `amr_description/urdf/amr.urdf.xacro` | Robot model | Parameterized URDF/Xacro for chassis, wheels, caster, LD14, MPU-6050, dual ToF, 3 bumpers, and mode-conditional Gazebo plugins |
| `amr_simulation/worlds/indoor.sdf` | Simulation world | 6 m × 6 m enclosed room with `block_a`, `block_b`, and `partition` static obstacles |
| `amr_simulation/config/bridge.yaml` | Bridge config | 12 one-way `ros_gz_bridge` topic mappings between Gazebo Jetty and ROS 2 |
| `amr_simulation/src/bumper_state.cpp` | Gazebo C++17 plugin | `libamr_bumper_state.so` — 50 Hz 3-zone contact/clear snapshot publisher latching brief impacts |
| `amr_simulation/src/mode_profile_system.cpp` | Gazebo C++17 plugin | `libamr_mode_profile.so` — Owner-only `actuator.sock` server enforcing 60 ms max velocity leases and streaming sensor captures |

### 3. `firmware/esp32_robot_controller/` (ESP-IDF v6.1.1 & Host CMake)

| File | Classification | Role |
| --- | --- | --- |
| `core/codec.hpp` | Firmware/host header | C3 v1 packet framing, constant-time HMAC-SHA256 verification (ESP32-S3 hardware SHA block mode / OpenSSL), session key derivation |
| `core/handshake.hpp` | Firmware/host header | `ServerHandshake` 3-way challenge-response authenticator with 5 s challenge expiry |
| `core/controller.hpp` | Firmware/host header | `RobotController` enforcing 2000 ms drive windows, 500 ms renewal eligibility, sequence fences, and 250 ms drive watchdog |
| `core/acquisition.hpp` | Firmware/host header | `LidarReceiver` (LD14 CRC-8 + 360-bin revolution assembler), `Encoder`, `decode_imu`, `MotorHealth`, bounded `SendQueues` |
| `core/endpoint.hpp` | Firmware/host header | `RobotEndpoint` integrating handshake, controller, health, telemetry framing, and `static_assert` `<= 64 KiB` RAM budget |
| `core/motor_protocol.hpp` | Firmware/host header | MakerEdu MKE-M18 6-byte I²C motor command builder with embedded 100 ms driver timeout |
| `main/local_link.{hpp,cpp}` | ESP-IDF runtime | NVS `amr_robot` credential/boot-counter loader, WPA2-PSK Wi-Fi station manager, peer-filtered non-blocking UDP socket |
| `main/peripherals.{hpp,cpp}` | ESP-IDF drivers | Shared I²C master (`0x40` MKE-M18, `0x68` MPU-6050), UART1 LD14 receiver, 4× PCNT quadrature counters, duty scaler |
| `main/main.cpp` | ESP-IDF entry | `app_main()` deterministic FreeRTOS control loop (`vTaskDelay(1)`) |
| `host/*.cpp`, `wire_vector.txt` | Host C++17 tests | `u3_codec`, `u3_controller`, `u3_acquisition` CTest suite + `u3_robot_fixture` UDP loopback emulator |
| `bench_diag/bench_diag.ino` | Arduino sketch | USB serial 115200-baud JSON hardware diagnostic firmware for `scripts/hw_verify.py` |

### 4. `scripts/`, `.agents/skills/run-amr-project/`, and `tests/`

| File | Classification | Role |
| --- | --- | --- |
| `scripts/hw_verify.py` | Hardware CLI | Zero-dependency POSIX `termios` serial diagnostic runner for ESP32-S3 ping, I²C, MPU-6050, LD14, and motor/encoder checks |
| `scripts/amr_release_checks.sh` | CI/qualification script | Runs `install-ros`, `quick`, `c4`, `c5` (offline `unshare --net`), `c6` (ESP-IDF + 2h C3 endurance), and `stage` |
| `scripts/release_evidence.py` | Release library | Validates C4–C6 provider records and fetches authenticated artifacts from GitHub Actions API |
| `scripts/release_archive.py` | Release library | Builds and verifies allowlisted relocatable `amr-<version>.tar.gz` archives and `release-manifest.json` digests |
| `scripts/amr_release.py` | Release CLI | `python3 -m scripts.amr_release {build|verify}` entry point with isolated ROS smoke testing |
| `.agents/skills/run-amr-project/scripts/run.sh` | Developer runner | Builds `ros2_ws` with `colcon build --symlink-install` and runs `mapping.launch.py` or `teleop_twist_keyboard` |
| `tests/test_*.py` (5 files) | Root verification | Unit tests for `hw_verify.py`, `release_evidence.py`, `release_archive.py`, `amr_release.py`, and `run.sh` |

## Recurring Code Patterns

- **ROS-Independent Core + Thin ROS Wrapper**: Every ROS node (`command_gate_node.py`, `hardware_feedback_node.py`, `simulation_profile_node.py`, `laptop_mapping_node.py`, `physical_mapping_node.py`) delegates business rules to pure classes testable in milliseconds without launching ROS or Gazebo.
- **Frozen Dataclasses with `__post_init__` Invariants**: Domain records (`Observation`, `ModeDriveAdmission`, `MotionAuthorization`, `ResumeRequest`, `OccupancyGrid`, `PoseEstimate`, `SavedMapVersion`, `CommissioningRecord`) use `@dataclass(frozen=True)` and fail closed with `ValueError` on non-finite numbers, invalid versions, or bad identifiers.
- **Injected Monotonic Clocks**: Classes accept `clock=monotonic_ns` (or `monotonic`), allowing deterministic nanosecond edge-boundary tests without `sleep()`.
- **Fail-Closed File & Socket Hygiene**: Private directories (`0700`), private keys (`0600`, `O_NOFOLLOW`), peer UID checks (`SO_PEERCRED`), and atomic temp-file + `fsync` + `os.replace` writes are used consistently across persistence, IPC, and release packaging.
