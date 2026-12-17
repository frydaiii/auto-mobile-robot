# Architecture Analysis

## Architecture Analysis

### System Overview

`auto-mobile-robot` is organized around a profile-decoupled robotics control and mapping architecture running on an Ubuntu 26.04 LTS host laptop (`ROS 2 Lyrical`) with two interchangeable robot execution backends behind shared observation (`C1`) and motion-gate (`C2`) contracts:

1. **Simulation Backend (`Gazebo Sim 10` + `amr_simulation` + `SimulationProfile`)**: Runs locally on the laptop. A native C++17 Gazebo system plugin (`libamr_mode_profile.so`) captures simulated LiDAR, wheel feedback, and IMU samples and enforces 50 ms actuator leases over a local owner-only `AF_UNIX` `SOCK_SEQPACKET` socket (`actuator.sock`). `SimulationProfile` (`simulation_profile_node.py`) hosts `SimulationModeGate`, bridges sensor streams to ROS 2, and exposes separate UID-authenticated (`SO_PEERCRED`) Unix sockets for manual operator control (`operator.sock`) and autonomous session coordination (`coordinator.sock`). (A legacy Stage 1 standalone launch `mapping.launch.py` also exists, wiring `teleop_twist_keyboard -> CommandGateNode -> ros_gz_bridge -> gz::sim::systems::DiffDrive` without mode switching or session persistence.)
2. **Physical Robot Backend (`PhysicalMappingNode` + C3 UDP + `ESP32-S3 Firmware`)**: Runs `LaptopMappingService` and `PhysicalMotionGate` in-process on the laptop with ROS DDS isolated to `LOCALHOST`. All robot traffic traverses a dedicated private Wi-Fi subnet over a connected UDP socket (`SO_BINDTODEVICE`) using the custom C3 v1 HMAC-SHA256 authenticated binary protocol (`physical_link.py` <-> `firmware/esp32_robot_controller/core/`). The ESP32-S3 firmware samples the LD14 UART LiDAR, PCNT wheel encoders, and I²C MPU-6050 IMU, and drives the MakerEdu MKE-M18 I²C motor driver under independent controller and motor-driver watchdogs.

Above both backends, **`LaptopMappingService`** (`laptop_mapping_node.py`) orchestrates persistent map storage (`MapStore`), session lifecycle and checkpoint budgets (`SessionCoordinator`), occupancy mapping (`SlamToolboxBackendAdapter` + `RosSlamBridge` to `slam_toolbox`), frontier exploration (`ExplorationPlanner` + optional `Nav2PlannerClient` `/compute_path_to_pose`), stationary relocalization (`RecoveryController`), and local UID-authenticated operator/read-only Unix `SOCK_SEQPACKET` endpoints (`laptop_operator.sock`, `laptop_status.sock`).

### Architectural Style

**Hybrid Layered & Hexagonal (Ports-and-Adapters) Robotics Architecture**, evidenced by:
- **Pure-Python Domain Core Isolated from ROS/Transport**: Core safety gates (`CommandGate`, `SimulationModeGate`), sensor freshness state (`RobotObservations`), persistence (`MapStore`), session state machine (`SessionCoordinator`), SLAM backend adapter (`SlamToolboxBackendAdapter`), frontier planner (`ExplorationPlanner`), relocalizer (`RecoveryController`), and binary C3 wire codec (`physical_link.py`) are pure Python modules with injected monotonic clocks and zero mandatory `rclpy` runtime state.
- **Header-Only Firmware Core Shared with Host CTest**: `firmware/esp32_robot_controller/core/*.hpp` implements the C3 wire codec, challenge-response handshake, controller state machine, LD14/encoder/IMU decoders, and MKE-M18 packet builder with zero heap allocations (`static_assert <= 64 KiB`), compiled identically for ESP32-S3 hardware SHA-256 and Linux x86-64 OpenSSL host tests (`host/`).
- **Explicit Contract Boundaries (`C1`–`C7`)**:
  - `C1`: Monotonic-clocked `Observation` streams (`lidar`, `wheel_feedback`, `imu`) and `StreamHealth` (`RobotObservations`).
  - `C2`: `SimulationModeGate` / `RemoteSimulationGate` / `PhysicalMotionGate` admission, fault acknowledgement, explicit `ResumeRequest`, and `MotionAuthorization`.
  - `C3`: Authenticated UDP binary datagram link between laptop `PhysicalRobotAdapter` and ESP32-S3 `RobotEndpoint`.
  - `C4`–`C6`: Automated release qualification contracts and `CommissioningRecord` evidence separation (`software-fixture` vs. `physical-robot`).
  - `C7`: Local UID-checked operator IPC contract (`v1.1.0`) on `laptop_operator.sock` and `laptop_status.sock`.

### Component Relationships

```mermaid
flowchart TB
    subgraph Operator["Operator Clients (Local Host)"]
        SimCLI["simulation_operator CLI"]
        MapCLI["laptop_mapping_operator CLI"]
        Teleop["teleop_twist_keyboard (Stage 1)"]
        RViz["rviz2 (mapping.rviz)"]
    end

    subgraph LaptopRuntime["Ubuntu 26.04 ROS 2 Lyrical Host (amr_bringup)"]
        LMS["LaptopMappingService (SessionCoordinator + MapStore)"]
        Planner["ExplorationPlanner + RecoveryController"]
        Nav2["Nav2 planner_server (NavfnPlanner)"]
        Slam["slam_toolbox (online_async)"]
        RosBridge["RosSlamBridge"]
        SimProf["SimulationProfile + SimulationModeGate"]
        PhysNode["physical_mapping_node + PhysicalMotionGate"]
        PhysAdapter["PhysicalRobotAdapter (physical_link C3)"]
        LegacyGate["CommandGateNode + HardwareFeedbackNode (Stage 1)"]
    end

    subgraph SimBackend["Gazebo Sim 10 Backend (amr_simulation / amr_description)"]
        GzWorld["Gazebo indoor.sdf + amr.urdf.xacro"]
        ModePlugin["libamr_mode_profile.so (actuator.sock)"]
        BumperPlugin["libamr_bumper_state.so"]
        GzBridge["ros_gz_bridge"]
    end

    subgraph PhysBackend["ESP32-S3 Physical Robot (esp32_robot_controller)"]
        EspLink["LocalLink Wi-Fi STA + RobotEndpoint (C3 UDP)"]
        EspCtrl["RobotController + MotorHealth"]
        EspHw["Peripherals: LD14 UART + PCNT Encoders + I2C MPU-6050 & MKE-M18"]
    end

    SimCLI -->|"operator.sock (SEQPACKET)"| SimProf
    MapCLI -->|"laptop_operator.sock / laptop_status.sock"| LMS
    LMS --> Planner
    Planner -->|"/compute_path_to_pose"| Nav2
    LMS <--> RosBridge
    RosBridge <-->|"/scan, /odom, /tf, /map"| Slam
    RViz <--|"/map, /scan, /tf, /plan"| Slam

    LMS -->|"coordinator.sock (RemoteSimulationGate)"| SimProf
    SimProf <-->|"actuator.sock (50 ms lease + samples)"| ModePlugin
    ModePlugin <--> GzWorld
    BumperPlugin --> GzBridge
    GzBridge -->|"/bumper/*"| SimProf

    Teleop -->|"/cmd_vel"| LegacyGate
    LegacyGate -->|"/cmd_vel_safe"| GzBridge

    PhysNode --> LMS
    PhysNode --> PhysAdapter
    PhysAdapter <-->|"Private Wi-Fi C3 UDP (HMAC-SHA256)"| EspLink
    EspLink --> EspCtrl
    EspCtrl <--> EspHw
```
<!-- Text fallback: Operator clients interact locally with the Ubuntu 26.04 ROS 2 host: simulation_operator connects to SimulationProfile via operator.sock, laptop_mapping_operator connects to LaptopMappingService via laptop_operator.sock and laptop_status.sock, RViz2 subscribes to /map, /scan, /tf, and /plan, and legacy Stage 1 teleop_twist_keyboard publishes /cmd_vel to CommandGateNode. Inside the host, LaptopMappingService coordinates SessionCoordinator, MapStore, ExplorationPlanner (with optional Nav2 planner_server via /compute_path_to_pose), RecoveryController, and RosSlamBridge (talking to slam_toolbox). In simulation, LaptopMappingService delegates motion gating over coordinator.sock to SimulationProfile, which exchanges 50 ms drive leases and sensor samples over actuator.sock with Gazebo's libamr_mode_profile.so plugin alongside libamr_bumper_state.so and ros_gz_bridge. On physical hardware, physical_mapping_node composes LaptopMappingService in-process with PhysicalMotionGate and PhysicalRobotAdapter, exchanging HMAC-SHA256 C3 UDP datagrams over private Wi-Fi with the ESP32-S3 LocalLink, RobotEndpoint, RobotController, and hardware Peripherals (LD14 LiDAR, PCNT encoders, MPU-6050 IMU, MKE-M18 motor driver). -->

### Data Flow

1. **Sensor Acquisition & Freshness Validation (`C1`)**:
   - *Simulation*: `ModeProfile` (`mode_profile_system.cpp`) captures Gazebo `/scan`, `/sim/imu`, and 50 Hz `JointPosition`/`JointVelocity` wheel states, stamping them with both simulation and steady-clock capture nanoseconds and streaming `sample ...` packets over `actuator.sock` to `SimulationProfile`. `SimulationProfile` validates schema/epoch/timestamps in `RobotObservations` (freshness limits: `lidar <= 500 ms`, `wheel_feedback <= 200 ms`, `imu <= 200 ms`) and republishes JSON `Observation` messages on `/simulation_profile/observation` for `LaptopMappingService`.
   - *Physical*: `Peripherals::sample()` on the ESP32-S3 reads UART1 LD14 47-byte CRC-checked frames into 360-bin revolutions (~6 Hz) and samples PCNT quadrature counters + I²C MPU-6050 registers every 20 ms (50 Hz). `RobotEndpoint` transmits HMAC-SHA256 signed `OBSERVATION` (kind 4) and 10 Hz `HEALTH` (kind 5) UDP datagrams to `PhysicalRobotAdapter`, which translates controller monotonic timestamps into laptop `monotonic_ns()`, reassembles two-sector LiDAR scans, and feeds `RobotObservations`.
2. **SLAM, Map Persistence & Visualization Snapshots (`U2` / `C7`)**:
   - `LaptopMappingService.step_once()` ingests fresh `C1` observations, updates `OdometryPoseTracker` (or reads `slam_toolbox` `/map` and `map -> odom -> base_link` TF via `RosSlamBridge`), updates `SlamToolboxBackendAdapter`, and periodically checkpoints `OccupancyGrid` + `ResumeState` + `SavedMapMetadata` + `catalogue.json` via `MapStore` (atomic temp-write + `fsync` + `os.replace`).
   - Read-only or operator clients calling `status` or `inspect-map` receive JSON snapshots of session phase, checkpoint lag, active faults, and `visualization_snapshot()` (`mapId`, `frameId`, `width`, `height`, `resolution`, `occupancy`, `pose`, `poseValidity`).
3. **Motion Planning, Gating & Actuation (`C2` / `C3`)**:
   - In `autonomous` mode during `running` phase, `ExplorationPlanner.propose()` extracts reachable unknown frontier clusters, computes an obstacle-free path via `Nav2PlannerClient` (`/compute_path_to_pose`) or obstacle-inflated BFS (augmenting persisted walls with `extract_live_obstacles()`), and proposes `(linear_mps, angular_radps)` with a short monotonic validity horizon (`now + 250 ms`).
   - `SimulationModeGate` (or `PhysicalMotionGate`) verifies gate epoch, mode generation, monotonic command sequence, active `MotionAuthorization`, and fresh `C1` required inputs before admitting velocity output.
   - `SimulationProfile` clamps speed/wheel RPM (`CommandGate`) and sends 50 ms `lease` packets over `actuator.sock`; `PhysicalRobotAdapter` renews 2000 ms `DRIVE_PERMISSION` windows and sends signed `DRIVE` packets with controller-monotonic validity deadlines to the ESP32-S3, which scales wheel duty and transmits 6-byte I²C frames (carrying a 100 ms hardware timeout) to the MKE-M18 motor driver.

### Key Design Decisions

- **Local Owner-Only `AF_UNIX` `SOCK_SEQPACKET` IPC with `SO_PEERCRED`**: All local control boundaries (`actuator.sock`, `operator.sock`, `coordinator.sock`, `laptop_operator.sock`, `laptop_status.sock`) require `0700` owner-only runtime directories, preserve message boundaries without framing bugs via `SOCK_SEQPACKET`, verify `ucred.uid == os.getuid()`, and refuse to unlink live listener sockets (`_prepare_socket_path`).
- **Steady/Monotonic Clocks Across All Safety Boundaries**: Command timeouts (`0.5 s`), native Gazebo actuator leases (`50 ms` / `60 ms` max), C1 sensor freshness (`500 ms` / `200 ms`), mode-switch stationarity (`2.0 s`), relocalization deadlines (`60 s`), and C3 drive windows (`2000 ms` window, `250 ms` controller watchdog) use monotonic clocks so paused simulation time or wall-clock NTP jumps cannot extend motion validity.
- **Separation of Persistent Map Occupancy from Live Obstacle Avoidance**: `SlamToolboxBackendAdapter` raytraces persistent free/occupied cells, while `extract_live_obstacles()` independently inflates current LiDAR hits (`0.16 m` safety radius) for `ExplorationPlanner`, preventing transient obstacles from permanently blocking maps while ensuring immediate collision avoidance.
- **Disabled-by-Default Firmware Builds & Hardware/Software Evidence Separation**: `sdkconfig.defaults` leaves all GPIO pins `-1` and `CONFIG_AMR_MAX_DUTY=0` so CI/release firmware images cannot energize motors accidentally; `CommissioningRecord` (`C6`) enforces that automated software runs record `physical-robot` checks strictly as `pending-physical-check`.
- **Network Isolation on Physical Host**: `physical_mapping_node.py` forces `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, strips `ROS_STATIC_PEERS` and `FASTDDS_BUILTIN_TRANSPORTS`, verifies wireless sysfs (`/sys/class/net/<iface>/wireless|phy80211`) and OS netmask ioctls, and binds UDP directly to the Wi-Fi interface via `SO_BINDTODEVICE`.

### Improvement Opportunities

1. **Unify Physical and Simulation Manual/Autonomous Mode Gating (`F-I01`)**: `PhysicalMotionGate` (`physical_robot_adapter.py:416–471`) currently blocks `manual` mode (`request_mode('manual') -> False`) and lacks a manual-mode C3 `DRIVE_PERMISSION` lifecycle or operator drive/mode IPC endpoint. Extending `PhysicalMotionGate` to mirror `SimulationModeGate`'s stationary `manual <-> autonomous` state machine while managing C3 `DRIVE_PERMISSION` windows for supervised manual driving will unify operator control across both profiles.
2. **Consolidate Simulation Launch & Web Gateway Boundary**: Replacing legacy `mapping.launch.py` + `teleop_twist_keyboard` as the primary simulation entry point with the session-managed runtime and a single local web backend gateway (bridging drive/mode control, single-tab control ownership locks, and `visualization_snapshot()` including grid `origin`) will remove the current split across multiple terminal tools and sockets.
3. **Parameterize Physical Odometry Geometry**: `OdometryPoseTracker` in `laptop_mapping_node.py` uses default `wheel_separation=0.220` m, whereas `sdkconfig.physical-bench` measures `160 mm` (`0.160 m`); exposing robot kinematics in `laptop_mapping.yaml` / `physical_mapping.yaml` will prevent odometry yaw scale drift when `slam_toolbox` is not supplying TF.
4. **Update Release Packaging Allowlist & Stale Docs**: `scripts/release_archive.py` needs explicit allowlist rules before any web UI static assets or new entry points are packaged, and `docs/release-packaging.md:64–66` should be updated to reflect that `test_u2_laptop_mapping_live_acceptance.py` is now present.

## Interaction Diagrams

### 1. Switchable Simulation Manual Drive & Stationary Mode Transition (`U1`)

```mermaid
sequenceDiagram
    participant Op as Operator Client
    participant Sim as SimulationProfile (SimulationModeGate)
    participant Gz as ModeProfile Plugin (Gazebo C++)

    Gz->>Sim: actuator.sock: sample wheel_feedback / lidar / imu
    Op->>Sim: operator.sock: {"op": "state"}
    Sim-->>Op: {mode: "manual", gate_epoch, generation, health: fresh}
    Op->>Sim: operator.sock: {"op": "drive", command: {source_mode: "manual", seq: 1, linear: 0.12, ...}}
    Sim->>Sim: SimulationModeGate.admit() + CommandGate.output()
    Sim-->>Op: {"accepted": true}
    Sim->>Gz: actuator.sock: lease <epoch> <seq> <now+50ms> 0.12 0.0
    Gz-->>Sim: applied motion <ts>
    Op->>Sim: operator.sock: {"op": "mode", "mode": "autonomous"}
    Sim->>Sim: request_mode("autonomous") -> revoke motion, await stationary sample
    Sim-->>Op: {"accepted": true}
    Sim->>Gz: actuator.sock: lease <epoch> <seq+1> <now+50ms> 0.0 0.0
    Gz->>Sim: sample wheel_feedback (|vel| <= 0.01 rad/s, post-request)
    Sim->>Sim: confirm_stationary() -> mode="autonomous", generation+=1, state="stopped"
```
<!-- Text fallback: Gazebo's ModeProfile plugin streams wheel_feedback, lidar, and imu samples over actuator.sock to SimulationProfile. An operator client queries {"op":"state"} on operator.sock, receives the current manual mode, gate_epoch, and generation, and sends {"op":"drive"} with a manual ModeDriveAdmission command. SimulationProfile validates admission and CommandGate limits, replies {"accepted":true}, and sends a 50 ms velocity lease over actuator.sock to Gazebo. When the operator requests {"op":"mode","mode":"autonomous"}, SimulationModeGate immediately revokes active motion, sends zero velocity leases, waits for a fresh post-request wheel_feedback sample with wheel speeds <= 0.01 rad/s within 2 seconds, and transitions to autonomous mode in stopped state with incremented generation. -->

### 2. Autonomous Multi-Session Exploration, Checkpointing & Charging Recovery (`U2`)

```mermaid
sequenceDiagram
    participant CLI as laptop_mapping_operator
    participant Svc as LaptopMappingService
    participant Plan as ExplorationPlanner / Nav2
    participant Store as MapStore (Disk)
    participant Gate as MotionGate (Sim or Physical)

    CLI->>Svc: laptop_operator.sock: create-map "Office" -> start
    Svc->>Gate: acknowledge(fault) + resume(ResumeRequest)
    Gate-->>Svc: disposition: "accepted"
    loop 20 Hz Service Tick (step_once)
        Svc->>Svc: Ingest C1 observations / RosSlamBridge(/map, TF)
        Svc->>Plan: propose(grid, pose, live_obstacles)
        Plan-->>Svc: ExplorationProposal(exploring, linear, angular)
        Svc->>Gate: authorize() + admit(ModeDriveAdmission, "autonomous")
        alt Every 20s Checkpoint Cadence
            Svc->>Store: save_version() (temp JSON + fsync + atomic rename)
        end
    end
    CLI->>Svc: pause (chargingIntent: true)
    Svc->>Gate: stop()
    Svc->>Store: flush_pending_save() -> phase="paused", chargingReady=true
    Note over Svc: Robot lifted for charging, then returned stationary to floor
    Svc->>Svc: Detect unsupported -> supported+stationary transition -> phase="recovering"
    loop Up to 60s Recovery Deadline
        Svc->>Svc: match_scan_to_map() across 3 consecutive stationary LiDAR scans
    end
    Svc->>Gate: acknowledge() + resume() -> phase="running"
```
<!-- Text fallback: laptop_mapping_operator sends create-map and start over laptop_operator.sock to LaptopMappingService, which acknowledges gate faults and submits an explicit ResumeRequest to the MotionGate. On each 20 Hz step_once tick, LaptopMappingService ingests fresh C1 sensor observations and SLAM Toolbox /map updates, asks ExplorationPlanner (and optional Nav2) for an obstacle-clear velocity proposal, admits autonomous drive commands through MotionGate, and commits crash-consistent checkpoints to MapStore every 20 seconds. When paused with chargingIntent=true, the service stops the gate and flushes pending saves. Upon detecting physical lift and stationary floor return, it enters recovering phase, matches 3 consecutive stationary LiDAR scans against the committed occupancy grid within 60 seconds, re-authorizes MotionGate, and resumes autonomous mapping. -->

### 3. Physical ESP32-S3 Authenticated C3 Handshake, Telemetry & Drive Window (`U3`)

```mermaid
sequenceDiagram
    participant Gate as PhysicalMotionGate
    participant Adap as PhysicalRobotAdapter (Laptop)
    participant ESP as RobotEndpoint / RobotController (ESP32-S3)
    participant Motor as MKE-M18 I2C Driver

    Adap->>ESP: UDP HELLO_INIT (id="laptop", v1, laptop_nonce, HMAC-PSK)
    ESP-->>Adap: UDP HELLO_CHALLENGE (boot_epoch, ctrl_nonce, laptop_nonce, HMAC-PSK)
    Adap->>Adap: Derive session_key = HMAC(PSK, "c3-sess-v1" || conn_epoch || ...)
    Adap->>ESP: UDP HELLO_CONFIRM (conn_epoch, ctrl_nonce, HMAC-session_key)
    ESP-->>Adap: UDP HEALTH (10 Hz) + OBSERVATION (LiDAR 6 Hz, Enc/IMU 50 Hz)
    Gate->>Adap: authorize(session_id, authorization_id)
    Adap->>ESP: UDP DRIVE_PERMISSION (session_id, auth_id, seq)
    ESP-->>Adap: UDP ACK (seq, window_id, expires_at = now + 2000 ms)
    Gate->>Adap: admit(ModeDriveAdmission) -> drive(linear, angular, valid_until)
    Adap->>ESP: UDP DRIVE (session_id, auth_id, window_id, v, w, deadline_ns)
    ESP->>Motor: I2C 6-byte duty ch0 & ch1 (100 ms driver timeout)
    Note over ESP,Motor: If command ceases >250 ms or STOP arrives -> immediate zero duty & inhibited state
```
<!-- Text fallback: PhysicalRobotAdapter initiates a 3-way C3 UDP handshake with the ESP32-S3 RobotEndpoint using HELLO_INIT and HELLO_CHALLENGE signed with the 32-byte pre-shared key, derives a per-connection session key, and sends HELLO_CONFIRM. Once authenticated, the ESP32-S3 streams 10 Hz HEALTH and 6 Hz LiDAR / 50 Hz encoder+IMU OBSERVATION datagrams. Before motion, PhysicalMotionGate authorizes PhysicalRobotAdapter, which requests DRIVE_PERMISSION and receives an ACK granting a 2000 ms window_id (renewed 500 ms before expiry). Admitted DRIVE datagrams carrying that window_id and controller-monotonic deadline cause the ESP32-S3 to transmit 6-byte I2C duty commands (with 100 ms hardware expiry) to the MKE-M18 motor driver; any STOP frame, stale sensor, or >250 ms command gap immediately zeroes motor output and inhibits the controller. -->

### 4. Legacy Stage 1 Standalone Simulation Command Gating (`mapping.launch.py`)

```mermaid
flowchart LR
    KB["teleop_twist_keyboard"] -->|"/cmd_vel (Twist)"| CG["CommandGateNode (20 ms STEADY_TIME)"]
    GzC["Gazebo BumperState Plugin"] -->|"/sim/bumper/*"| Bridge["ros_gz_bridge"]
    Bridge -->|"/sim/bumper/* (Contacts)"| HF["HardwareFeedbackNode"]
    HF -->|"/bumper/{left,center,right} (Bool)"| CG
    CG -->|"/cmd_vel_safe (clamped, <=60 RPM, 0.5s timeout)"| Bridge
    Bridge -->|"/model/amr/cmd_vel"| DD["Gazebo DiffDrive"]
```
<!-- Text fallback: In the legacy Stage 1 launch, teleop_twist_keyboard publishes /cmd_vel Twist commands to CommandGateNode. Gazebo's BumperState plugin publishes 50 Hz contact snapshots through ros_gz_bridge to HardwareFeedbackNode, which publishes Bool states on /bumper/left, /bumper/center, and /bumper/right to CommandGateNode. Using a 20 ms steady-time clock timer, CommandGateNode validates finite inputs, enforces fresh unpressed bumpers within 0.5 s, clamps body and 60 RPM wheel speeds, zeroes output after 0.5 s of command silence, and publishes /cmd_vel_safe back through ros_gz_bridge to Gazebo DiffDrive. -->
