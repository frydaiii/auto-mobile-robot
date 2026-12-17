# Dependencies

## Internal Cross-Package Dependencies

```mermaid
flowchart LR
    Bringup["amr_bringup (ament_python)"] -->|"URDF/Xacro launch expansion"| Desc["amr_description (ament_cmake)"]
    Bringup -->|"indoor.sdf, bridge.yaml, libamr_mode_profile.so"| Sim["amr_simulation (ament_cmake)"]
    Desc -->|"Gazebo plugin filenames"| Sim
    Bringup <-->|"C3 v1 UDP wire contract"| Core["firmware/esp32_robot_controller/core (C++17)"]
    EspMain["firmware/.../main (ESP-IDF)"] --> Core
    EspHost["firmware/.../host (CMake/CTest)"] --> Core
    Scripts["scripts/amr_release*"] -->|"Builds, tests & stages"| Bringup
    Scripts -->|"Builds, tests & stages"| Desc
    Scripts -->|"Builds, tests & stages"| Sim
    Scripts -->|"Builds host CTest & ESP32 binaries"| EspMain
    HwVerify["scripts/hw_verify.py"] <-->|"115200-baud JSON serial"| Bench["firmware/.../bench_diag.ino"]
```
<!-- Text fallback: amr_bringup depends on amr_description for Xacro robot expansion and on amr_simulation for indoor.sdf, bridge.yaml, and libamr_mode_profile.so; amr_description references amr_simulation's compiled Gazebo plugins. amr_bringup's physical_link.py implements the exact C3 v1 UDP wire contract shared with firmware/esp32_robot_controller/core, which is included by both ESP-IDF main/ and Linux host/ CTest targets. Root scripts/amr_release* build, test, and package the three ROS packages plus ESP32 firmware, while scripts/hw_verify.py talks over USB serial to bench_diag.ino. -->

| Consumer | Internal Dependency | Coupling Mechanism |
| --- | --- | --- |
| `amr_bringup` | `amr_description` | `package.xml` `<exec_depend>`, `get_package_share_directory('amr_description')` for `urdf/amr.urdf.xacro` |
| `amr_bringup` | `amr_simulation` | `package.xml` `<exec_depend>`, `worlds/indoor.sdf`, `config/bridge.yaml`, `lib/libamr_mode_profile.so`, `actuator.sock` protocol |
| `amr_description` | `amr_simulation` | `amr.urdf.xacro` default plugin paths `libamr_bumper_state.so` and `libamr_mode_profile.so` |
| `amr_bringup.physical_link` | `firmware/.../core/{codec,handshake,controller,endpoint}.hpp` | Shared C3 v1 binary frame layout, HMAC-SHA256 `c3-sess-v1` key derivation, and `host/wire_vector.txt` conformance vector |
| `scripts/hw_verify.py` | `firmware/.../bench_diag/bench_diag.ino` | Shared GPIO pin map (`EXPECTED_PINS`) and 115200-baud JSON-line USB serial diagnostic commands |
| `scripts/release_archive.py` | `amr_bringup`, `amr_description`, `amr_simulation`, `firmware` | Explicit filename allowlist (`ROS_PACKAGES`, `ROS_COMMANDS`, `FIXED_PAYLOADS`, `_allowed()`) |

## External Dependencies by Subsystem

### 1. ROS 2 Workspace (`ros2_ws/src/`)

| Dependency | Package(s) Using It | Scope | Purpose |
| --- | --- | --- | --- |
| `ament_cmake` | `amr_description`, `amr_simulation` | Buildtool | CMake build and ROS share/lib installation |
| `ament_python` / `setuptools` | `amr_bringup` | Build / Exec | Python package installation and console script generation |
| `rclpy` | `amr_bringup` | Exec | ROS 2 Python node, clock, QoS, publisher/subscriber, and action client runtime |
| `geometry_msgs`, `nav_msgs`, `sensor_msgs`, `std_msgs`, `tf2_msgs`, `rosgraph_msgs` | `amr_bringup`, `amr_simulation` | Exec | Standard ROS 2 velocity, odometry, occupancy grid, LiDAR/IMU/Range, Bool, TF, and clock messages |
| `ros_gz_sim`, `ros_gz_bridge`, `ros_gz_interfaces`, `gz_sim_vendor`, `gz-sim` | `amr_simulation`, `amr_bringup` | Build / Exec | Gazebo Sim 10 world execution, entity creation, C++17 `System` plugin APIs, and ROS<->Gazebo topic bridging |
| `robot_state_publisher`, `xacro` | `amr_bringup`, `amr_description` | Exec | Parameterized URDF expansion and static/joint TF publication |
| `slam_toolbox` | `amr_bringup` | Exec | `online_async_launch.py` (`CeresSolver`) 2D laser SLAM |
| `nav2_msgs`, `nav2_planner`, `nav2_navfn_planner`, `nav2_costmap_2d`, `nav2_lifecycle_manager`, `nav2_map_server` | `amr_bringup` | Exec | `ComputePathToPose` action server (`NavfnPlanner`), layered 2D costmap, lifecycle startup, and map persistence tools |
| `rviz2` | `amr_bringup` | Exec | Desktop map/scan/TF/path visualization |
| `teleop_twist_keyboard` | `amr_bringup`, `run.sh` | Exec | Legacy Stage 1 terminal keyboard `/cmd_vel` publisher |
| `python3-yaml` (`PyYAML`) | `amr_bringup` | Exec / Test | YAML configuration parsing |
| `python3-pytest`, `python3-coverage` | `amr_bringup`, `tests` | Test | Automated test execution and `>= 90%` branch coverage enforcement |

### 2. ESP32-S3 Firmware & Host Verification (`firmware/esp32_robot_controller/`)

| Dependency | Target | Version / Source | Purpose |
| --- | --- | --- | --- |
| ESP-IDF (`driver`, `esp_driver_gpio`, `esp_driver_i2c`, `esp_driver_pcnt`, `esp_driver_uart`, `esp_event`, `esp_netif`, `esp_timer`, `esp_wifi`, `lwip`, `mbedtls`, `nvs_flash`) | `esp32s3` firmware | `v6.1.1` (exact tag) | Hardware peripherals, Wi-Fi station, UDP sockets, NVS credentials, hardware SHA-256 + `mbedtls_platform_zeroize` |
| `OpenSSL::Crypto` (`libssl-dev`) | `host/` CTest & `u3_robot_fixture` | System APT (`ubuntu-26.04`) | Host HMAC-SHA256 implementation in `core/codec.hpp` (`#ifndef ESP_PLATFORM`) |
| Arduino ESP32 (`Arduino.h`, `Wire.h`, `arduino-cli`) | `bench_diag.ino` | `esp32:esp32:esp32s3` | Opt-in USB serial hardware wiring diagnostic sketch |

### 3. CI, Linting & Release Packaging (`scripts/`, `.github/workflows/`)

| Dependency | Scope | Purpose |
| --- | --- | --- |
| `ruff` | CI `lint` job | Python linting and format verification (`ruff.toml`) |
| `clang-format` | CI `lint` job | C++17 style verification across `amr_simulation` and `firmware` |
| `shellcheck` | CI `lint` job | Static analysis of `scripts/*.sh` |
| `libegl-mesa0`, `mesa-vulkan-drivers` | CI `quick` / `c4` / `c5` | Headless software EGL rendering for Gazebo `gpu_lidar` |
| `util-linux` (`unshare`) + `iproute2` (`ip`) | CI `c5` job | Network-namespace isolation (`unshare --user --map-root-user --net`) proving 100% offline 2-hour mapping operation |
| GitHub Actions (`actions/checkout@v6`, `actions/upload-artifact@v4`, GitHub REST API `2022-11-28`) | CI / `release_evidence.py` | Commit-pinned workflow execution and SHA-256-verified qualification artifact retrieval |
