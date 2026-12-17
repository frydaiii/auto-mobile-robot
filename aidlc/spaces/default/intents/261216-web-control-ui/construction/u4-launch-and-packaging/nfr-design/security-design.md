# Security & NFR Design — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `security-requirements.md` (`NFR1.1`–`NFR9.1`, consolidating `performance-requirements`, `scalability-requirements`, `reliability-requirements`, and `observability-requirements` for packaging), `tech-stack-decisions.md`, upstream runtime/gateway `functional-spec.md`, and `contract-summary.md` (`C-PKG-01`, `C-RUN-01`).

## Packaging & Launch Security Controls

### 1. Explicit Release Archive Allowlist (`NFR3.2`, `NFR4.1`)
- `scripts/release_archive.py` adds:
  - `ROS_COMMANDS`: `"amr_web_gateway"`
  - `REQUIRED_PAYLOADS`: `"ros/lib/amr_bringup/amr_web_gateway"`, `"ros/share/amr_bringup/web_static/index.html"`, `"ros/share/amr_bringup/web_static/asset-manifest.json"`
  - `_allowed()` regexes:
    - `ros/lib/python3\.[0-9]+/site-packages/amr_bringup/web_control/[A-Za-z0-9_]+\.py`
    - `ros/share/amr_bringup/web_static/[A-Za-z0-9_.-]+`
- Any file outside `_allowed()` (including `robot.psk`, `web-control-ui/src/`, `node_modules/`, or saved maps) is silently ignored during staging and hard-rejected during `verify_archive()`.

### 2. Offline Static Staging & Zero-Internet Verification (`NFR3.1`, `NFR8.1`)
- `scripts/amr_release_checks.sh` `build_release_ros()` archives both `ros2_ws/src` and `web-control-ui` from `HEAD`, runs `node web-control-ui/scripts/build.mjs`, copies `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` into `ros2_ws/src/amr_bringup/web_static/`, and runs `colcon build` so `share/amr_bringup/web_static/` is installed cleanly inside the relocatable overlay.
- `scripts/amr_release.py` (`RELEASE_INPUT_PATHS`) includes `"web-control-ui"`, and `smoke_installed_ros()` checks `web_control_simulation.launch.py --show-args` plus live offline HTTP `200` on `/` (verifying `Content-Security-Policy: default-src 'self'`) and `/api/v1/health` from the relocated `amr_web_gateway` executable.
- `scripts/amr_release_checks.sh quick` executes the offline gateway HTTP smoke check inside `unshare --user --map-root-user --net` whenever permitted by the kernel (mandatory on `AMR_REQUIRE_UNSHARE=1` and `c5`), falling back cleanly to `127.0.0.1`-only verification on restricted local kernels.

### 3. Launch Composition & Process Isolation (`NFR1.1`, `NFR1.2`, `NFR2.1`, `NFR3.3`)
- `web_control_simulation.launch.py`:
  - Auto-creates an owner-only `0700` `runtime_dir` and `map_root` under `/tmp` if omitted (or validates user-supplied absolute `0700` directories).
  - Launches `simulation_profiles.launch.py` (`startup_mode:='autonomous'`), `laptop_mapping.launch.py` (`with_slam:='true'`, `with_web_gateway:='false'`), and `amr_web_gateway` (`--profile simulation --startup-mode autonomous --host <web_host> --port <web_port> --runtime-dir <runtime_dir> --static-dir <web_static_dir>`).
  - Sets `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` on all launched nodes.
- `laptop_mapping.launch.py` & `physical_mapping.launch.py`:
  - Add opt-in `with_web_gateway` (default `'false'` so existing launch tests stay 100% green), `web_host` (default `'0.0.0.0'`), `web_port` (default `'8080'`), and `web_static_dir` (default installed `share/amr_bringup/web_static`).
  - On `physical_mapping.launch.py`, keep `entities[:3]` (`runtime_dir`, `map_root`, `physical_config`) and `entities[-1]` (`physical_mapping` node) unchanged, passing ONLY `--runtime-dir`, `--static-dir`, `--profile physical`, `--host`, `--port` to `amr_web_gateway` (never `robot.psk` or `physical_config`).

### 4. Whole-Codebase `>= 90%` Coverage & Lint Architecture (`NFR5.1`, `NFR5.2`, `NFR9.1`)
- `scripts/amr_release_checks.sh quick` enforces four distinct `>= 90%` gates:
  1. **Root Python `scripts/`**: `python3 -m coverage run --branch --source=scripts -m unittest discover -s tests` + `coverage report --fail-under=90` (covering `amr_release.py`, `hw_verify.py`, `release_archive.py`, `release_evidence.py`).
  2. **Frontend JS `web-control-ui/`**: `node web-control-ui/scripts/build.mjs`, `lint.mjs`, and `test.mjs` (`>= 90%` line, branch, function coverage).
  3. **C++17 (`firmware/esp32_robot_controller/core/*.hpp` + `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`)**: GCC `--coverage` + `ctest` (`u3_codec`, `u3_controller`, `u3_acquisition`, `u3_endpoint`, and `u4_amr_simulation`) + `gcov -t --json-format` aggregated line coverage `>= 90%`.
  4. **ROS 2 Python `ros2_ws/`**: `colcon build` + `colcon test` + `python3 -m coverage` (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`).
- `.github/workflows/amr-release.yml` (`lint` job) runs `node web-control-ui/scripts/build.mjs && node web-control-ui/scripts/lint.mjs` alongside `shellcheck`, `ruff`, and `clang-format --dry-run --Werror`.
- All updated docs (`README.md`, `docs/release-packaging.md`, `.agents/skills/run-amr-project/SKILL.md`) maintain `NFR9.1` physical commissioning boundaries.
