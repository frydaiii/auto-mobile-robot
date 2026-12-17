# CI/CD Pipeline — `u1-robot-runtime-bridges`

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Pipeline Stages & Gates

| Stage | Command / Job | Gate Criteria |
|---|---|---|
| 1. Lint & Format | `.github/workflows/amr-release.yml` (`lint`: `ruff check`, `ruff format --check`, `clang-format`, `shellcheck`) | Zero lint or formatting violations across `ros2_ws/src/amr_bringup` |
| 2. Unit & Integration Verification | `bash scripts/amr_release_checks.sh quick` (`tests/`, firmware host `CTest` including `u3_robot_fixture`, `colcon build` + `colcon test`, `coverage` branch report) | `100%` test pass and `>= 90%` Python branch coverage (`NFR6.1`) |
| 3. Release Qualification (`workflow_dispatch`) | `c4` (Gazebo sim conformance), `c5` (2-hour `unshare --net` mapping acceptance), `c6` (ESP-IDF build + C3 endurance) | All provider checks pass; physical commissioning stays `pending-physical-check` (`NFR9.1`) |
| 4. Relocatable Archive Assembly | `python3 -m scripts.amr_release build` (`scripts/release_archive.py`, updated in `U4`) | Explicit allowlist + SHA-256 manifest verification (`NFR5.1`) |

## Deployment, Rollback & Secrets Handling

1. **Deployment Strategy**: Local offline `colcon` workspace overlay or extracted relocatable release tarball on the operator laptop — zero cloud deployment or CI-driven robot actuation.
2. **Rollback**: Extract previous verified `amr-<version>.tar.gz` or `git revert` on `main`; `OccupancyGrid.origin_yaw = 0.0` default and dual C7 1.1/`C-IPC-01` + legacy/`C-IPC-02` wire envelopes guarantee backward compatibility with existing maps and CLI tools.
3. **Secrets Management**: `robot.psk` (`0600`) is provisioned manually on the operator laptop and never committed to Git, packaged in release tarballs, or exposed in CI logs (`NFR3.2`).
