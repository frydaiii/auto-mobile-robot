# API Documentation

This repository exposes **zero public HTTP/REST/WebSocket endpoints today**. All runtime interfaces are local ROS 2 topics/actions, owner-only Unix `SOCK_SEQPACKET` IPC sockets, the private-Wi-Fi C3 binary UDP wire protocol, an Arduino USB serial JSON diagnostic protocol, and local CLI entry points.

---

## 1. Local Unix `SOCK_SEQPACKET` IPC Protocols

All Unix domain sockets reside inside an owner-only (`0700`) `runtime_dir` and enforce `SO_PEERCRED` (`uid == getuid()`). Unauthorized peers receive `{"error": "unauthorized peer"}` (simulation sockets) or `{"disposition": "rejected", "reason": "unauthorized peer uid"}` (laptop mapping sockets) and are closed immediately.

### 1.1 `LaptopMappingService` Operator & Status Sockets (`C7 v1.1.0`)
- **Location**: `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py`
- **Sockets**:
  - `<runtime_dir>/laptop_operator.sock` — full operator command set (mutating + read-only), max 64 KiB request
  - `<runtime_dir>/laptop_status.sock` — read-only endpoint accepting **only** `status` and `inspect-map` (`operator-readonly-endpoint` rejects all other commands)
- **Request JSON Schema (`OperatorCommand`)**:
  ```json
  {
    "requestId": "req-123",
    "command": "create-map | select-map | start | resume | pause | stop | inspect-map | status",
    "mapSelector": "optional-map-name-or-id",
    "chargingIntent": false,
    "contractVersion": "1.1.0"
  }
  ```
  - `create-map` / `select-map` require non-empty `mapSelector` and session phase in `("stopped", "paused")`.
  - `chargingIntent: true` is valid only on `pause` or `stop` when `return_provider` is configured (`simulation` supports it when wired; `physical` sets `chargingReturnSupported: false`).
- **Response JSON Schema (`OperatorCommandAck`)**:
  ```json
  {
    "requestId": "req-123",
    "disposition": "accepted | rejected",
    "reason": "ok | error-reason",
    "sessionPhase": "stopped | running | paused | recovering | faulted",
    "contractVersion": "1.1.0",
    "chargingReturnSupported": false,
    "chargingReady": false,
    "status": { "...": "present on status / start / resume / pause / stop / create-map / select-map" },
    "visualization": { "...": "present on inspect-map" }
  }
  ```
- **`status_snapshot()` fields (`status`)**:
  `profileId` (`"simulation"` | `"physical"`), `robotInterfaceVersion` (`"1.0.0"`), `operatorContractVersion` (`"1.1.0"`), `sessionId`, `mapId`, `phase`, `faultReason`, `lastCommittedVersionId`, `pendingSave`, `poseValid`, `chargingReturnSupported`, `chargingIntentAccepted`, `chargingReady`, `activeRecovery`, `catalogue` (list of `{mapId, displayName, currentVersionId}`).
- **`visualization_snapshot()` fields (`visualization` on `inspect-map`)**:
  `mapId`, `frameId` (`"map"`), `width` (cells), `height` (cells), `resolution` (m/cell), `occupancy` (row-major array of `-1` unknown, `0` free, `100` occupied), `pose` (`{frame_id, x, y, yaw, valid, observed_at_ns}` or `null`), `poseValidity` (`bool`). *(Note: `origin` `(x, y)` exists on the underlying `OccupancyGrid` dataclass in `laptop_mapping_models.py` but is not yet serialized in `visualization_snapshot()`.)*

### 1.2 `SimulationProfile` Operator Socket (`operator.sock`)
- **Location**: `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py` (`_operator_request`), max 4096-byte JSON packet.
- **Operations**:
  - `{"op": "state"}` -> Returns `GateSnapshot` + `receiver_bound` (`bool`) + `health` (`{"lidar": "fresh|stale|missing|invalid", "wheel_feedback": "...", "imu": "..."}`). `GateSnapshot` includes `gate_epoch`, `mode` (`"manual"` | `"autonomous"`), `requested_mode`, `generation`, `state` (`"active"` | `"stopped"` | `"inhibited"`), `output` (`[linear, angular]`), `fault`, `pending`, `authorization_id`.
  - `{"op": "mode", "mode": "manual" | "autonomous"}` -> `{"accepted": bool}` (initiates stationary switch; completes once a post-request fresh `wheel_feedback` sample confirms `|wheel_vel| <= 0.01 rad/s` within `2.0 s`).
  - `{"op": "drive", "command": {"gate_epoch": "...", "mode_generation": 0, "source_mode": "manual", "sequence": 1, "valid_until_ns": 123456789, "linear": 0.1, "angular": 0.0, "session_id": null, "authorization_id": null}}` -> `{"accepted": bool}` (admitted only on `"manual"` channel, `valid_until_ns - now <= 500 ms`).
  - `{"op": "stop"}` -> Calls `gate.stop()` and returns `{"accepted": true}`.

### 1.3 `SimulationProfile` Coordinator Socket (`coordinator.sock`)
- **Location**: `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py` (`_coordinator_request`), consumed by `RemoteSimulationGate` in `laptop_mapping_node.py`.
- **Operations**:
  - `{"op": "state"}` -> `GateSnapshot` dict
  - `{"op": "ack", "epoch": "<gate_epoch>", "fault_id": 1}` -> `{"accepted": bool}`
  - `{"op": "resume", "request": {ResumeRequest fields}}` -> `{"disposition": "accepted" | "stale" | "unacknowledged" | "ineligible"}`
  - `{"op": "authorize", "authorization": {MotionAuthorization fields}}` -> `{"accepted": bool}`
  - `{"op": "drive", "command": {ModeDriveAdmission fields}}` -> `{"accepted": bool}` (admitted only on `"autonomous"` channel with matching `session_id` and `authorization_id`)
  - `{"op": "stop"}` -> Calls `gate.revoke()` and returns `{"accepted": true}`

### 1.4 Native Gazebo Actuator & Sensor Socket (`actuator.sock`)
- **Location**: `ros2_ws/src/amr_simulation/src/mode_profile_system.cpp` (`amr_simulation::ModeProfile`), whitespace-delimited ASCII packets over `SOCK_SEQPACKET` (inbound max 512 B, outbound max 16 KiB).
- **Inbound (from `SimulationProfile`)**:
  - `bind <gate_epoch>` -> Binds once per epoch; retired epochs (up to 256) can never rebind.
  - `lease <gate_epoch> <sequence> <expires_ns> <linear_mps> <angular_radps>` -> Monotonic sequence, `0 < expires_ns - now <= 60_000_000` ns (`SimulationProfile` sends `50_000_000` ns leases every 10 ms; disconnects after 200 ms inactivity).
- **Outbound (from Gazebo plugin)**:
  - `bound <gate_epoch>` | `rejected binding` | `rejected lease`
  - `applied motion <now_ns>` | `applied zero <now_ns>`
  - `epoch <source_epoch>`
  - `sample <source_epoch> <stream> <seq> <sampled_sim_ns> <captured_steady_ns> <frame_id> <payload...>`

---

## 2. ROS 2 Topics, Actions & Parameters

### 2.1 Topics
| Topic | Message Type | Publisher -> Consumer | Notes |
| --- | --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `teleop_twist_keyboard` -> `CommandGateNode` | Legacy Stage 1 manual velocity input |
| `/cmd_vel_safe` | `geometry_msgs/msg/Twist` | `CommandGateNode` -> `ros_gz_bridge` | Stage 1 gated velocity (`simulation_profiles.launch.py` remaps bridge to `/simulation_unused_drive`) |
| `/scan` | `sensor_msgs/msg/LaserScan` | `ros_gz_bridge` or `RosSlamBridge` -> `slam_toolbox`, `nav2_planner`, `rviz2` | 383 rays in sim (`0.15..3.0 m`, 6 Hz); 360 rays on physical (`0.15..8.0 m`, 6 Hz) |
| `/odom` | `nav_msgs/msg/Odometry` | `ros_gz_bridge` or `RosSlamBridge` -> `RosSlamBridge`, `rviz2` | `odom -> base_link` differential-drive odometry |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | `robot_state_publisher`, `ros_gz_bridge`, `slam_toolbox`, `RosSlamBridge` | `map -> odom -> base_link -> sensor links` |
| `/map` | `nav_msgs/msg/OccupancyGrid` | `slam_toolbox` -> `RosSlamBridge`, `global_costmap`, `rviz2` | `0.05 m` resolution transient-local occupancy grid |
| `/global_costmap/costmap` | `nav_msgs/msg/OccupancyGrid` | `planner_server` -> `rviz2` | Nav2 static + obstacle + inflation costmap (`robot_radius: 0.22 m`) |
| `/plan` | `nav_msgs/msg/Path` | `planner_server` -> `rviz2` | Nav2 global path display |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | `HardwareFeedbackNode` | Orientation zeroed with `orientation_covariance[0] = -1.0` |
| `/encoder_ticks` | `std_msgs/msg/Int64MultiArray` | `HardwareFeedbackNode` | `[left_ticks, right_ticks]` (`1440` CPR default in sim) |
| `/range/left`, `/range/right` | `sensor_msgs/msg/Range` | `HardwareFeedbackNode` | Front IR ToF nearest range (`-inf` `< min`, `+inf` no return) |
| `/bumper/{left,center,right}` | `std_msgs/msg/Bool` | `HardwareFeedbackNode` -> `CommandGateNode`, `SimulationProfile` | 50 Hz simulated contact snapshots (no physical bumpers installed on hardware currently) |
| `/simulation_profile/observation` | `std_msgs/msg/String` | `SimulationProfile` -> `RosSlamBridge` | JSON-serialized `C1` `Observation` samples (`SENSOR_DATA` QoS) |
| `/simulation_profile/status` | `std_msgs/msg/String` | `SimulationProfile` | 10 Hz JSON status snapshot |
| `/simulation_profile/fault` | `std_msgs/msg/String` | `SimulationProfile` | JSON `FaultRecord` pushed on new inhibition |

### 2.2 Actions
- `/compute_path_to_pose` (`nav2_msgs/action/ComputePathToPose`) — Consumed by `Nav2PlannerClient` (`planner_id: "GridBased"` -> `nav2_navfn_planner::NavfnPlanner`, `use_astar: true`, `allow_unknown: true`, `tolerance: 0.25 m`, `0.15 s` timeout with non-blocking async replan support).

---

## 3. Physical Link C3 Authenticated Binary UDP Protocol (v1)

- **Specification & Implementation**: `firmware/esp32_robot_controller/C3-WIRE.md`, `core/codec.hpp`, `ros2_ws/src/amr_bringup/amr_bringup/physical_link.py`
- **Transport**: Dedicated offline WPA2-PSK private IPv4 Wi-Fi subnet; laptop UDP port `31415` <-> ESP32-S3 UDP port `31414`; max `1200 B` observation datagrams, max `256 B` control datagrams.
- **Frame Layout**: `Header (24 B: version_flags=0x10 [1B], kind [1B], payload_len [2B BE], connection_epoch [16B], sequence [4B BE]) || Payload (variable) || HMAC-SHA256 (32 B)`.
- **Authentication**: `HELLO_INIT (1)` and `HELLO_CHALLENGE (2)` authenticate under 32-byte `robot.psk`; `HELLO_CONFIRM (3)` and kinds `4..9` authenticate under `HMAC-SHA256(psk, "c3-sess-v1" || conn_epoch || ctrl_boot_epoch || laptop_nonce || ctrl_nonce)`.
- **Message Kinds**:
  - `1 HELLO_INIT` (`34 B`), `2 HELLO_CHALLENGE` (`49 B`), `3 HELLO_CONFIRM` (`32 B`)
  - `4 OBSERVATION`: stream `1` LiDAR (`375 B` per sector, 2 sectors × 180 `uint16` mm ranges), stream `2` wheel encoders (`25 B`, 4 floats: `left_pos, right_pos, left_vel, right_vel` in rad & rad/s), stream `3` IMU (`33 B`, 6 floats: gyro rad/s + accel m/s²)
  - `5 HEALTH` (`29 B`): controller monotonic time ns, boot epoch, 3 stream health bytes (`0=missing, 1=fresh, 2=stale, 3=invalid`), drive state (`0=stopped, 1=authorized, 2=inhibited`), fault cause (`0=none, 1=required_input, 2=watchdog, 3=window, 4=motor_driver`)
  - `6 DRIVE_PERMISSION` (`32 B`): `session_id (16B) || authorization_id (16B)`
  - `7 DRIVE` (`64 B`): `session_id (16B) || authorization_id (16B) || window_id (16B) || linear_mps (f32) || angular_radps (f32) || valid_until_ctrl_ns (u64)`
  - `8 STOP` (`32 B`): `session_id (16B) || authorization_id (16B)`
  - `9 ACK` (`28 B`): `request_sequence (u32) || window_id (16B) || window_expires_ctrl_ns (u64)`

---

## 4. Hardware Diagnostic Serial API & CLI Entry Points

- **Bench Diagnostic USB Serial Protocol (`bench_diag.ino` <-> `scripts/hw_verify.py`)**: 115200 8N1 newline-terminated ASCII commands returning one-line JSON objects: `PING`, `I2C`, `IMU`, `LIDAR [500..5000]`, `ENC`, `ZERO`, `STOP`, `MOTOR <0|1> <-120..120> <1..1000>`.
- **Installed ROS 2 & Root CLI Commands**:
  - `ros2 launch amr_bringup {mapping|simulation_profiles|laptop_mapping|physical_mapping|nav2_planner}.launch.py`
  - `ros2 run amr_bringup simulation_operator <operator.sock> {state | mode <manual|autonomous> | drive <lin> <ang> | stop}`
  - `ros2 run amr_bringup laptop_mapping_operator <laptop_operator.sock|laptop_status.sock> {create-map <name> | select-map <id> | start | resume | pause [--charging-intent] | stop [--charging-intent] | inspect-map | status}`
  - `python3 scripts/hw_verify.py [--port /dev/ttyACM0] [--flash] [--skip-lidar] [--with-motors] [--json]`
  - `python3 -m scripts.amr_release {build | verify}` and `bash scripts/amr_release_checks.sh {install-ros|quick|c4|c5|c6|stage}`
