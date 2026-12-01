# CI Pipeline Questions

These questions cover the remaining open CI Pipeline decisions that were deferred from team practices (`team.md`) or surfaced by the Release Packaging review and Build and Test results. Already-decided items — GitHub Actions as the CI platform, `main` as the integration branch, the 90% branch-aware Python coverage floor (`ros2_ws/.coveragerc`), and run-scoped GitHub Actions release artifacts with operator-controlled install/flashing — are retained without re-asking.

## Q1. [Developer] Automated linting and formatting checks in CI

Team code-style practices deferred tool selection to the CI Pipeline stage, and `.github/workflows/amr-release.yml` currently has no lint, formatting, or shell-script LF line-ending job. Which automated style checks should the routine CI job run?

A. Add a blocking lint job running Ruff (Python lint and format check), ShellCheck, and an LF line-ending check for shell scripts (`scripts/*.sh`)
B. Add a blocking lint job running Ruff, ShellCheck, an LF line-ending check, and `clang-format --dry-run --Werror` on C++ sources (`ros2_ws/src/amr_simulation/src/`, `firmware/esp32_robot_controller/`)
C. Add Ruff, ShellCheck, and an LF line-ending check as a non-blocking (advisory) job first so existing files can be cleaned up incrementally
D. Defer automated formatting and lint tools out of this workflow and keep only the existing build, test, and coverage gates
X. Other (please specify)

[Answer]: B

## Q2. [Release Engineer] Qualification runner isolation for C5 and C6 on the public repository

The Release Packaging code review (finding R-04) flagged that `.github/workflows/amr-release.yml` runs the two-hour C5 integrated-mapping and C6 firmware/transport qualification jobs on a repository-level self-hosted runner (`runs-on: [self-hosted, linux, x64, amr-qualification]`). Because `frydaiii/auto-mobile-robot` is a public user-owned GitHub repository, GitHub organization runner groups are unavailable and environments alone do not isolate a persistent self-hosted runner from untrusted workflows. How should CI enforce qualification runner isolation?

A. Move release qualification to a private repository or a GitHub Organization with a workflow-restricted runner group (keep the self-hosted `amr-qualification` boundary and record the repository/organization prerequisite)
B. Require an ephemeral, single-job isolated self-hosted runner provisioned per trusted `workflow_dispatch` on protected `main` (never a persistent repository-level runner on the public repository)
C. Run C5 and C6 on clean GitHub-hosted Ubuntu runners (installing ROS 2 Lyrical and ESP-IDF v6.1.1 per job) so no self-hosted runner is exposed on the public repository, while recording target-laptop hardware timing separately
D. Keep the current self-hosted `amr-qualification` workflow definition unchanged for now and document the public-repository isolation gap as a blocking pre-production gate before registering any runner
X. Other (please specify)

[Answer]: A

## Q3. [Release Engineer] Hosted runner environment for Ubuntu 26.04 and ROS 2 Lyrical

`.github/workflows/amr-release.yml` currently sets `runs-on: ubuntu-26.04` for the hosted routine (`quick`), authorization (`authorize`), live simulation (`c4`), and archive (`package`) jobs, which depends on GitHub Actions providing a native `ubuntu-26.04` hosted runner label. How should hosted jobs target Ubuntu 26.04 and ROS 2 Lyrical?

A. Keep `runs-on: ubuntu-26.04` directly for hosted jobs
B. Run hosted jobs on `runs-on: ubuntu-latest` inside an `ubuntu:26.04` container so ROS 2 Lyrical installs cleanly regardless of GitHub's native Ubuntu 26.04 runner availability
C. Keep `runs-on: ubuntu-26.04` in the workflow and document a local `ubuntu:26.04` container parity command for local validation
X. Other (please specify)

[Answer]: A
