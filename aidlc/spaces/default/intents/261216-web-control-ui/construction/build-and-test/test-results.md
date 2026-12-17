# Test Results — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Provenance

Executed against `build-instructions.md`, `integration-test-instructions.md`, and the deduplicated per-unit `unit-test-instructions.md`, `code-generation-plan.md`, and `code-summary.md` suites across `u1-robot-runtime-bridges`, `u2-web-control-gateway`, `u3-web-control-ui`, and `u4-launch-and-packaging`.

> **Browser Execution Disclosure**: All `web-control-ui` (`U3`) UI, Canvas, keyboard, focus, and accessibility tests ran in **Node.js (`v26.15.0`) with a minimal DOM/Canvas test double** (integration evidence). No real browser engine (such as Chromium via Playwright) was executed on this host.

---

## 1. Authoritative Full Project Build & Verification Run

- **Command**: `bash scripts/amr_release_checks.sh quick`
- **Exit Code**: `0` (Duration: `36 s`)
- **Build Status**: **PASS**
  - `web-control-ui`: `Built web-control-ui/dist (3 files, 83546 bytes)` (`<= 150 KiB`), `Lint passed (20 files checked)`
  - C++17 firmware host tests (`firmware/esp32_robot_controller/host`, GCC 15.2.0): compiled cleanly with and without `--coverage`
  - C++17 `amr_simulation` host tests (`ros2_ws/src/amr_simulation/test`, GCC 15.2.0): compiled cleanly with `--coverage`
  - ROS 2 workspace (`colcon build --symlink-install`): `3 packages finished [1.13s]` (`amr_description`, `amr_simulation`, `amr_bringup`)

### Aggregated Pass / Fail / Skip & Coverage Summary

| Suite / Codebase Layer | Command (via `amr_release_checks.sh quick`) | Passed | Failed | Skipped | Measured Coverage | Required Floor | Result |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| Root Python (`scripts/` + `tests/`) | `coverage` (`--branch --source=scripts`) + `unittest discover -s tests` | `40` | `0` | `0` | **`98%` branch** (`737` stmts, `312` branches) | `>= 90%` branch | **PASS** |
| Frontend JS (`web-control-ui/src/*.js`) *(Node.js DOM/Canvas double)* | `node web-control-ui/scripts/test.mjs` | `26` | `0` | `0` | **`97.19%` line / `90.71%` branch / `96.58%` func** | `>= 90%` line/branch/func | **PASS** |
| Firmware C++17 (`firmware/esp32_robot_controller/core/*.hpp`) | `ctest` (`u3_codec`, `u3_controller`, `u3_acquisition`, `u3_endpoint`) + `gcov` | `4` | `0` | `0` | **`97.60%` line** (`406/416`) | `>= 90%` line | **PASS** |
| Simulation C++17 (`ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`) | `ctest` (`u4_amr_simulation`) + `gcov` | `1` | `0` | `0` | **`100.00%` line** (`56/56`) | `>= 90%` line | **PASS** |
| ROS 2 Python (`ros2_ws/src/amr_bringup/{amr_bringup,launch}`) | `colcon test` + `pytest` + `ros2_ws/.coveragerc` (`branch = True`) | `241` | `0` | `4` | **`92.83%` branch** (`5996` stmts, `1896` branches) | `>= 90%` branch | **PASS** |
| Offline Web Gateway HTTP Smoke | `amr_web_gateway` loopback smoke (`/` HTTP `200` + CSP `default-src 'self'` + `nosniff`, `/api/v1/health` HTTP `200` + `no-store`, clean `SIGTERM`) | `1` | `0` | `0` | N/A | HTTP `200` + CSP + exit `0` | **PASS** |
| **Total Automated Checks** | — | **`313`** | **`0`** | **`4`** | **All layers `>= 90%`** | **`>= 90%` whole codebase** | **PASS** |

*(Note: The `4` skipped ROS 2 tests are pre-existing opt-in long-duration C4/C5/C6 live Gazebo/endurance harness tests guarded by release-qualification environment flags; `0` failures and `0` errors occurred across all `313` executed tests.)*

---

## 2. Deduplicated Per-Unit Scoped Coverage & Integration Runs

### `U1` (`u1-robot-runtime-bridges`) Scoped Suite
- **Command**: `source /opt/ros/lyrical/setup.bash && cd ros2_ws && source install/setup.bash && python3 -m coverage run -m pytest src/amr_bringup/test/{test_u1_runtime_bridges,test_simulation_mode_gate,test_simulation_profile,test_u2_laptop_mapping_models,test_u2_laptop_mapping_backend,test_u2_laptop_mapping_session,test_u2_laptop_mapping_profile,test_u3_physical_adapter,test_u3_physical_profile}.py -q`
- **Exit Code**: `0` (`125 passed, 2 skipped in 3.27s`)
- **Unit-Scoped Coverage (`--fail-under=90`)**: **`90.35%` branch** (`3032` stmts, `978` branches across all 8 modified `U1` modules).

### `U2` (`u2-web-control-gateway`) Scoped Suite
- **Command**: `source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m coverage run -m pytest src/amr_bringup/test/test_u2_web_control_{ipc,projector,coordinator,server}.py -q`
- **Exit Code**: `0` (`21 passed in 1.23s`)
- **Unit-Scoped Coverage (`--fail-under=90`)**: **`92.96%` branch** (`coordinator.py` `97.08%`, `ipc_clients.py` `93.10%`, `projector.py` `90.84%`, `server.py` `91.11%`).

### `U3` (`u3-web-control-ui`) Scoped Suite *(Node.js DOM/Canvas Double)*
- **Commands**: `node web-control-ui/scripts/build.mjs`, `node web-control-ui/scripts/lint.mjs`, `node web-control-ui/scripts/test.mjs` (executed once inside `amr_release_checks.sh quick`)
- **Exit Code**: `0` (`26 passed, 0 failed in 76.3 ms`)
- **Unit-Scoped Coverage**: **`97.19%` line / `90.71%` branch / `96.58%` function** (`app.js` `94.63%`, `camera.js` `96.32%`, `drive_controller.js` `98.17%`, `protocol.js` `96.71%`, `renderer.js` `96.91%`, `store.js` `100.00%`).
- **Node.js Canvas Rasterization Benchmark**: `400x400` grid rasterized in **`6.33 ms`** (within `<= 16 ms` budget inside Node.js double).

### `U4` (`u4-launch-and-packaging`) Scoped Launch Suite
- **Command**: `source /opt/ros/lyrical/setup.bash && cd ros2_ws && source install/setup.bash && python3 -m pytest src/amr_bringup/test/test_u4_web_control_launches.py -v`
- **Exit Code**: `0` (`4 passed in 0.40s`)
- **Launch File Coverage (from full ROS 2 coverage run)**: All 6 files under `ros2_ws/src/amr_bringup/launch/` achieved **`100.00%` branch coverage**.

---

## 3. Live Local Gateway Concurrency & Resource Overhead Probe (`NFR4`)

- **Command**: Started `python3 -m amr_bringup.web_control.server --host 127.0.0.1 --port <free> --profile simulation --runtime-dir <tmp-0700> --static-dir ros2_ws/src/amr_bringup/web_static` and connected **`6` concurrent RFC 6455 WebSocket clients** (`/ws/v1/session`) draining live `5 Hz` broadcasts for `2.0 s` while sampling `/proc/<pid>/status` (`VmRSS`) and `/proc/<pid>/stat` CPU ticks.
- **Exit Code**: `0`
- **Measured Output**: `clients=6 bytes_received=44934 rss_mib=26.70 cpu_core_pct=0.48%`
- **Thresholds**: `26.70 MiB <= 256 MiB` RSS (**PASS**), `0.48% <= 10.0%` of one CPU core (**PASS**).

---

## 4. Detailed Per-File Coverage Reports

### Root Python `scripts/` (`98%` Branch)
- `scripts/amr_release.py`: `99%`
- `scripts/hw_verify.py`: `97%`
- `scripts/release_archive.py`: `99%`
- `scripts/release_evidence.py`: `99%`

### C++17 Firmware Core (`97.60%` Line) & `amr_simulation` Core (`100.00%` Line)
- `firmware/esp32_robot_controller/core/acquisition.hpp`: `112/116` (`96.6%`)
- `firmware/esp32_robot_controller/core/codec.hpp`: `58/59` (`98.3%`)
- `firmware/esp32_robot_controller/core/controller.hpp`: `78/82` (`95.1%`)
- `firmware/esp32_robot_controller/core/endpoint.hpp`: `115/116` (`99.1%`)
- `firmware/esp32_robot_controller/core/handshake.hpp`: `36/36` (`100.0%`)
- `firmware/esp32_robot_controller/core/motor_protocol.hpp`: `7/7` (`100.0%`)
- `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`: `56/56` (`100.0%`)

### ROS 2 `amr_bringup` Key Feature & Launch Modules (`92.83%` Total Branch)
- `web_control/coordinator.py`: `97.08%`, `web_control/ipc_clients.py`: `93.10%`, `web_control/projector.py`: `90.84%`, `web_control/server.py`: `91.11%`
- `physical_mapping_node.py`: `97.52%`, `physical_robot_adapter.py`: `95.34%`, `simulation_mode_gate.py`: `93.45%`, `laptop_mapping_node.py`: `92.41%`, `laptop_mapping_session.py`: `90.66%`, `laptop_mapping_models.py`: `90.07%`
- `launch/{laptop_mapping,mapping,nav2_planner,physical_mapping,simulation_profiles,web_control_simulation}.launch.py`: **`100.00%`** each.

---

## 5. Failure Details & Safety Notes

- **Failures**: None (`0` failed, `0` errored across all executed suites).
- **Local `unshare --net` Note**: Unprivileged `unshare --user --map-root-user --net` is disabled on this local host kernel (`EPERM` writing `/proc/self/uid_map`), so `amr_release_checks.sh quick` automatically fell back to loopback-only offline smoke (`unshare_net=false`). Mandatory `unshare --net` enforcement remains enabled via `AMR_REQUIRE_UNSHARE=1` and in CI release qualification (`c5`).
- **Physical Commissioning Boundary (`NFR9`)**: Passing all automated unit, loopback, and offline smoke tests verifies software behavior only and does not substitute for supervised physical robot bench and low-speed floor commissioning.
