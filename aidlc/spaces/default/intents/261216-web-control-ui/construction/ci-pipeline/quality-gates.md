# CI Quality Gates — `web-control-ui`

## Upstream Provenance

Enforces every quality target defined in `team.md`, `project.md`, `requirements.md` (`NFR1`–`NFR9`), `u1`–`u4` `code-summary.md`, `build-and-test-summary.md`, and `test-results.md`.

## Blocking Pre-Merge Gates (`push` / `pull_request`)

| Gate ID | CI Job | Check & Threshold | Failure Action | Verified Baseline (`test-results.md`) |
| --- | --- | --- | --- | --- |
| `QG-01` | `lint` | Shell LF endings, line-1 `#!/` shebang, `shellcheck scripts/*.sh` (`0` warnings/errors) | Block merge | `bash -n` + LF/shebang passed locally; `shellcheck` runs in CI `ubuntu-26.04` |
| `QG-02` | `lint` | Python `ruff check` & `ruff format --check` across `scripts`, `tests`, `ros2_ws/src/amr_bringup` (`ruff.toml`, `120` cols) | Block merge | AST + style verified locally; `ruff` runs in CI `ubuntu-26.04` |
| `QG-03` | `lint` | C++17 `clang-format --dry-run --Werror` across `ros2_ws/src/amr_simulation/{src,include,test}` & `firmware/esp32_robot_controller` | Block merge | Directory `.clang-format` conventions followed; `clang-format` runs in CI `ubuntu-26.04` |
| `QG-04` | `lint` & `quick` | `node web-control-ui/scripts/build.mjs` + `node web-control-ui/scripts/lint.mjs`: zero external URLs, zero inline scripts/styles, `STOP != EMERGENCY STOP`, bundle `<= 150 KiB`, `C-PKG-01` manifest | Block merge | **PASS** (`83,546` bytes, `20/20` files clean) |
| `QG-05` | `quick` | Root Python `scripts/` `unittest` (`tests/`) + `>= 90%` branch coverage (`--fail-under=90`) | Block merge | **PASS** (`40/40`, **`98%`** branch) |
| `QG-06` | `quick` | Frontend JS `web-control-ui/src/*.js` (`node web-control-ui/scripts/test.mjs`) + `>= 90%` line, branch, and function coverage *(Node.js DOM/Canvas double)* | Block merge | **PASS** (`26/26`, **`97.19%` line / `90.71%` branch / `96.58%` func**) |
| `QG-07` | `quick` | Firmware C++17 `firmware/esp32_robot_controller/core/*.hpp` (`u3_codec`, `u3_controller`, `u3_acquisition`, `u3_endpoint`) + `>= 90%` `gcov` line coverage | Block merge | **PASS** (`4/4`, **`97.60%`** line, `406/416`) |
| `QG-08` | `quick` | Simulation C++17 `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp` (`u4_amr_simulation`) + `>= 90%` `gcov` line coverage | Block merge | **PASS** (`1/1`, **`100.00%`** line, `56/56`) |
| `QG-09` | `quick` | ROS 2 `colcon build --symlink-install` + `colcon test` + `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`) across `amr_bringup` and `launch` | Block merge | **PASS** (`241 passed, 4 skipped`, **`92.83%`** branch; all 6 launch files `100.00%`) |
| `QG-10` | `quick` | Offline `amr_web_gateway` HTTP smoke (`/` `200 OK` + CSP `default-src 'self'` + `nosniff`, `/api/v1/health` `200 OK` + `no-store`, clean `SIGTERM` exit `0`; `unshare --net` when supported or `AMR_REQUIRE_UNSHARE=1`) | Block merge | **PASS** (`web-smoke.json` passed) |

## Blocking Release-Promotion Gates (`workflow_dispatch` on Protected `main`)

| Gate ID | CI Job | Check & Threshold | Failure Action |
| --- | --- | --- | --- |
| `QG-11` | `authorize` | Protected default branch `main` + strict `X.Y.Z` candidate version | Abort release |
| `QG-12` | `c4` | Live headless Gazebo conformance, manual profile switch, bumper & receiver-stop checks (`0` failures, `0` skips) | Withhold archive |
| `QG-13` | `c5` | Full `>= 7200 s` `unshare --user --map-root-user --net` offline live mapping acceptance | Withhold archive |
| `QG-14` | `c6` | Reproducible ESP-IDF `v6.1.1` firmware build (`CONFIG_AMR_MAX_DUTY=0`) + 2-hour C3 UDP loopback endurance (`C6.json` preserves `pending-physical-check` per `NFR9`) | Withhold archive |
| `QG-15` | `package` | `scripts/amr_release.py build` allowlist (`scripts/release_archive.py`), SHA-256 manifest, relocated offline `smoke_installed_ros` (including `web_control_simulation.launch.py --show-args` and offline `amr_web_gateway` HTTP/CSP probe), and immutable `release-evidence.json` | Withhold archive |

## Target Verification Matrix Closure (`T-CI-MERGE`)

- **`T-CI-MERGE`** ("Run the selected tests in CI before merge", owned by `ci-pipeline` per `build-and-test-summary.md`): **MET** — `.github/workflows/amr-release.yml` runs `lint` and `quick` (`bash scripts/amr_release_checks.sh quick`) on every `push` and `pull_request`, enforcing `QG-01` through `QG-10` with zero bypassed or weakened floors.

## Policy Boundaries

- Coverage floors (`>= 90%` across Python, JS, and C++) and offline CSP/security assertions are strictly non-negotiable and cannot be bypassed via `continue-on-error`.
- **Physical Hardware Commissioning Boundary (`NFR9`)**: All CI gates prove software and simulation conformance only; physical robot deployment and commissioning remain gated by manual operator bench and low-speed floor verification (`firmware/esp32_robot_controller/COMMISSIONING.md`).
