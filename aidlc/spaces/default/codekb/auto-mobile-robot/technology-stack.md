# Technology Stack

## Declared and Documented Stack

| Layer | Technology / version evidence | Use |
| --- | --- | --- |
| Target OS | README: Ubuntu 26.04 x86-64 | Native development and WSL-based instructions |
| Robotics middleware | README: ROS 2 Lyrical; exact packages not pinned in manifests | Nodes, topics, time, transforms, launch |
| Simulation | README: Gazebo Jetty; historical validation calls it Sim 10 | Physics, rendering, native sensors and systems |
| Application language | Python 3; minor version not pinned | Four application modules and launch |
| Native language | C++17 in `amr_simulation/CMakeLists.txt` | Bumper snapshot system plugin |
| Robot/assets | Xacro/XML; SDF 1.12 in `indoor.sdf` | Parameterized model and bundled room |
| Configuration | YAML/PyYAML and RViz config | Hardware parameters, bridge, SLAM, view |
| Build | colcon, ament_python/setuptools, ament_cmake, CMake minimum 3.10 | Build/register/install three local packages |
| Local package versions | All three manifests and Python setup: 0.1.0 | Repository package metadata |
| Mapping | SLAM Toolbox online async launch, Ceres solver configured | Current-session 2D map building and loop closing |
| Visualization | RViz2 and Gazebo GUI, independently optional | Operator map/robot/sensor inspection |
| ROS/Gazebo integration | ros_gz_sim, ros_gz_bridge, ros_gz_interfaces, gz_sim_vendor | World/robot launch and standard-message bridges |
| Robot state / control tools | robot_state_publisher, tf2_ros, teleop_twist_keyboard | TF, inspection, manual commands |
| Map files | nav2_map_server CLI | Manual occupancy export/import; not full autonomy stack |
| Tests / quality | unittest, pytest, coverage.py; 90% configured Python floor | Unit/boundary/model/runner checks |
| Operating helper | Bash, Windows/WSL instructions | Repository runner and operator workflow |

## Version and Reproducibility Limits

This is a source scan, not an installed-package audit. No installed tools were invoked to establish exact runtime versions, and no dependency lockfile was found. ROS package manifests name dependencies without version constraints; the README supplies apt/rosdep commands. The declared platform and historical execution platform are evidence of intent/history, not proof of current compatibility or a fresh successful build.

The confirmed target laptop specification is documented in `README.md:256–260`; hardware capacity and WiFi performance are not measured by this analysis. No browser frontend, database, cloud platform, ESP32 firmware framework, or implemented WiFi protocol was found. Vendor hardware listings are project references rather than software package compatibility evidence.

See [dependency relationships](dependencies.md), [API details](api-documentation.md), and [quality/evidence limits](code-quality-assessment.md).
