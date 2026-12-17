# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

- **Integration branch**: main
- **Changes reach main**: by direct push
- For solo work, we normally commit and push directly on `main` (including local squash-merges onto `main`). We use a short-lived branch, isolated worktree, or GitHub pull request when the owner asks for one, when implementation needs isolation, or when protected-branch rules require pull-request checks.
- GitHub Actions (`.github/workflows/amr-release.yml`) runs automated `lint` and `quick` verification on every `push` and `pull_request`, while numbered release qualification (`workflow_dispatch`) runs from protected `main`.

## Walking Skeleton

- We do not require a separate first integrated walking-skeleton bootstrap checkpoint. We plan, build, and verify work through normal risk-ordered feature increments (`Wave 1` unified simulation/physical host & web gateway foundation -> `Wave 2` live map & status visibility -> `Wave 3` stationary mode switch & deadman manual driving).
- Every increment must pass real boundary and end-to-end verification under the active test strategy; existing simulation and CLI behavior is a foundation rather than proof of new integrated web-control outcomes.

## Testing Posture

- **Methodology**: tdd
- **Methodology evidence**: Affirmed by the project owner in `practices-discovery-questions.md` (`Q6`) and confirmed in the consolidated summary checkpoint (`ad319b95...`), carrying forward the team's established fail-first TDD practice.
- **Ordering**: Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.
- We enforce at least `90%` automated test coverage across the entire codebase — not only Python code — including Python (`ros2_ws/.coveragerc` with `branch = True` and `fail_under = 90`, plus root `scripts/`), frontend JavaScript/TypeScript `web-control-ui` modules, and C++ components (`amr_simulation` and `firmware/esp32_robot_controller/core`).
- Automated CI verification runs in `.github/workflows/amr-release.yml` via `scripts/amr_release_checks.sh`:
  - `quick` (on every `push` and `pull_request`): root `unittest` discovery (`tests/`), Linux host C++17 `CTest` suites (`u3_codec`, `u3_controller`, `u3_acquisition`), `colcon build` + `colcon test` (`pytest` across `ros2_ws/src/amr_bringup/test/`), frontend `web-control-ui` unit/state and host-gateway integration suites, and `>= 90%` codebase coverage enforcement.
  - `c4`, `c5`, and `c6` (on release `workflow_dispatch`): live headless Gazebo simulation conformance (`C4`), 2-hour network-isolated (`unshare --net`) live mapping acceptance (`C5`), and ESP-IDF `v6.1.1` firmware build + 2-hour C3 UDP loopback endurance (`C6`).

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

- We automatically build, qualify, and verify versioned, relocatable release archives (`amr-<version>.tar.gz`) paired with `release-evidence.json` through `.github/workflows/amr-release.yml` (`workflow_dispatch` on protected `main`) and `python3 -m scripts.amr_release {build|verify}` (`scripts/release_archive.py`, `scripts/release_evidence.py`, `docs/release-packaging.md`).
- Release archives enforce an explicit file and SHA-256 manifest allowlist in `scripts/release_archive.py` (`_allowed()`, `ROS_COMMANDS`, `REQUIRED_PAYLOADS`). All `web-control-ui` offline static assets and launch/gateway entry points are bundled into the relocatable archive allowlist and checked by offline release smoke tests (`smoke_installed_ros`).
- Delivery targets 100% local, offline operation on the external Ubuntu 26.04 LTS operator laptop (`ROS 2 Lyrical`, `Gazebo Sim 10`) and the ESP32-S3 physical robot over a dedicated private Wi-Fi LAN — zero cloud deployment, zero external CDN or runtime internet fetches, and zero automatic hardware actuation from CI (`sdkconfig.defaults` ships `CONFIG_AMR_MAX_DUTY=0` and unset pins by default).
- Installation, ROS and web launch, USB serial bench verification (`scripts/hw_verify.py` + `bench_diag.ino`), ESP32-S3 flashing, NVS/PSK credential provisioning, and floor commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`) remain operator-controlled.
- Software and simulation qualification (`CommissioningRecord` `software-fixture`) never establish physical hardware readiness (`pending-physical-check`). No physical bumpers are installed on the assembled 2WD robot; simulated bumper behavior and simulation gate settings remain unchanged.

## Code Style

- Automated formatting and lint checks run in `.github/workflows/amr-release.yml` (`lint` job) and block promotion on failure:
  - **Python**: `ruff check` and `ruff format --check` across `scripts`, `tests`, and `ros2_ws/src/amr_bringup`, configured in `ruff.toml` (`line-length = 120`, `target-version = "py312"`, `select = ["E", "F", "W"]`, `quote-style = "preserve"`, space indentation, LF line endings).
  - **C++17**: `clang-format --dry-run --Werror` across `ros2_ws/src/amr_simulation/src` and `firmware/esp32_robot_controller`, governed by directory-scoped configurations — root `.clang-format` (LLVM base, 4-space indent, 110-column limit, attached braces for `firmware/`) and `ros2_ws/src/amr_simulation/.clang-format` (LLVM base, 2-space indent, 100-column limit, Allman braces for `amr_simulation/`).
  - **Shell**: `shellcheck scripts/*.sh`, `#!` line-1 shebang verification, and LF line-ending enforcement (`*.sh text eol=lf` in `.gitattributes`).
  - **Frontend (`web-control-ui`)**: Idiomatic `camelCase` JavaScript/TypeScript and offline-bundled CSS/assets enforced by automated JS/TS/CSS linting and formatting in the CI `lint` job whenever a frontend JS/TS toolchain is added.
- We preserve strict separation between ROS/transport-independent pure domain helpers (frozen dataclasses with fail-closed `__post_init__` checks and injected monotonic clocks) and thin ROS 2 / Unix `SOCK_SEQPACKET` (`SO_PEERCRED`, `0700` runtime dirs) / C3 UDP / local web-gateway adapters, alongside atomic temp-file + `fsync` + `os.replace` persistence and `0600` credential file permissions.
## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->
