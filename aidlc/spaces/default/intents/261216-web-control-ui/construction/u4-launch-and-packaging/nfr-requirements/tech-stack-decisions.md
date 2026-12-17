# Tech Stack Decisions — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `technology-stack.md`, `contract-summary.md` (`C-PKG-01`, `C-RUN-01`), `team.md`, and `project.md`.

## Decisions

| Area | Decision | Rationale |
| --- | --- | --- |
| ROS 2 Launch Composition | Python ROS 2 `LaunchDescription` (`web_control_simulation.launch.py`, plus opt-in `with_web_gateway` on `laptop_mapping.launch.py` and `physical_mapping.launch.py`) | Matches existing `amr_bringup/launch/*.launch.py` conventions, keeps `mapping.launch.py` untouched for legacy tests, and allows deterministic `LaunchContext` unit testing without Gazebo. |
| Static Asset Staging (`C-PKG-01`) | Copy `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` -> `ros2_ws/src/amr_bringup/web_static/` installed to `share/amr_bringup/web_static` via `setup.py` `data_files` | Keeps `colcon build` and relocated `amr-<version>.tar.gz` completely self-contained and offline with zero runtime Node.js dependency. |
| Repository Runner (`.agents/skills/run-amr-project/scripts/run.sh`) | Preserve `launch` and `keyboard` modes while adding `web` mode (and optional `web-headless` / args forwarding) — keep `launch` backward-compatible with `tests/test_run_skill.py` or update `run.sh` + `SKILL.md` + `README.md` with clear primary `web` / `launch` workflow | Preserves existing `test_run_skill.py` expectations while offering a single-command web-control simulation launcher that rebuilds `web-control-ui`, stages `web_static/`, builds `ros2_ws`, and prints the clickable web URL. |
| Python Coverage (`scripts/` + `ros2_ws/`) | Standard `python3 -m coverage` (`branch = True`, `--fail-under=90`) on both `ros2_ws/` (`ros2_ws/.coveragerc`) and root `scripts/` (`tests/`) | Zero new dependencies; `python3-coverage` is already installed in `install_ros()` and locally. |
| Frontend JS Build, Lint & Coverage | Zero-dependency Node.js scripts (`web-control-ui/scripts/{build,lint,test}.mjs`) wired into `amr_release_checks.sh quick` and `.github/workflows/amr-release.yml` (`lint`) | Already built and verified in `U3` (`97.19%` line / `90.71%` branch / `96.58%` function coverage, `<= 84 KiB` bundle). |
| C++17 Host Coverage (`firmware/` + `amr_simulation`) | GCC `--coverage` + `gcov -t --json-format` aggregated per header/source in `scripts/amr_release_checks.sh quick` (`>= 90%` line coverage) | Uses existing `cmake`, `g++`, and `/usr/bin/gcov` with zero third-party packages (`lcov`/`gcovr` not required). |
| Pure C++ Helper Extraction (`amr_simulation`) | Extract pure non-Gazebo validation, wheel kinematics, actuator packet parsing, and scan formatting helpers into `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp` tested by a standalone host C++17 executable (`test_profile_core.cpp`) | Allows host-level unit testing and `gcov >= 90%` verification of `amr_simulation` logic without requiring a live Gazebo runtime during `quick`, while `bumper_state.cpp` and `mode_profile_system.cpp` remain thin Gazebo plugin adapters. |
| Offline Smoke Isolation | `unshare --user --map-root-user --net` when supported by host kernel (mandatory under `AMR_REQUIRE_UNSHARE=1` and `c5`), with explicit `127.0.0.1` loopback offline check fallback when host AppArmor restricts unprivileged userns | Guarantees zero-internet verification in CI qualification runners and smooth local developer execution on restricted Ubuntu 26.04 kernels. |
