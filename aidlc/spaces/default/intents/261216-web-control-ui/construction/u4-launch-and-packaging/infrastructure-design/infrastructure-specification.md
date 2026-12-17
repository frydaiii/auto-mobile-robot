# Infrastructure Specification — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `security-design.md` (and consolidated `performance-design`, `reliability-design`, `scalability-design`, `observability-design` targets), `components.md` (`logical-components`), upstream `functional-spec.md`, `contract-summary.md` (`C-PKG-01`, `C-RUN-01`), `unit-of-work.md`, and `deployment-topology` (`\$0` local offline Ubuntu 26.04 LTS + ESP32-S3 topology).

## Local Offline Deployment Topology (`\$0` Cloud Cost)

```mermaid
flowchart LR
  Browser["Local LAN Browser (Laptop / Tablet / Phone)"] -->|"HTTP/WS :8080 (C-UI-01/02)"| Gateway["amr_web_gateway (U2 + staged U3 web_static)"]
  Gateway -->|"0700 AF_UNIX (C-IPC-01)"| Mapping["laptop_mapping / physical_mapping (U1)"]
  Gateway -->|"0700 AF_UNIX (C-IPC-02)"| Gate["simulation_profile / physical_mapping gate (U1)"]
  Mapping -->|"ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST"| Slam["slam_toolbox + Gazebo / C3 UDP"]
```
<!-- Text fallback: Local LAN Browser connects over HTTP/WS port 8080 to amr_web_gateway serving staged U3 web_static assets; amr_web_gateway talks exclusively over owner-only 0700 AF_UNIX sockets to U1 mapping and motion-gate nodes under ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST. -->

## Launch & Packaging Topology

1. **Staged Static Assets (`C-PKG-01`)**:
   - `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` (`<= 150 KiB`) copied into `ros2_ws/src/amr_bringup/web_static/`.
   - `ros2_ws/src/amr_bringup/setup.py` installs `('share/amr_bringup/web_static', glob('web_static/*'))`.
2. **Primary Unified Simulation Launch (`web_control_simulation.launch.py`, `NFR1.1`, `NFR2.1`)**:
   - Arguments: `gui` (`true`/`false`, default `true`), `rviz` (`true`/`false`, default `false`), `runtime_dir` (optional; auto-created `0700` dir when empty), `map_root` (optional; auto-created `0700` dir when empty), `hardware_config`, `web_host` (default `0.0.0.0`), `web_port` (default `8080`), `web_static_dir` (default installed `share/amr_bringup/web_static`).
   - Composes: `simulation_profiles.launch.py` (`startup_mode:='autonomous'`), `laptop_mapping.launch.py` (`with_slam:='true'`, `with_web_gateway:='false'`, `rviz:=<rviz>`), and `amr_web_gateway` (`--profile simulation --startup-mode autonomous`).
   - Enforces `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on all actions.
3. **Composable Profile Launches (`NFR1.2`, `NFR3.3`)**:
   - `simulation_profiles.launch.py`: adds optional `startup_mode` (`manual`/`autonomous`, default `manual` for legacy parity).
   - `laptop_mapping.launch.py`: adds optional `with_web_gateway` (default `false`), `web_host`, `web_port`, `web_static_dir`, and fixes `gui` string forwarding to `simulation_profiles.launch.py`.
   - `physical_mapping.launch.py`: adds optional `with_web_gateway` (default `false`), `web_host`, `web_port`, `web_static_dir` while preserving `entities[:3]` (`runtime_dir`, `map_root`, `physical_config`) and `entities[-1]` (`physical_mapping`) and never exposing `robot.psk` or `physical_config` to `amr_web_gateway`.
   - `mapping.launch.py`: remains completely untouched so `test_mapping_launch.py` stays green.
4. **Repository Runner (`.agents/skills/run-amr-project/scripts/run.sh`)**:
   - Supports `web` (rebuilds `web-control-ui/dist/`, syncs `web_static/`, runs `colcon build --symlink-install`, launches `web_control_simulation.launch.py`), plus preserves `launch` (`mapping.launch.py`) and `keyboard` (`teleop_twist_keyboard`) for full backward compatibility with `tests/test_run_skill.py`.
5. **Relocatable Release Archive (`scripts/release_archive.py`, `scripts/amr_release.py`, `NFR3.2`, `NFR4.1`)**:
   - Allowlists `amr_web_gateway`, `amr_bringup/web_control/*.py`, `share/amr_bringup/web_static/*`, and `web_control_simulation.launch.py`.
   - Includes `"web-control-ui"` in `RELEASE_INPUT_PATHS`.
   - Relocated `smoke_installed_ros()` verifies all 5 launch `--show-args` and an offline loopback HTTP `200` check on `/` + `/api/v1/health` with CSP `default-src 'self'`.
