# Code Structure

## Package Organization

| Location | Classification | Ownership and contents |
| --- | --- | --- |
| `ros2_ws/src/amr_bringup/amr_bringup/` | Policy/service and ROS handlers | `command_gate.py`, `command_gate_node.py`, `hardware_feedback.py`, `hardware_feedback_node.py`; package initializer |
| `ros2_ws/src/amr_bringup/launch/` | Composition/configuration | Single `mapping.launch.py` entrypoint |
| `ros2_ws/src/amr_bringup/config/` | Configuration/assets | Hardware defaults, SLAM parameters, RViz view |
| `ros2_ws/src/amr_bringup/test/` | Tests | Seven policy, ROS, launch, hardware-model, and stability test modules |
| `ros2_ws/src/amr_bringup/` | Packaging | `package.xml`, setuptools `setup.py`/`setup.cfg`, empty ament resource marker |
| `ros2_ws/src/amr_description/urdf/` | Robot model/assets | One configurable `amr.urdf.xacro` |
| `ros2_ws/src/amr_description/` | Packaging | Package manifest and asset-install CMake |
| `ros2_ws/src/amr_simulation/src/` | Native simulator service | `bumper_state.cpp` |
| `ros2_ws/src/amr_simulation/config/` | Integration configuration | `bridge.yaml` |
| `ros2_ws/src/amr_simulation/worlds/` | Simulation asset | Static `indoor.sdf` |
| `ros2_ws/src/amr_simulation/` | Build/packaging | Package manifest, C++17 shared-library CMake |
| `.agents/skills/run-amr-project/` | Project operation helper | Skill instructions, Bash `scripts/run.sh`, `agents/openai.yaml` metadata |
| `tests/test_run_skill.py` | Runner tests | Relocated-checkout/argument forwarding and invalid-mode checks |
| `docs/superpowers/` | Historical design documentation | One specification and one completed implementation plan |
| `README.md`, `ros2_ws/VALIDATION.md` | Project/evidence documentation | Setup, hardware roadmap, contracts, historical results and limitations |
| `ros2_ws/.coveragerc`, `.gitattributes`, project ignore entries | Tool configuration | Python coverage floor, shell LF endings, generated-output exclusions |

No firmware, application HTTP API, database model/migration, autonomous-navigation package, or repository CI configuration was discovered.

## Source Dependency Adjacency

- `command_gate_node.py` → `command_gate.py`, rclpy, geometry/std messages, Python time/partial.
- `command_gate.py` → Python math only.
- `hardware_feedback_node.py` → `hardware_feedback.py`, rclpy, ros_gz_interfaces, sensor/std messages.
- `hardware_feedback.py` → Python math only.
- `mapping.launch.py` → local package shares/configuration, Xacro, PyYAML, ament index, launch/launch_ros; includes upstream Gazebo and SLAM launches.
- `bumper_state.cpp` → Gazebo Sim components/model/system interfaces, Gazebo transport/messages/plugin registration, standard C++ utilities.
- Runner → ROS environment setup, colcon, built workspace setup, ROS CLI.
- Tests → corresponding application modules/assets and upstream test/runtime APIs. No application Python circular imports were found.

## Patterns and State

Small pure policy/conversion helpers are wrapped by ROS Nodes. A single launch composes upstream and local components; Xacro macros parameterize robot/sensors. A native plugin implements simulator Configure/PostUpdate interfaces and publishes latched contact snapshots. Hard-coded absolute topic names and fixed `indoor`/`amr` identities reflect a single-instance setup.

No repository persistence abstraction exists beyond upstream CLI map export instructions. See [API contracts](api-documentation.md) for topic and helper semantics and [component inventory](component-inventory.md) for responsibility ownership.

## Scan Boundary

Generated build/install/log trees, ignored maps and caches, framework installation/workflow records, repository internals, and account-local configuration were left unopened. All discovered hand-authored application files and documents listed above were analyzed; no application area was recorded as shallow. See [run record](reverse-engineering-timestamp.md).
