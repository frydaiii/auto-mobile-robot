# Dependencies

## Local Package Graph

| Package | Local dependencies | Build/runtime boundary |
| --- | --- | --- |
| `amr_bringup` | `amr_description`, `amr_simulation` | Reads installed assets and native library path while composing runtime |
| `amr_description` | No declared local package dependency | Installs Xacro; runtime robot references native simulation plugin through a launch-supplied path |
| `amr_simulation` | No declared local package dependency | Builds plugin and installs room/bridge assets |

No circular Python module imports were found. The description's plugin reference and bringup's installed-library lookup form a runtime composition dependency, not a declared cyclic build graph.

## Declared External Dependencies

| Surface | Dependencies | Evidence |
| --- | --- | --- |
| Bringup build/package | ament_python, setuptools | `amr_bringup/package.xml`, `setup.py` |
| Bringup ROS runtime | ament_index_python, launch, launch_ros, rclpy, geometry_msgs, sensor_msgs, std_msgs, robot_state_publisher | Manifest and imports |
| Bringup mapping/integration | python3-yaml, xacro, ros_gz_sim, ros_gz_bridge, ros_gz_interfaces, slam_toolbox, rviz2, teleop_twist_keyboard, nav2_map_server, tf2_ros | Manifest; launch/configuration; documented map workflow |
| Description | ament_cmake, xacro | Manifest/CMake |
| Simulation | ament_cmake, gz_sim_vendor, gz-sim, ros_gz_sim, ros_gz_bridge, sensor_msgs, nav_msgs, geometry_msgs, rosgraph_msgs, tf2_msgs, ros_gz_interfaces | Manifest/CMake and native includes |
| Testing | python3-pytest, python3-coverage; Python unittest/XML/subprocess; actual ROS APIs and Xacro/`gz sdf` | Bringup manifest and tests |
| Runner/install instructions | Bash, colcon, ROS setup and CLI, rosdep/system apt packages | Runner and README |

The C++ library directly includes Gazebo Sim, transport, messages and plugin-registration headers, linking the `gz-sim::gz-sim` target. CMake declares C++17 and minimum CMake 3.10. This scan did not resolve exact transitive versions or audit dependency vulnerabilities. No package is classified as outdated merely from memory.

## Asset and Configuration Dependencies

- Launch requires installed package shares, `hardware.yaml`, Xacro model, bridge/world/SLAM/RViz files, and the compiled native library. Missing/invalid hardware YAML is not schema-validated before use.
- Native contact collision references rely on SDF conversion naming; the model regression test explicitly checks this (`test_hardware_model.py`).
- GPU LiDAR requires rendering even with GUI disabled; software/EGL fallback is documented. All room geometry is bundled, so no Fuel asset download is configured.
- Absolute topic/model/world names and fixed ROS domains used in validation require operator isolation for concurrent sessions.
- Physical sensors, firmware, local motor stopping and ESP32-S3/WiFi integration are proposed hardware dependencies, not working dependencies exercised by this simulation.

## Installation and Supply Evidence

The README documents apt/rosdep followed by colcon; the runner builds before each launch. Manifests contain no dependency version pins, lockfile, container image definition, or CI dependency provisioning. All local package manifests declare Apache-2.0; a top-level LICENSE file was not present in the discovered root inventory. This is metadata inventory, not a legal license assessment.

See [technology versions](technology-stack.md) and [quality assessment](code-quality-assessment.md) for limits and pending validation.
