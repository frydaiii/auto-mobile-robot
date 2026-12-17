# Environment Provisioning Validation Report — `web-control-ui`

## Upstream Provenance

Validates the provisioned local operator environment against `u1`–`u4` `infrastructure-specification.md`, `u1`–`u4` `security-requirements.md`, `cd-config.md`, `environment-inventory.md`, and `operation.md`.

## Provisioning & Health Validation Results

| Check | Command / Evidence | Outcome | Notes |
| --- | --- | --- | --- |
| Local Host OS & Toolchain | `lsb_release -ds`, `python3 --version`, `node --version`, `g++ --version` | **PASS** | `Ubuntu 26.04.1 LTS`, `Python 3.14.4`, `Node v26.15.0`, `g++ 15.2.0`, `ROS 2 Lyrical` |
| Local ROS 2 Overlay Sync | `cd ros2_ws && colcon build --symlink-install` (`5.74 s`) | **PASS** | Fixed stale `ros2_ws/install/` overlay detected during pre-check; installed `amr_description`, `amr_simulation`, and `amr_bringup` cleanly |
| Unified Primary Launch Args | `ros2 launch amr_bringup web_control_simulation.launch.py --show-args` | **PASS** | Exposes `gui`, `rviz`, `runtime_dir`, `map_root`, `hardware_config`, `web_host` (`0.0.0.0`), `web_port` (`8080`), `web_static_dir` |
| Staged Offline Static Bundle | `ls -la ros2_ws/install/amr_bringup/share/amr_bringup/web_static/` | **PASS** | `index.html`, `styles.css`, `app.js`, and `asset-manifest.json` (`83,546` bytes `<= 150 KiB`) present and valid |
| Gateway HTTP/CSP & 6-Client Health | `amr_release_checks.sh quick` + live 6-WS-client `/proc` probe | **PASS** | HTTP `200` on `/` (CSP `default-src 'self'`, `nosniff`) and `/api/v1/health` (`no-store`); `26.70 MiB` RSS, `0.48%` of 1 CPU core |
| Secrets & Isolation Audit | `test_u4_web_control_launches.py`, `test_u2_web_control_{ipc,server}.py`, `test_u1_runtime_bridges.py` | **PASS** | `0700` IPC dirs + `SO_PEERCRED`, `LOCALHOST` DDS, `robot.psk` absent from web gateway & logs, path-traversal `404` |

## Security & Drift Review (`operation.md`)

- **Security Impact**: No existing security control was weakened or bypassed. Adding the local web surface (`0.0.0.0:8080`) maintains strict plane separation from ROS 2 DDS (`LOCALHOST`), `0700` Unix IPC (`SO_PEERCRED`), and the `0600` `robot.psk` C3 UDP plane.
- **Drift Prevention**: Rebuilding `web-control-ui/dist/` and syncing `ros2_ws/src/amr_bringup/web_static/` is automated in `scripts/amr_release_checks.sh` (`web_ui_tests`, `build_release_ros`) and `.agents/skills/run-amr-project/scripts/run.sh web`.
- **Hardware Commissioning Boundary (`NFR9`)**: Physical ESP32-S3 environment provisioning (`idf.py` flash, NVS/PSK setup, bench checks) remains strictly operator-executed per `firmware/esp32_robot_controller/COMMISSIONING.md` and was not triggered automatically.
