# CI Pipeline Configuration

## Overview

The continuous integration and release-qualification pipeline is defined in [`.github/workflows/amr-release.yml`](../../../../../../../.github/workflows/amr-release.yml) and backed by [`scripts/amr_release_checks.sh`](../../../../../../../scripts/amr_release_checks.sh), [`scripts/amr_release.py`](../../../../../../../scripts/amr_release.py), [`scripts/release_evidence.py`](../../../../../../../scripts/release_evidence.py), and [`scripts/release_archive.py`](../../../../../../../scripts/release_archive.py).

This configuration implements the team's affirmed practices (`main` integration branch, TDD with a 90% branch-aware Python coverage floor, versioned single-archive release bundles, and operator-controlled install/launch/flashing/commissioning) and the owner's CI Pipeline decisions in [ci-pipeline-questions.md](ci-pipeline-questions.md):

- **Q1 (B):** Blocking `lint` job running Ruff (`ruff check` and `ruff format --check`), ShellCheck, shell LF/shebang checks, and `clang-format --dry-run --Werror` on C++ sources, configured by [`ruff.toml`](../../../../../../../ruff.toml), [`.clang-format`](../../../../../../../.clang-format), and [`ros2_ws/src/amr_simulation/.clang-format`](../../../../../../../ros2_ws/src/amr_simulation/.clang-format).
- **Q2 (A):** Self-hosted `amr-qualification` runner boundary retained for `c5` and `c6`, gated by moving release qualification to a private repository or a GitHub Organization with a workflow-restricted runner group before registering any persistent qualification runner (resolving U4 review finding R-04).
- **Q3 (A):** Hosted jobs (`lint`, `quick`, `authorize`, `c4`, `package`) run directly on `ubuntu-26.04` targeting ROS 2 Lyrical.

## Pipeline Topology

```mermaid
flowchart LR
    trigger["push / pull_request / workflow_dispatch"] --> lint["lint (ubuntu-26.04)"]
    trigger --> quick["quick (ubuntu-26.04)"]
    trigger --> auth["authorize (workflow_dispatch on protected main)"]
    lint --> c4["c4 simulation (ubuntu-26.04)"]
    quick --> c4
    auth --> c4
    lint --> c5["c5 offline 2h mapping (self-hosted amr-qualification)"]
    quick --> c5
    auth --> c5
    lint --> c6["c6 ESP-IDF v6.1.1 + 2h transport (self-hosted amr-qualification)"]
    quick --> c6
    auth --> c6
    c4 --> pkg["package (ubuntu-26.04)"]
    c5 --> pkg
    c6 --> pkg
```

Text fallback: `lint` and `quick` run on every push, pull request, and manual dispatch; `authorize` runs on `workflow_dispatch` to enforce protected `main` and SemVer version input; `c4`, `c5`, and `c6` run in parallel only after `lint`, `quick`, and `authorize` succeed; `package` assembles, verifies, smoke-tests, and uploads the versioned archive and `release-evidence.json` only after `c4`, `c5`, and `c6` succeed.

## Jobs and Runners

| Job | Triggers | Runner | Timeout | Responsibilities | Uploaded Artifacts |
| --- | --- | --- | --- | --- | --- |
| `lint` | `push`, `pull_request`, `workflow_dispatch` | `ubuntu-26.04` | 15 min | LF line-ending and shebang check on `scripts/*.sh`, `shellcheck scripts/*.sh`, `ruff check` + `ruff format --check` on Python sources, `clang-format --dry-run --Werror` on `ros2_ws/src/amr_simulation/src` and `firmware/esp32_robot_controller` | None (fails fast on any violation) |
| `quick` | `push`, `pull_request`, `workflow_dispatch` | `ubuntu-26.04` | 45 min | Installs ROS 2 Lyrical (`install-ros`), runs `scripts/amr_release_checks.sh quick` (34 repository unittests, 3/3 native host CMake/CTest groups, 3 ROS packages via `colcon build`/`colcon test`, and `coverage.py` branch-aware report enforcing `ros2_ws/.coveragerc` 90% floor) | `reports-quick-<attempt>` (always uploaded) |
| `authorize` | `workflow_dispatch` | `ubuntu-26.04` | 5 min | Verifies `GITHUB_REF == refs/heads/<default_branch>`, `GITHUB_REF_PROTECTED == true`, and strict SemVer `major.minor.patch` candidate version | None |
| `c4` | `workflow_dispatch` (needs `lint`, `quick`, `authorize`) | `ubuntu-26.04` | 45 min | Builds ROS workspace and runs `scripts/amr_release_checks.sh c4` (17 conformance, 3 live profile/manual, 2 bumper/receiver-stop checks with `AMR_U1_LIVE=1` and software rendering) | `reports-c4-<attempt>` (always), `c4-<attempt>` (`C4.json`) |
| `c5` | `workflow_dispatch` (needs `lint`, `quick`, `authorize`) | `[self-hosted, linux, x64, amr-qualification]` in `amr-release-qualification` environment | 165 min (step 150 min) | Runs `scripts/amr_release_checks.sh c5` (native host CTest, ROS build, coverage, and offline `unshare --user --map-root-user --net` 7,200 s 100 m² live mapping acceptance) | `reports-c5-<attempt>` (always), `c5-<attempt>` (`C5.json`) |
| `c6` | `workflow_dispatch` (needs `lint`, `quick`, `authorize`) | `[self-hosted, linux, x64, amr-qualification]` in `amr-release-qualification` environment | 165 min (step 150 min) | Runs `scripts/amr_release_checks.sh c6` (native host CTest, ROS build, ESP-IDF v6.1.1 ESP32-S3 firmware build, physical profile tests, and 7,200 s transport endurance fixture) | `reports-c6-<attempt>` (always), `c6-<attempt>` (`C6.json` + 3 firmware `.bin` files) |
| `package` | `workflow_dispatch` (needs `c4`, `c5`, `c6`) | `ubuntu-26.04` | 45 min | Authenticates `C4`–`C6` artifacts and job conclusions against GitHub Actions API, rebuilds non-symlink ROS install from clean `git archive HEAD`, verifies firmware SHA-256 bindings, packages single versioned `.tar.gz`, verifies archive + clean extraction ROS entry-point smoke test | `amr-<version>-run-<id>-attempt-<attempt>` (`.tar.gz` + `release-evidence.json`) |

## Branch Strategy and Permissions

- **Integration branch:** `main` (per `team.md`). Solo work commits on `main` or uses short-lived branches when isolation is needed.
- **Routine CI (`push` / `pull_request`):** Runs `lint` and `quick` with read-only `contents: read` and `persist-credentials: false`.
- **Release qualification (`workflow_dispatch`):** Restricted to protected `main` (`authorize` job) and requires `lint` + `quick` + `authorize` before any qualification job (`c4`, `c5`, `c6`) starts. `package` adds `actions: read` only to verify provider job conclusions and artifact SHA-256 digests through the GitHub Actions API.
- **Qualification runner isolation prerequisite (R-04 / Q2 A):** Before registering any self-hosted `amr-qualification` runner, move release qualification to a private repository or a GitHub Organization repository and bind the `amr-qualification` runner to a runner group restricted exclusively to `.github/workflows/amr-release.yml` on protected `main`, alongside the `amr-release-qualification` deployment environment. Update `REPOSITORY` in [`scripts/release_evidence.py`](../../../../../../../scripts/release_evidence.py) to match the target repository slug when migrating.

## Artifact Management and Rollback

- **Artifact repository:** GitHub Actions run-scoped workflow artifacts (no external cloud registry, ECR, or S3 bucket). Each qualifying run publishes one `amr-<version>-run-<id>-attempt-<attempt>` artifact containing `amr-<version>.tar.gz` and `release-evidence.json`, plus diagnostic report artifacts (`reports-quick`, `reports-c4`, `reports-c5`, `reports-c6`) retained even on failure.
- **Provenance and offline verification:** Operators download both files from the qualifying run and verify locally via `python3 -m scripts.amr_release verify <archive> <release-evidence.json>`.
- **Rollback:** Failed candidates never publish or overwrite prior release artifacts. Operators roll back by stopping the running ROS profile, retaining the map store, and switching to the prior verified versioned extraction directory and matching firmware binaries per [`docs/release-packaging.md`](../../../../../../../docs/release-packaging.md).
- **No automatic hardware deployment:** CI holds no robot Wi-Fi/NVS keys and never installs, launches, flashes, or arms physical hardware.

## Local Tooling and Verification Notes

- Verified locally in this stage: `.github/workflows/amr-release.yml` YAML structure (`lint`, `quick`, `authorize`, `c4`, `c5`, `c6`, `package`), shell LF line-ending and line-1 shebang validation on `scripts/amr_release_checks.sh`, `bash -n scripts/amr_release_checks.sh`, and `python3 -m unittest discover -s tests` (34 passed).
- `ruff`, `shellcheck`, and `clang-format` are not installed on this local host; their first execution runs in the hosted `lint` job (or locally after installing them) and may require an initial formatting pass before the first protected-branch release candidate.

## Sources

- [CI Pipeline questions](ci-pipeline-questions.md)
- [Build and Test summary](../build-and-test/build-and-test-summary.md) and [test results](../build-and-test/test-results.md)
- [U1 code summary](../u1-simulation-adapters/code-generation/code-summary.md)
- [U2 code summary](../u2-laptop-mapping/code-generation/code-summary.md)
- [U3 code summary](../u3-robot-integration/code-generation/code-summary.md)
- [U4 code summary](../u4-release-packaging/code-generation/code-summary.md)
- [U4 infrastructure CI design](../u4-release-packaging/infrastructure-design/cicd-pipeline.md) and [U4 code review 02](../u4-release-packaging/code-generation/reviews/review-02.md)
