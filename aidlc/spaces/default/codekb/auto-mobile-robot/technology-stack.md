# Technology Stack

## Operating Environment & Target Hardware

- **Host Operating System**: Ubuntu `26.04` LTS (`Resolute`, x86-64; native Ubuntu external operator laptop `AMD Ryzen 7 8745HS, ~22 GiB RAM` and WSL2 development support).
- **Embedded Robot Target**: Espressif `ESP32-S3` (`esp32s3`) driving a 2WD differential-drive chassis (MakerEdu MKE-M18 BD62130 I²C motor driver at `0x40`, 2× JGA25-370 motors with quadrature encoders, GY-521 MPU-6050 I²C IMU at `0x68`, LDROBOT LD14 115200-baud UART 2D LiDAR, 3S Li-ion/LiPo + 5 A fuse + LM2596S 5.0 V buck converter).

## Programming Languages

| Language | Version / Standard | Scope |
| --- | --- | --- |
| Python | `3.14` on Ubuntu 26.04 (`target-version = "py312"` in `ruff.toml`) | `amr_bringup` ROS 2 nodes, domain logic, IPC servers, CLI tools, `scripts/`, `tests/` |
| C++ | `C++17` (`cxx_std_17`) | Gazebo Sim plugins (`amr_simulation`), ESP32-S3 controller core & firmware (`firmware/esp32_robot_controller`), host CTest suite |
| C++ / Arduino | Arduino ESP32 (`esp32:esp32:esp32s3`) | Bench USB serial diagnostic sketch (`bench_diag/bench_diag.ino`) |
| Bash | POSIX / GNU Bash (`#!/usr/bin/env bash`, LF line endings) | `scripts/amr_release_checks.sh`, `.agents/skills/run-amr-project/scripts/run.sh` |
| XML / Xacro / SDF / YAML | ROS `package format="3"`, SDF `1.12`, YAML `1.2` | `package.xml`, `amr.urdf.xacro`, `indoor.sdf`, ROS/Nav2/SLAM/CI configuration |

## Robotics, Simulation & Embedded Frameworks

| Framework / Library | Version | Purpose |
| --- | --- | --- |
| ROS 2 | `Lyrical` (`ros2-apt-source 1.3.0`) | Core middleware (`rclpy`, `launch`, `launch_ros`, `ament_python`, `ament_cmake`, standard message/TF packages) |
| Gazebo Sim | `10 (Jetty)` (`gz-sim`, `ros_gz_sim`, `ros_gz_bridge`) | 3D rigid-body physics, `ogre2` sensor simulation (`gpu_lidar`, `imu`, `contact`), custom C++17 system plugins |
| SLAM Toolbox | `ros-lyrical-slam-toolbox` (`CeresSolver`) | Online asynchronous 2D laser SLAM (`0.05 m` occupancy grid on `/map`, `map -> odom` TF) |
| Nav2 | `ros-lyrical-nav2-*` (`nav2_planner`, `nav2_navfn_planner`, `nav2_costmap_2d`, `nav2_lifecycle_manager`, `nav2_map_server`) | Global A* path planning (`NavfnPlanner` via `/compute_path_to_pose`) and static/obstacle/inflation costmaps |
| RViz 2 | `ros-lyrical-desktop` (`rviz2`) | Desktop 2D/3D visualization (`config/mapping.rviz`; X11 `QT_QPA_PLATFORM=xcb` fallback) |
| ESP-IDF | `v6.1.1` (strict CMake version check) | ESP32-S3 RTOS (`CONFIG_FREERTOS_HZ=1000`), Wi-Fi STA, `lwip` sockets, NVS flash, hardware SHA-256, `i2c_master`, `pulse_cnt`, `uart` |

## Host Libraries & Storage Formats

- **Python Libraries**: Standard library (`dataclasses`, `socket`, `struct`, `hmac`, `hashlib`, `fcntl`, `termios`, `select`, `tarfile`, `urllib`, `json`, `unittest`) plus `PyYAML` (`python3-yaml`) and ROS 2 Python bindings (`rclpy`).
- **Native Crypto (Host Tests)**: `OpenSSL::Crypto` (`libssl-dev`) providing `HMAC(EVP_sha256(), ...)` parity with ESP32-S3 hardware SHA-256 in `firmware/esp32_robot_controller/host/`.
- **Persistence Format**: Local filesystem atomic JSON store (`MapStore`: `catalogue.json`, `maps/<map_id>/metadata.json`, `versions/<version_id>/occupancy.json`, `resume_state.json`, `version.json`); zero external database servers.
- **User Interface Stack**: None present in repository (`User Interface: None` prior to `web-control-ui`).

## Build, Test, Linting & CI Tooling

| Category | Tool | Configuration / Entry Point |
| --- | --- | --- |
| ROS Build | `colcon` (`ament_python`, `ament_cmake`) | `colcon build --symlink-install` (dev) / `--merge-install` (release) |
| Firmware Build | `idf.py` (CMake `>= 3.20` + Ninja) | `firmware/esp32_robot_controller/CMakeLists.txt` |
| Host C++ Build/Test | `cmake` (`>= 3.20`) + `ctest` | `firmware/esp32_robot_controller/host/CMakeLists.txt` |
| Python Test & Coverage | `pytest`, `unittest`, `coverage.py` | `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`) |
| Python Lint & Format | `ruff` | `ruff.toml` (`line-length = 120`, `E4, E7, E9, F, B`) |
| C++ Format | `clang-format` | `.clang-format` (root 4-space) & `ros2_ws/src/amr_simulation/.clang-format` (2-space) |
| Shell Lint | `shellcheck` + LF/shebang check | `.github/workflows/amr-release.yml`, `.gitattributes` |
| CI / Release | GitHub Actions (`ubuntu-26.04` + self-hosted `amr-qualification`) | `.github/workflows/amr-release.yml`, `scripts/amr_release.py` |
