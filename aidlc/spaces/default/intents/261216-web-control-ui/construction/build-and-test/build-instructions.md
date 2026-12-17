# Build Instructions — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Provenance

Derived from the per-unit `code-generation-plan.md`, `unit-test-instructions.md`, and `code-summary.md` outputs across `u1-robot-runtime-bridges`, `u2-web-control-gateway`, `u3-web-control-ui`, and `u4-launch-and-packaging`, alongside the approved `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md` specifications.

## Prerequisites & Dependency Installation

- **Operating System**: Ubuntu 26.04 LTS (`x86_64`) with ROS 2 Lyrical (`/opt/ros/lyrical/setup.bash`).
- **Toolchain (100% Offline After Apt Setup, `\$0` Cloud Budget)**:
  - Python `3.14` (`python3`, `pytest`, `coverage`, `colcon`) — zero external PyPI runtime dependencies for `amr_web_gateway` (Python stdlib `asyncio` HTTP/1.1 + RFC 6455 WebSocket server).
  - Node.js `>= 24.0.0` (verified on `v26.15.0`) — zero npm runtime or dev dependencies (`web-control-ui/package.json` uses Node built-ins only).
  - C++17 toolchain (`cmake`, `g++`, `ctest`, `gcov`) for `firmware/esp32_robot_controller/host` and `ros2_ws/src/amr_simulation`.
  - Optional CI-only static tools (installed in `.github/workflows/amr-release.yml` Ubuntu 26.04 runner): `ruff`, `shellcheck`, `clang-format`.
- **Workspace bootstrap (one-time on fresh Ubuntu 26.04 host)**:
  ```bash
  bash scripts/amr_release_checks.sh install-ros
  ```

## Environment Setup

- **Network Plane Isolation (`C-01`, `C-03`, `C-04`)**:
  - Keep `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on all ROS 2 launch and test runs so DDS traffic never leaks over Wi-Fi LAN.
  - Runtime Unix sockets (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) live inside owner-only `0700` directories validated with `SO_PEERCRED` (`uid == os.getuid()`).
  - Physical robot C3 credentials (`robot.psk`) remain isolated inside the physical host adapter and are never mounted into or read by `amr_web_gateway` or `web-control-ui`.
- **Source ROS 2 environment before workspace builds**:
  ```bash
  source /opt/ros/lyrical/setup.bash
  export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
  ```

## Build Commands

### 1. Frontend Offline Static Bundle (`U3` -> `U4` Staging, `C-PKG-01`)

```bash
node web-control-ui/scripts/build.mjs
node web-control-ui/scripts/lint.mjs
cp web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json} ros2_ws/src/amr_bringup/web_static/
```

Verifies zero external `http://`/`https://` URLs, zero inline scripts/styles/data URIs, `STOP != EMERGENCY STOP`, `node --check`, bundle size `<= 150 KiB`, and deterministic `asset-manifest.json`.

### 2. C++17 Host Suites (`firmware/esp32_robot_controller/host` & `ros2_ws/src/amr_simulation/test`)

```bash
cmake -S firmware/esp32_robot_controller/host -B ros2_ws/build/amr-release/host-firmware-cov \
  -DCMAKE_CXX_FLAGS="--coverage -O0 -g"
cmake --build ros2_ws/build/amr-release/host-firmware-cov

cmake -S ros2_ws/src/amr_simulation/test -B ros2_ws/build/amr-release/amr-sim-cov \
  -DCMAKE_CXX_FLAGS="--coverage -O0 -g"
cmake --build ros2_ws/build/amr-release/amr-sim-cov
```

### 3. ROS 2 Workspace Build (`amr_bringup`, `amr_simulation`, `amr_hardware_bridge`, `amr_navigation`)

```bash
source /opt/ros/lyrical/setup.bash
cd ros2_ws
colcon build --symlink-install
```

Installs the `amr_web_gateway` console entry point, `amr_bringup/web_control/*.py`, `share/amr_bringup/web_static/*`, `web_control_simulation.launch.py`, and Gazebo `amr_simulation` plugins.

### 4. Unified Authoritative Build & Verification Command

```bash
bash scripts/amr_release_checks.sh quick
```

Executes all builds, unit/integration suites, whole-codebase `>= 90%` coverage gates (Python `scripts/`, JS `web-control-ui/`, C++ `firmware/` + `amr_simulation/`, ROS 2 Python `ros2_ws/`), and the offline `amr_web_gateway` HTTP smoke check in one reproducible offline command.

### 5. Offline Release Archive Packaging (`U4`)

```bash
bash scripts/amr_release_checks.sh build-release-ros
```

Builds and validates the allowlisted release bundle (`scripts/release_archive.py`), ensuring `amr_web_gateway`, `web_control/*.py`, `share/amr_bringup/web_static/*`, and `web_control_simulation.launch.py` pass relocated offline smoke verification.

## Build Verification Steps

1. Confirm `web-control-ui/dist/asset-manifest.json` matches `ros2_ws/src/amr_bringup/web_static/asset-manifest.json` and total bundle size is `<= 150 KiB`.
2. Confirm `ros2 launch amr_bringup web_control_simulation.launch.py --show-args` exits `0`.
3. Confirm `amr_web_gateway --static-dir ros2_ws/install/amr_bringup/share/amr_bringup/web_static --host 127.0.0.1 --port <free-port>` serves `HTTP 200` on `/` (with `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`) and `/api/v1/health` (with `Cache-Control: no-store`), and exits `0` on `SIGTERM`.
4. Confirm `.agents/skills/run-amr-project/scripts/run.sh web` starts the unified simulation + Web Control UI workflow on Ubuntu 26.04 LTS.

## Infrastructure-as-Code Static Checks

This repository uses zero cloud IaC (`\$0` cloud budget, 100% local Ubuntu 26.04 + ESP32-S3 LAN deployment). Equivalent local build/workflow static validation checks are:
- `.github/workflows/amr-release.yml` valid YAML structure and pinned actions/Ubuntu 26.04 ROS 2 container.
- `node web-control-ui/scripts/lint.mjs` (syntax, CSP/XSS/offline/STOP static assertions across `20` frontend files).
- `bash -n scripts/amr_release_checks.sh` and `bash -n .agents/skills/run-amr-project/scripts/run.sh`.

## Troubleshooting Common Build Issues

- **`colcon build --symlink-install` static 404**: `amr_web_gateway` resolves static files via `asset-manifest.json` (`_load_static_allowlist`) so symlinked `web_static/` assets serve `200 OK` without weakening path-traversal rejection. If `asset-manifest.json` is missing, rerun `node web-control-ui/scripts/build.mjs` and copy `dist/*` to `ros2_ws/src/amr_bringup/web_static/`.
- **`unshare --user --map-root-user --net` permission denied on local kernel**: `scripts/amr_release_checks.sh quick` auto-detects unprivileged user-namespace support and falls back to loopback-only offline smoke locally while enforcing mandatory `unshare --net` when `AMR_REQUIRE_UNSHARE=1` or in `c5`.
- **Missing ROS 2 overlay in shell**: Always run `source /opt/ros/lyrical/setup.bash` before invoking `colcon`, `pytest`, or `ros2 launch`.
- **Port `8080` already bound**: Pass `--port <free-port>` (or `web_port:=<free-port>` in ROS launch); `amr_web_gateway` fails fast with exit code `3` and an explicit port-conflict diagnostic.
