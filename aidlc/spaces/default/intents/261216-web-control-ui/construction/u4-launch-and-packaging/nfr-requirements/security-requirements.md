# Security & Non-Functional Requirements — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `requirements.md` (`NFR1`–`NFR9`), `contract-summary.md` (`C-PKG-01`, `C-RUN-01`), `unit-of-work.md`, upstream runtime/gateway `functional-spec.md` and `rules.md`, `team.md`, and `project.md`.

## Non-Functional Requirements Register

### `NFR1` — Real-Time Telemetry & Launch Readiness
- **`NFR1.1` (Unified Primary Simulation Launch Startup)**: The unified simulation launch (`web_control_simulation.launch.py`) composes Gazebo Sim, `SimulationProfile` (`startup_mode:='autonomous'`), `LaptopMappingService`, `slam_toolbox`, and `amr_web_gateway` serving staged `web-control-ui` offline assets (`share/amr_bringup/web_static/`), starting stationary in `autonomous` mode with `No Map Loaded` unless an explicit session is started.
- **`NFR1.2` (Legacy Launch Parity)**: Existing `mapping.launch.py`, `laptop_mapping.launch.py`, `simulation_profiles.launch.py`, and `physical_mapping.launch.py` remain backward-compatible; existing launch tests (`test_mapping_launch.py`, `test_u3_physical_profile.py`, `test_simulation_profile.py`) pass without regression.

### `NFR2` — Safety & Deadman Fail-Closed Integration
- **`NFR2.1` (Safe Default Startup & Localhost Isolation)**: All launches preserve `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` and `ROS_STATIC_PEERS=''` on the physical profile, start stationary in `autonomous` mode, and auto-provision an owner-only `0700` runtime directory when one is not explicitly supplied to `web_control_simulation.launch.py`.

### `NFR3` — Security, Offline Packaging & Secret Isolation
- **`NFR3.1` (Zero-Internet Offline Packaging & Verification)**: `build_release_ros()` archives `ros2_ws/src` and `web-control-ui`, compiles the offline bundle (`node web-control-ui/scripts/build.mjs`), stages `dist/*` into `ros2_ws/src/amr_bringup/web_static/`, and verifies offline HTTP `200` on `/` (with `Content-Security-Policy: default-src 'self'`) and `/api/v1/health` under `unshare --user --map-root-user --net` (or loopback-only fallback when the host kernel blocks unprivileged user namespaces, while keeping strict `unshare --net` mandatory on qualification runners).
- **`NFR3.2` (Explicit Release Archive Allowlist)**: `scripts/release_archive.py` allowlists ONLY the explicit new `amr_bringup/web_control/*.py` modules, `amr_web_gateway` command, `web_control_simulation.launch.py`, and `share/amr_bringup/web_static/{index.html,styles.css,app.js,asset-manifest.json}` payloads — never bundling `robot.psk`, `web-control-ui/src/`, `node_modules`, or private map data.
- **`NFR3.3` (Credential & C3 Isolation in Physical Launch)**: Wiring optional `amr_web_gateway` into `physical_mapping.launch.py` never passes `robot.psk`, C3 UDP keys, or `physical_config` to `amr_web_gateway`, restricting it strictly to the `0700` `runtime_dir` sockets and read-only `web_static` directory.

### `NFR4` — Reliability & Clean Launch Lifecycle
- **`NFR4.1` (Relocatable Installed Package Resolution)**: Packaged `amr_web_gateway` resolves its default `--static-dir` from the installed `amr_bringup` share directory (`share/amr_bringup/web_static`), and `smoke_installed_ros()` verifies relocated execution of `amr_web_gateway` and `--show-args` across all 5 launch files in an isolated extracted directory.

### `NFR5` — Maintainability & Whole-Codebase Quality Gate
- **`NFR5.1` (`>= 90%` Whole-Codebase Automated Test Coverage)**: `scripts/amr_release_checks.sh quick` enforces `>= 90%` automated coverage across ALL codebase languages:
  - Python ROS workspace (`ros2_ws/.coveragerc`: `branch = True`, `fail_under = 90` across `amr_bringup` + `launch/`).
  - Python repository scripts (`scripts/`: `branch = True`, `fail_under = 90` across `amr_release.py`, `hw_verify.py`, `release_archive.py`, `release_evidence.py`).
  - Frontend JavaScript (`web-control-ui/scripts/test.mjs`: `>= 90%` line, branch, and function coverage across `web-control-ui/src/*.js`).
  - C++17 (`firmware/esp32_robot_controller/core/*.hpp` via `u3_codec`, `u3_controller`, `u3_acquisition`, `u3_endpoint` and `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp` via host C++17 unit test with `gcov` line coverage `>= 90%`).
- **`NFR5.2` (CI Lint & Formatting Enforcement)**: `.github/workflows/amr-release.yml` (`lint` job) runs `node web-control-ui/scripts/build.mjs && node web-control-ui/scripts/lint.mjs` alongside `shellcheck`, `ruff`, and `clang-format --dry-run --Werror`.

### `NFR8` — Resource Budget & Zero Cloud Cost
- **`NFR8.1` (`\$0` Local Toolchain & Static Asset Size)**: Packaging uses only zero-cost local tools (ROS 2 `colcon`, Python stdlib, Node.js built-in scripts, CMake/GCC/gcov) and verifies the staged `web_static` bundle remains `<= 150 KiB` total.

### `NFR9` — Hardware/Software Commissioning Boundary
- **`NFR9.1` (Physical Evidence Separation)**: Updated runner scripts, `docs/release-packaging.md`, `README.md`, and `scripts/release_evidence.py` preserve the strict boundary that software/simulation qualification and offline web-UI smoke checks NEVER prove physical robot hardware commissioning readiness (`pending-physical-check`).

## Threat & Misconfiguration Mitigations

| Risk | Mitigation |
| --- | --- |
| Accidental bundling of `robot.psk`, tests, or raw frontend sources in release tarball | Strict regex allowlist in `scripts/release_archive.py` (`_allowed()`) + `test_archive_ignores_private_data_outside_explicit_payload_paths` |
| Stale `web_static/` assets drifting from `web-control-ui/src/` | `run.sh` and `build_release_ros()` rebuild `web-control-ui/dist/` and synchronize `ros2_ws/src/amr_bringup/web_static/` before `colcon build` |
| Unprivileged userns restriction breaking local developer `quick` runs while CI needs network isolation | `quick` runs offline HTTP smoke inside `unshare --user --map-root-user --net` whenever supported (mandatory when `AMR_REQUIRE_UNSHARE=1` and on `c5`), falling back cleanly to `127.0.0.1`-only verification locally |
| Untested scripts or C++ headers silently slipping below `90%` coverage | Explicit `>= 90%` coverage gates in `scripts/amr_release_checks.sh quick` for `scripts/`, `web-control-ui/`, `ros2_ws/`, `firmware/esp32_robot_controller/core/`, and `amr_simulation` |
