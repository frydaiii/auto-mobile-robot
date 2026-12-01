# Component Inventory

This inventory describes existing hand-authored components. Upstream systems appear as dependencies, not newly implemented repository services. Heading names are the canonical component names used in the scope record.

## Launch Composition

- **Source**: `ros2_ws/src/amr_bringup/launch/mapping.launch.py`.
- **Responsibility**: read hardware defaults, expand Xacro, launch Gazebo, spawn robot, publish robot state, configure bridges/local nodes, include SLAM, optionally launch RViz.
- **Dependencies**: both local asset packages, ament index, launch/launch_ros, Xacro, YAML, upstream Gazebo/SLAM/RViz.
- **Consumers**: ROS CLI/repository runner. No autonomous task/session coordinator is included.

## Command Gate

- **Source**: `amr_bringup/command_gate.py` and `command_gate_node.py` under the Python package.
- **Responsibility**: finite command validation, body/wheel speed limiting, command timeout, required fresh clear bumpers, zero-command publishing.
- **Dependencies**: Python math/time, rclpy, Twist/Bool, hardware defaults; consumes adapted bumpers.
- **Consumers**: simulated DiffDrive through bridge. Local receipt-time watchdog is not a hardware emergency stop.
- **Current hardware boundary**: no physical bumpers are installed for now; the three-zone bumper feedback is simulated. BOM 26–27 are future Stage 4 equipment. Current `require_bumpers: true` defaults block motion without fresh publishers; later hardware bring-up must define gate/stopping behavior for installed sensors. No interlock or configuration changed. See [motion-gate details](api-documentation.md#current-physical-bumper-availability) and `README.md:95–103`.

## Hardware Feedback

- **Source**: `amr_bringup/hardware_feedback.py` and `hardware_feedback_node.py`.
- **Responsibility**: convert measured wheel positions to encoder counts, native IMU to orientation-unavailable raw data, ToF fans to nearest Range, contacts to bumper Bool.
- **Dependencies**: rclpy, sensor/std/ros_gz message packages, raw bridges and joint samples.
- **Consumers**: Command Gate bumpers; external ROS observation tools. No estimator consumes these to fuse odometry in the current launch.

## Robot Description

- **Source**: `ros2_ws/src/amr_description/urdf/amr.urdf.xacro` and package/build metadata.
- **Responsibility**: configurable chassis, wheels, rear caster, LiDAR, IMU, two ToF fans, bumper zones, DiffDrive/joint-state/native sensor configuration.
- **Dependencies**: Xacro, Gazebo native plugins, installed Bumper State Plugin path.
- **Consumers**: Launch Composition, Gazebo, robot state publisher, model tests. Physical dimensions/masses/sensor noise are provisional simulation assumptions.

## Bumper State Plugin

- **Source**: `ros2_ws/src/amr_simulation/src/bumper_state.cpp`; built as `libamr_bumper_state.so`.
- **Responsibility**: periodic three-zone contact/clear snapshots, latch impacts between snapshots, withhold snapshots for missing physics contact components, clear internal state on reversed simulation time.
- **Dependencies**: C++17, Gazebo Sim ECM/model/system interfaces, transport/messages/plugin registration.
- **Consumers**: bridge → Hardware Feedback. It returns while simulation is paused.

## Simulation World and Bridges

- **Source**: `ros2_ws/src/amr_simulation/worlds/indoor.sdf`, `config/bridge.yaml`, package/build metadata.
- **Responsibility**: self-contained static indoor room/obstacles and one-way topic translations for time, command, scan, odometry, TF, joints, and raw sensors.
- **Dependencies**: Gazebo native physics/rendering/IMU/contact systems and ros_gz_bridge.
- **Consumers**: Launch Composition and all ROS components. No moving-person scenario is bundled.

## Mapping and Visualization Configuration

- **Source**: `ros2_ws/src/amr_bringup/config/slam.yaml`, `mapping.rviz`, and hardware defaults in `hardware.yaml`.
- **Responsibility**: configure upstream online async SLAM mapping, map/odom/base frames, scan range/resolution/update settings and map-centric RViz displays.
- **Dependencies**: SLAM Toolbox, RViz, scan/TF/clock sources.
- **Consumers**: upstream processes. No application-defined graph reload, global relocalization flow, or temporary-obstacle map policy exists here.

## Repository Runner

- **Source**: `.agents/skills/run-amr-project/scripts/run.sh` and adjacent skill/agent metadata.
- **Responsibility**: portable relative-path ROS/workspace setup, build before launch, invoke mapping or keyboard teleop with forwarded arguments, X11 Qt default.
- **Dependencies**: Bash, ROS setup/CLI, colcon, installed workspace. WSL operating instructions are prose in the project skill.
- **Consumers**: operator/Codex. Stop/health ownership is described in the skill; no daemon/supervisor implements it.

## Verification Suite

- **Source**: seven `amr_bringup/test/` modules, `tests/test_run_skill.py`, `ros2_ws/.coveragerc`; historical `VALIDATION.md` and design/plan documentation.
- **Responsibility**: pure helper, real ROS boundary, launch/model conversion, stability, and relocated-runner regression coverage.
- **Dependencies**: unittest, pytest, coverage.py, ROS runtime, Xacro, `gz sdf`, subprocess/XML tools.
- **Consumers**: documented developer commands. Historical Python coverage excludes the native plugin and assets. No CI definition was found; no tests ran during this analysis.
