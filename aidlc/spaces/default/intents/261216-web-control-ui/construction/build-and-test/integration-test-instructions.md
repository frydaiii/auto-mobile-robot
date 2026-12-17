# Integration Test Instructions — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Provenance

Derived under the **`Standard` Test Strategy** from `code-generation-plan.md`, `unit-test-instructions.md`, and `code-summary.md` across `u1-robot-runtime-bridges`, `u2-web-control-gateway`, `u3-web-control-ui`, and `u4-launch-and-packaging`, plus `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## Test Framework Setup & Configuration

- **Python ROS 2 & Cross-Unit IPC/Gateway Suite**: `pytest` + `coverage.py` (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`).
- **Root Packaging & Skill Runner Suite**: `unittest` + `coverage.py` (`--branch --source=scripts`, `--fail-under=90`).
- **Frontend UI Bundle & Protocol/Renderer Suite**: Node.js built-in test runner + V8 coverage (`node web-control-ui/scripts/test.mjs`, `>= 90%` line, branch, and function coverage across all `web-control-ui/src/*.js`). Runs in **Node.js with a minimal DOM/Canvas test double** (not a real browser engine).
- **C++17 Firmware & Simulation Core Suite**: GCC `--coverage` + `ctest` + `gcov -t --json-format` (`>= 90%` line coverage across `firmware/esp32_robot_controller/core/*.hpp` and `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`).

## Key Cross-Unit Integration Boundaries & Commands

### 1. `U1` <-> Native C++ Firmware Loopback (`C-IPC-01`, `C-IPC-02`, C3 UDP)

Exercises `LaptopMappingService` (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`), `SimulationProfile` (`operator.sock`), and `PhysicalRuntime` (`physical_operator.sock`) including live native C++ `u3_robot_fixture` UDP loopback (`DriveState::stopped`, `Fault::none` on release/lease expiry):

```bash
bash -c 'source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m pytest src/amr_bringup/test/test_u1_runtime_bridges.py src/amr_bringup/test/test_u3_physical_integration.py -v'
```

### 2. `U2` Gateway <-> Live `U1` AF_UNIX Sockets & Multi-Tab WebSocket Fan-Out (`C-UI-01`, `C-UI-02`, `C-RUN-01`)

Exercises real `WebControlGatewayServer` over loopback TCP (`127.0.0.1`) talking to live `U1` Unix sockets (`0700`, `SO_PEERCRED`), verifying RFC 6455 handshake/masking/fragmentation, `6`-tab fan-out (`5` read-only + `1` controller), stationary takeover, `Stop Mapping` -> `Switch to Manual` -> `drive_hold` -> `drive_stop` -> `Switch to Auto` -> `Resume`, `280 ms`/`180 ms` deadman cutoff, `3.0 s` stale-tab revocation, strict CSP/nosniff/no-store headers, and `> 64 KiB` / path-traversal rejection:

```bash
bash -c 'source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m pytest src/amr_bringup/test/test_u2_web_control_ipc.py src/amr_bringup/test/test_u2_web_control_projector.py src/amr_bringup/test/test_u2_web_control_coordinator.py src/amr_bringup/test/test_u2_web_control_server.py -v'
```

### 3. `U3` Frontend Protocol, Store, Camera, Deadman & DOM/Canvas Integration (`C-UI-01`, `C-UI-02`, `C-PKG-01`)

Exercises `protocol.js`, `store.js`, `camera.js`, `drive_controller.js`, `renderer.js`, and `app.js` together in Node.js (using a minimal DOM/Canvas/WebSocket test double) across `Known Map` / `Discovering Map` / `No Map Loaded`, `Pose Unavailable`, Auto-Follow + manual pan/zoom + `Re-center on Robot`, `Stop Mapping` -> `Switch to Manual` focus transfer, `Spacebar` `STOP`, XSS escaping, `/api/v1/snapshot` fallback, and reconnect resync:

```bash
node web-control-ui/scripts/build.mjs
node web-control-ui/scripts/lint.mjs
node web-control-ui/scripts/test.mjs
```

### 4. `U4` Launch Composition, Release Archive Parity & Offline HTTP Smoke (`C-PKG-01`, `C-RUN-01`)

Exercises `web_control_simulation.launch.py`, `simulation_profiles.launch.py`, `laptop_mapping.launch.py`, `physical_mapping.launch.py` (`robot.psk` isolation, `LOCALHOST`), `.agents/skills/run-amr-project/scripts/run.sh web`, `scripts/release_archive.py` allowlists, `scripts/amr_release.py` smoke checks, and the live offline `amr_web_gateway` HTTP `200`/CSP smoke probe:

```bash
bash -c 'source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:${PYTHONPATH:-}" python3 -m pytest src/amr_bringup/test/test_u4_web_control_launches.py -v'
python3 -m unittest discover -s tests -v
bash scripts/amr_release_checks.sh quick
```

## Expected Coverage Targets

| Codebase Scope | Required Floor | Enforcement Mechanism |
| --- | --- | --- |
| ROS 2 Python (`ros2_ws/src/amr_bringup/{amr_bringup,launch}`) | `>= 90%` branch | `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`) |
| Root Python (`scripts/*.py`) | `>= 90%` branch | `coverage report --fail-under=90` in `scripts/amr_release_checks.sh quick` |
| Frontend JS (`web-control-ui/src/*.js`) | `>= 90%` line, branch, function | `node web-control-ui/scripts/test.mjs` |
| Firmware C++17 (`firmware/esp32_robot_controller/core/*.hpp`) | `>= 90%` line | GCC `--coverage` + `gcov` gate in `scripts/amr_release_checks.sh quick` |
| Simulation C++17 (`ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`) | `>= 90%` line | GCC `--coverage` + `gcov` gate in `scripts/amr_release_checks.sh quick` |

## Test Data Management & Environment Setup

- All Unix sockets, map stores, and temporary archives use isolated `pytest` `tmp_path` or `tempfile.TemporaryDirectory()` with explicit `0o700` permissions; zero writes to shared `/tmp` state outside temporary test directories.
- All timing-sensitive deadman (`180 ms` physical / `280–300 ms` simulation), `500 ms` pose TTL, `2.0 s` mode-switch timeout, and `3.0 s` stale-tab revocation tests use deterministic injected monotonic clocks alongside live `asyncio` loopback runs.
- **Physical Hardware Commissioning Boundary (`NFR9`)**: All integration tests run locally on loopback and in simulation; passing integration tests proves software behavior only and never replaces supervised physical bench and low-speed floor commissioning.
