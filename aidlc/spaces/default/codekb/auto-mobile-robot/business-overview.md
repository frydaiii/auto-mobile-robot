# Business Overview

## Purpose and Domain

`auto-mobile-robot` is an indoor differential-drive Autonomous Mobile Robot (AMR) software and firmware stack targeting an external Ubuntu 26.04 LTS operator laptop paired either with a local Gazebo Sim 10 (Jetty) indoor simulator or with an ESP32-S3 physical 2WD robot over a dedicated, internet-disconnected WPA2 Wi-Fi LAN.

The system enables one operator to simulate, commission, manually teleoperate (currently in simulation), and run long-duration multi-session indoor 2D SLAM mapping (`<= 100 m²` single-floor spaces across up to 2-hour sessions) with crash-consistent persistent map storage, automatic frontier-based exploration, dynamic obstacle avoidance without corrupting fixed walls, and stationary multi-scan relocalization after power/charging interruptions.

## Key Operational Capabilities

1. **Physics-Based Indoor Simulation (`U1` / Stage 1 & Switchable Mode Profile)**
   - Models a two-wheel differential-drive chassis (`0.280 m × 0.220 m`) equipped with a 360-degree 2D LiDAR (LDROBOT LD14 model), 6-axis IMU (MPU-6050 model), dual front infrared ToF range fans (VL53L0X model), wheel encoders, and three contact bumper zones inside a 6 m × 6 m room with obstacles (`indoor.sdf`).
   - Enforces fail-closed velocity bounds (`0.15 m/s` linear, `0.6 rad/s` angular, `60 RPM` wheel speed ceiling), receipt-time command watchdogs, and 50 ms native Gazebo actuator leases (`libamr_mode_profile.so`).
   - Supports stationary switching between `manual` and `autonomous` modes in simulation via `SimulationModeGate` and local Unix `SOCK_SEQPACKET` IPC (`operator.sock` and `coordinator.sock`).

2. **Long-Term Multi-Session Laptop Mapping & Exploration (`U2`)**
   - Manages named persistent maps (`MapStore`) with atomic temp-file/fsync/rename commits, periodic 20-second checkpoints (45 s admission cutoff, 60 s worst-case progress loss bound), and clean crash recovery that discards incomplete staging directories.
   - Integrates ROS 2 `slam_toolbox` (`CeresSolver`) and optional Nav2 `NavfnPlanner` (`/compute_path_to_pose`) with an obstacle-inflated BFS fallback (`ExplorationPlanner`) to autonomously discover unknown frontiers while avoiding temporary obstacles (`extract_live_obstacles`) and clearing moved obstacles from persisted maps.
   - Executes stationary scan-to-map relocalization (`RecoveryController`, requiring 3 consecutive stationary scans with `>= 80%` inliers and `> 10%` competitor margin within a 60 s episode deadline) after pause-for-charging or map reload.

3. **Authenticated Physical Robot Control & Hardware Verification (`U3`)**
   - Connects the Ubuntu operator laptop to an ESP32-S3 robot controller over a private Wi-Fi subnet (`SO_BINDTODEVICE`, `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) using the custom C3 v1 binary UDP wire protocol authenticated per datagram with HMAC-SHA256 (`robot.psk` + derived session keys).
   - Enforces layered hardware-side safety on the ESP32-S3: fresh sensor health checks (LD14 LiDAR `< 500 ms`, quadrature PCNT encoders `< 200 ms`, MPU-6050 IMU `< 200 ms`), 2000 ms drive-permission windows, a 250 ms drive command watchdog, and a 100 ms driver-side hardware timeout on the MakerEdu MKE-M18 I²C motor controller (`CONFIG_AMR_MAX_DUTY=0` disabled by default in CI builds).
   - Provides a standalone USB serial bench verification suite (`bench_diag.ino` + `scripts/hw_verify.py`) to detect wiring faults, missing I²C peripherals, LiDAR CRC errors, swapped motor channels, or reversed quadrature encoder polarities before floor commissioning.

4. **Qualification & Relocatable Release Packaging**
   - Automates lint, unit/ROS test, `>= 90%` Python branch-coverage verification, C4–C6 qualification checks, and SHA-256-attested relocatable archive assembly (`amr-<version>.tar.gz` + `release-evidence.json`) through GitHub Actions (`.github/workflows/amr-release.yml`) and `scripts/amr_release.py`.

## Current Operator Interfaces and Active Evolution Context

Today, all operator interaction occurs through terminal CLIs (`ros2 launch`, `teleop_twist_keyboard`, `simulation_operator`, `laptop_mapping_operator`, `hw_verify.py`) and desktop `rviz2` (`config/mapping.rviz`); there is no graphical or web-based operator control UI in the codebase yet, and the physical robot profile (`PhysicalMotionGate`) currently permits only `autonomous` mode (`request_mode('manual')` returns `False`).
