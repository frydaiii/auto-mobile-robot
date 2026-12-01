# Existing API and Integration Contracts

## Interface Shape

The application uses ROS topics, Python helper methods, Gazebo transport, and launch/CLI inputs. No application HTTP/REST/GraphQL service, authentication middleware, custom ROS service/action definition, or network firmware protocol was found. Upstream SLAM/map-tool APIs may exist in installed dependencies; only their configured or documented uses below were established by this source scan.

## ROS Topic Contracts

| Topic | Type | Producer → consumer / semantics |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Keyboard/upstream caller → Command Gate. Only linear X and angular Z are used |
| `/cmd_vel_safe` | `geometry_msgs/msg/Twist` | Gate → ROS-to-Gazebo bridge → `/model/amr/cmd_vel`; unassigned axes remain zero |
| `/clock` | `rosgraph_msgs/msg/Clock` | Gazebo `/world/indoor/clock` → ROS simulation clock |
| `/scan` | `sensor_msgs/msg/LaserScan` | Native Gazebo LiDAR → bridge → SLAM/RViz; frame `lidar_link`, 383 idealized rays, 6 Hz, configured 0.15–3 m |
| `/odom` | `nav_msgs/msg/Odometry` | Gazebo wheel-joint DiffDrive → bridge; odom/base_link frames |
| `/joint_states` | `sensor_msgs/msg/JointState` | Gazebo joint publisher → bridge → state publisher/encoder adapter; named wheels, stamped radians |
| `/tf` | `tf2_msgs/msg/TFMessage` | Gazebo odom edge plus independent upstream SLAM/state publishers for their owned edges |
| `/robot_description` | Upstream robot-description topic | Robot state publisher / launch-generated Xacro → Gazebo create and RViz |
| `/map` | Upstream occupancy map | SLAM Toolbox → RViz/manual map saver |
| `/sim/imu` | `sensor_msgs/msg/Imu` | Gazebo native IMU → bridge → Hardware Feedback |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | Feedback adapter → external consumers; angular velocity/acceleration retained, orientation explicitly unavailable |
| `/sim/tof/left`, `/sim/tof/right` | `sensor_msgs/msg/LaserScan` | Nine-ray planar native fan → bridge → Hardware Feedback |
| `/range/left`, `/range/right` | `sensor_msgs/msg/Range` | Feedback adapter → external consumers; nearest valid fan return, infrared flag, preserved stamp/frame |
| `/sim/bumper/left`, `/sim/bumper/center`, `/sim/bumper/right` | `ros_gz_interfaces/msg/Contacts` | C++ periodic snapshot plugin → bridge → Hardware Feedback |
| `/bumper/left`, `/bumper/center`, `/bumper/right` | `std_msgs/msg/Bool` | Adapter → gate; true if contacts nonempty; each stream must be freshly received |
| `/encoder_ticks` | `std_msgs/msg/Int64MultiArray` | Adapter → external consumers; cumulative signed left/right quantized counts; dimension label names the wheels; no header timestamp |

Raw native contact events use `/sim/contact_events/{side}` in the robot asset; these differ from the periodic `/sim/bumper/{side}` snapshots. The latter include clear states and latch brief impacts. Missing required contact components withhold all plugin snapshots. See Xacro:185–199 and `bumper_state.cpp:42–76`.

## Timing, QoS, and Frame Semantics

### Current Physical Bumper Availability

The owner confirmed **no physical bumper switches or bumper assembly are installed for now**. The three bumper zones, contact snapshots, and `/bumper/{side}` publishers described above belong to the simulation. BOM items 26–27 are planned Stage 4 equipment, not installed hardware (`README.md:95–103,353–362`).

The current simulation YAML and ROS wrapper retain `require_bumpers: true`. With that requirement enabled, missing fresh bumper publishers block motion; copying these defaults onto the current bumper-free hardware would not enable driving. Hardware-specific gate configuration and stopping behavior must account for the sensors actually installed during later bring-up. This clarification neither disables the interlock nor establishes a replacement physical collision detector. The pure helper's `require_bumpers=False` default remains an API fact, not a selected hardware configuration.

### Existing Simulation Timing and Frames

`command_gate_node.py:26–35` uses depth-one command/bumper subscriptions and command publishing, with a 20 ms steady-clock timer. Command and bumper freshness are measured on monotonic ROS receipt time, not on message header time. The current default command expiry and bumper expiry are each 0.5 s. This protects the local simulation path and assumes timely non-replayed transport; it is not a physical emergency stop or future wireless replay guarantee.

The feedback adapter subscribes using sensor-data QoS and publishes depth ten. Bridge scan/joint/raw sensor streams use sensor-data QoS; the clock bridge uses CLOCK QoS. RViz requests Best Effort scan reliability and Transient Local map/robot-description durability. Source: node constructors, `bridge.yaml`, `mapping.rviz`.

Exclusive TF intent: upstream SLAM owns `map → odom`, Gazebo DiffDrive owns `odom → base_link`, and state publishing owns robot transforms. No additional estimator fusing IMU into odometry is configured. The simulated odometry is wheel-derived, not the independently queried simulator pose.

## Python Helper Contracts

| API | Input / output and behavior |
| --- | --- |
| `CommandGate(...)` | Positive finite body limits, timeout, geometry/RPM and bumper timeout; defaults 0.15 m/s, 0.6 rad/s, 0.5 s, 0.0325 m radius, 0.220 m track, 60 RPM. Pure helper defaults `require_bumpers=False`; ROS wrapper defaults it true |
| `receive(linear, angular, now)` | Invalid nonfinite command/time or uncleared required bumper state discards motion. Clamp body axes then proportionally scale combined wheel demand, preserving curvature |
| `receive_bumper(name, pressed, now)` | Record named receipt; contact invalidates prior command |
| `output(now)` | Return `(linear, angular)` if command and required bumpers fresh; otherwise `(0.0,0.0)`. Expiry equality stops; contact release requires a new command |
| `EncoderTicks(cpr)` | Positive finite integer counts per wheel revolution; invalid configuration raises ValueError |
| `update(names, positions, stamp)` | Named left/right wheel angles and timestamp → rounded cumulative pair. Reject missing/duplicate wheel names, mismatched arrays, nonfinite values, duplicate timestamp. First sample/time reversal resets origin |
| `nearest_range(ranges, minimum, maximum)` | Ignore NaN and above-max values; nearest below-min returns `-inf`, no valid return gives `+inf` |

Source: `command_gate.py:5–60`, `hardware_feedback.py:5–37`. State and timestamps are local/in-memory. Callers are internal Python/ROS components, with no separate authorization layer.

## Launch and Command-Line Inputs

- `ros2 launch amr_bringup mapping.launch.py`: `gui` and `rviz` Boolean-string choices, default true; `hardware_config` defaults to installed `hardware.yaml`. Launch always enables simulation time and spawns `amr` at (-2,-2,0.01) in `indoor` (`mapping.launch.py:15–68`).
- `hardware.yaml`: robot geometry/sensor macro values; command-gate parameters; encoder resolution. It is loaded with `yaml.safe_load`, but required mapping shape/keys have no explicit schema validation.
- `ros2 run amr_bringup command_gate` and `hardware_feedback`: two installed Python executables.
- Repository runner: `bash .agents/skills/run-amr-project/scripts/run.sh launch|keyboard [ROS arguments...]`; invalid mode exits 2, missing ROS/overlay exits 1. Launch rebuilds the workspace; keyboard mode requires an existing overlay. The script forwards arguments as separate quoted values.
- Manual map export: `nav2_map_server map_saver_cli` produces YAML/PGM; documented reload uses `map_server` lifecycle configure/activate. No repository command serializes and reopens a SLAM graph.

## Gaps Relevant to Later Contracts

There is no application contract for autonomous exploration/session completion, pose-confidence recovery after carrying, persistent-map temporary-object rejection, or ESP32-S3/WiFi frames/commands. Define these during later requirements/design work without assuming current ROS bridges implement them. See [quality assessment](code-quality-assessment.md).
