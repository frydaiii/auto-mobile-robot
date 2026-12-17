# Provisioned Environment Inventory — `web-control-ui`

## Upstream Provenance

Reconciled against `u1`–`u4` `infrastructure-specification.md`, `cd-config.md`, `deployment-strategy.md`, `team.md`, `project.md`, and `operation.md`.

## Cloud & FinOps Summary

- **Cloud Provider / AWS Resources**: **None (`\$0.00 / month`)** — 100% local, offline Ubuntu 26.04 LTS + ESP32-S3 LAN runtime (`C-02`, `C-03`, `NFR7`).
- **CI / Release Artifacts**: GitHub Actions (`ubuntu-26.04` runners + optional self-hosted `amr-qualification` runner for `c5`/`c6`) storing versioned `amr-<version>.tar.gz` + `release-evidence.json` within repository artifact retention.

## Local Operator Host Inventory (Live-Verified)

| Component | Verified Value / Path | Role |
| --- | --- | --- |
| Operating System | `Ubuntu 26.04.1 LTS` (`Linux 7.0.0-48-generic x86_64`) | Primary operator laptop & simulation host (`C-02`) |
| ROS 2 Distribution | `ROS 2 Lyrical` (`/opt/ros/lyrical/setup.bash`) | DDS (`LOCALHOST`), launch, `slam_toolbox`, `amr_bringup`, `amr_simulation` |
| Python Runtime | `Python 3.14.4` (stdlib `asyncio`, `pytest`, `coverage`) | `amr_web_gateway`, `LaptopMappingService`, `SimulationProfile`, `PhysicalRuntime` |
| Node.js Runtime | `Node.js v26.15.0` (`0` npm dependencies) | Offline `web-control-ui` builder, linter, and V8 coverage runner |
| C++17 Toolchain | `g++ 15.2.0` (`cmake`, `ctest`, `gcov`) | `firmware/esp32_robot_controller/host` & `ros2_ws/src/amr_simulation` |
| Local ROS 2 Overlay | `ros2_ws/install/` (`amr_description`, `amr_simulation`, `amr_bringup`) | Live symlink-installed packages with `amr_web_gateway` and `web_control_simulation.launch.py` |
| Staged Web Static Bundle | `ros2_ws/install/amr_bringup/share/amr_bringup/web_static/{index.html,styles.css,app.js,asset-manifest.json}` | Offline `83,546`-byte (`<= 150 KiB`) browser frontend served by `amr_web_gateway` |
| Versioned Release Prefix | `$HOME/amr/<version>/` (created per verified release archive) | Immutable side-by-side operator installation root (`cd-config.md`) |
| Persistent Operator State | External `--map-root` (`0700`), runtime IPC dir (`0700`), `robot.psk` (`0600`) | Kept strictly outside repo and outside `$HOME/amr/<version>/` |

## Network & Security Plane Inventory

| Plane | Binding / Endpoint | Security Controls |
| --- | --- | --- |
| Operator Web UI / WS | `0.0.0.0:8080` (configurable via `--host` / `--port` / `web_host` / `web_port`) | Strict `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on APIs, manifest-backed static allowlist, `<= 64 KiB` WS frame cap, zero external fetches |
| Host Local IPC | `0700` runtime dir: `laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock` | Owner-only `0700` dir enforcement + `SO_PEERCRED` (`uid == os.getuid()`), `<= 8 MiB` map cap, non-blocking `4`-peer cap |
| ROS 2 DDS Plane | `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` (`ROS_DOMAIN_ID=87` in checks) | Hard-isolated to loopback; never exposed to Wi-Fi LAN (`C-01`) |
| Physical Robot C3 Link | Private Wi-Fi LAN UDP `10.42.0.2:4210` | Authenticated with `0600` `robot.psk` inside physical host adapter only; unreachable from browser/web gateway (`C-04`); physical motion gated by operator commissioning (`NFR9`) |
