# CI Quality Gates

## Gate Summary

Every change and release candidate passes through explicit, fail-closed quality gates aligned with Build and Test's recorded verification commands and `ros2_ws/.coveragerc`. Weakening or bypassing a gate is prohibited.

| Gate | Job | Blocking Criteria | Command / Enforcement | Applies To |
| --- | --- | --- | --- | --- |
| G1: Shell hygiene | `lint` | Zero CRLF endings, valid line-1 shebang, zero ShellCheck errors/warnings | Python LF/shebang check + `shellcheck scripts/*.sh` | Push, PR, Release |
| G2: Python style & lint | `lint` | Zero Ruff lint errors and clean Ruff format check (`ruff.toml`) | `ruff check` and `ruff format --check` on `scripts`, `tests`, `ros2_ws/src/amr_bringup` | Push, PR, Release |
| G3: C++ formatting | `lint` | Zero `clang-format` diffs (`.clang-format` and `ros2_ws/src/amr_simulation/.clang-format`) | `clang-format --dry-run --Werror` on `ros2_ws/src/amr_simulation/src` and `firmware/esp32_robot_controller` | Push, PR, Release |
| G4: Repository & native unit tests | `quick` | 100% pass rate on repository unittests (34+) and native firmware host CTest (`u3_codec`, `u3_controller`, `u3_acquisition`) | `scripts/amr_release_checks.sh quick` (`repo_tests`, `build_host`) | Push, PR, Release |
| G5: ROS build & package tests | `quick` | Clean `colcon build` of `amr_description`, `amr_simulation`, `amr_bringup` and 0 `colcon test` failures | `scripts/amr_release_checks.sh quick` (`build_ros`, `colcon test --python-testing pytest`) | Push, PR, Release |
| G6: Branch-aware coverage floor | `quick`, `c5` | Application Python branch-aware coverage >= 90.0% on unchanged `ros2_ws/.coveragerc` (exceeds scope 80% line floor) | `python3 -m coverage run -m pytest src/amr_bringup/test` + `python3 -m coverage report` (current baseline: 93.14%) | Push, PR, Release |
| G7: Protected candidate authorization | `authorize` | `workflow_dispatch` on protected default branch (`main`) with strict SemVer `major.minor.patch` version | `authorize` job guard | Release |
| G8: C4 live simulation conformance | `c4` | 100% pass rate (zero failures, errors, or skips) across conformance, manual/profile, and bumper/receiver-stop suites | `scripts/amr_release_checks.sh c4` + `verify_required_result` | Release |
| G9: C5 offline 2-hour mapping qualification | `c5` | 100% pass rate inside `unshare --user --map-root-user --net`, elapsed >= 7,200 s, coverage >= 90%, isolated runner prerequisite (Q2 A) satisfied | `scripts/amr_release_checks.sh c5` + `verify_required_result` | Release |
| G10: C6 ESP32-S3 firmware & 2-hour transport | `c6` | Clean ESP-IDF v6.1.1 ESP32-S3 build (`amr_robot_controller.bin`, `bootloader.bin`, `partition-table.bin`, SHA-256), 100% pass on physical profile + 7,200 s transport endurance, 4 supervised physical checks recorded as `pending-physical-check` | `scripts/amr_release_checks.sh c6` + `verify_required_result` | Release |
| G11: Archive provenance & clean-extract smoke | `package` | Exact GitHub Actions run/attempt match, all required jobs (`quick`, `authorize`, `c4`, `c5`, `c6`) succeeded, artifact SHA-256 and firmware digest binding verified, non-symlink clean ROS build, archive verification, and clean-extraction ROS launch smoke checks pass | `python3 -m scripts.amr_release build --output ... --version ...` | Release |
| G12: Supervised physical commissioning | Operator (post-CI) | Four separately recorded physical checks (`local-wifi`, `sensor-timing`, `motor-drive`, `hardware-stopping`) performed by operator after flashing and local installation | [`firmware/esp32_robot_controller/COMMISSIONING.md`](../../../../../../../firmware/esp32_robot_controller/COMMISSIONING.md) & [`docs/release-packaging.md`](../../../../../../../docs/release-packaging.md) | Pre-robot operation |

## Mapping to Build and Test Targets

- **Project NFR6 / CI (Testing Contract scope floor):** Satisfied by G1–G6 running automatically on every `push` and `pull_request` to `main`, plus G7–G11 on release-candidate dispatch.
- **Project NFR6 / 90% coverage floor:** Enforced on every routine CI run (G6) using the unchanged `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`).
- **U4 runner isolation (R-04 / Q2 A):** Tracked as a mandatory pre-production infrastructure gate before registering any `amr-qualification` self-hosted runner (requires private repository or GitHub Organization with a workflow-restricted runner group).
- **Evidence retention on failure:** `quick`, `c4`, `c5`, and `c6` upload machine-readable reports (`status.json`, JUnit XML, `coverage.json`) under `if: always()`, while `package` withholds archive publication if any upstream gate fails.

## Known Pre-Release Gaps Carried from Build and Test

The following environment and operational items remain open after software construction and are enforced by the gates above rather than waived:

- **First hosted `lint` run (G1–G3):** Because `ruff`, `shellcheck`, and `clang-format` are not installed on the local development machine, the first hosted `lint` execution will verify formatting across existing Python, shell, and C++ files.
- **Qualification runner migration (G9–G10 / R-04):** Move release qualification to a private repository or GitHub Organization with a workflow-restricted runner group and update `REPOSITORY` in `scripts/release_evidence.py` before enabling the self-hosted `amr-qualification` runner.
- **Offline 2-hour C5 qualification (G9):** Requires a qualification host permitting unprivileged user/network namespaces (`unshare --user --map-root-user --net`) and a 7,200 s wall-clock run.
- **Supervised physical commissioning (G12):** Requires physical AMR hardware and remains intentionally separate from automated CI.

## Sources

- [CI Pipeline configuration](ci-config.md) and [CI Pipeline questions](ci-pipeline-questions.md)
- [Build and Test summary](../build-and-test/build-and-test-summary.md) and [test results](../build-and-test/test-results.md)
- [U1 code summary](../u1-simulation-adapters/code-generation/code-summary.md)
- [U2 code summary](../u2-laptop-mapping/code-generation/code-summary.md)
- [U3 code summary](../u3-robot-integration/code-generation/code-summary.md)
- [U4 code summary](../u4-release-packaging/code-generation/code-summary.md)
