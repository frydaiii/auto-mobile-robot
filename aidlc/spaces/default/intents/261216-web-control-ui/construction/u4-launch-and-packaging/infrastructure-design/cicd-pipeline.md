# CI/CD Pipeline Design — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `security-design.md` (`NFR5.1`, `NFR5.2`, `NFR9.1`), `contract-summary.md`, `team.md`, and `project.md`.

## Automated CI Verification Gates (`.github/workflows/amr-release.yml` & `scripts/amr_release_checks.sh`)

### 1. `lint` Job (Every `push` & `pull_request`)
- Shell: LF line endings + line-1 shebang + `shellcheck scripts/*.sh`
- Python: `ruff check` + `ruff format --check` across `scripts`, `tests`, `ros2_ws/src/amr_bringup`
- C++17: `clang-format --dry-run --Werror` across `ros2_ws/src/amr_simulation/{src,include,test}` and `firmware/esp32_robot_controller`
- Frontend (`web-control-ui`): `node web-control-ui/scripts/build.mjs && node web-control-ui/scripts/lint.mjs`

### 2. `quick` Gate (`bash scripts/amr_release_checks.sh quick`, Every `push` & `pull_request`)
Enforces **`>= 90%` automated test coverage across the entire codebase**:
1. **Root Python `scripts/` (`>= 90%` branch coverage)**:
   - Runs `python3 -m coverage run --branch --source=scripts -m unittest discover -s tests` and `python3 -m coverage report --fail-under=90`.
2. **Frontend `web-control-ui/` (`>= 90%` line, branch, function coverage)**:
   - Runs `node web-control-ui/scripts/build.mjs`, `node web-control-ui/scripts/lint.mjs`, and `node web-control-ui/scripts/test.mjs` (enforcing `>= 90%` across all three metrics).
3. **C++17 (`>= 90%` line coverage across `firmware/esp32_robot_controller/core/*.hpp` and `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`)**:
   - Builds `firmware/esp32_robot_controller/host` (`u3_codec`, `u3_controller`, `u3_acquisition`, `u3_endpoint`) and `ros2_ws/src/amr_simulation/test` (`u4_amr_simulation`) with `--coverage -O0`, runs `ctest`, and verifies merged `gcov -t --json-format` line coverage `>= 90%`.
4. **ROS 2 `ros2_ws/` (`>= 90%` branch coverage)**:
   - Builds `ros2_ws/src`, runs `colcon test`, and runs `python3 -m coverage run -m pytest src/amr_bringup/test` (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`).
5. **Offline Web Gateway Smoke Check**:
   - Runs `amr_web_gateway` against staged `web_static/` inside `unshare --user --map-root-user --net` when supported by the kernel (mandatory under `AMR_REQUIRE_UNSHARE=1`), verifying HTTP `200` on `/` (with CSP `default-src 'self'`) and `/api/v1/health`.

### 3. Release Qualification & Packaging (`workflow_dispatch` on Protected `main`)
- `c4`, `c5` (strict `unshare --net`), `c6` (ESP-IDF `v6.1.1` firmware build with `pending-physical-check` preserved per `NFR9.1`), and `package` (`python3 -m scripts.amr_release build` staging `ros2_ws/src` + `web-control-ui` from `HEAD` and running `smoke_installed_ros()`).
