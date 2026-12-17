# CI Pipeline Clarifying Questions — `web-control-ui`

All four CI pipeline decisions were previously affirmed by the project owner during `practices-discovery` (`team.md`, `project.md`) and carried forward through `infrastructure-design` (`cicd-pipeline.md`) and `u4-launch-and-packaging`. No new blocking questions remain for this stage.

## Q1: CI Tool in Use
- **Status**: Pre-affirmed (`team.md` §Way of Working & §Testing Posture)
- **Answer**: **GitHub Actions** (`.github/workflows/amr-release.yml`) on `ubuntu-26.04` runners (plus self-hosted `amr-qualification` runners for long-running `c5`/`c6` release qualification).

## Q2: Branch & Trigger Strategy
- **Status**: Pre-affirmed (`team.md` §Way of Working)
- **Answer**: **Trunk-based `main`** (solo direct push to `main`, optional short-lived branches/PRs when requested). `lint` and `quick` run automatically on every `push` and `pull_request`; release qualification (`authorize` -> `c4`, `c5`, `c6` -> `package`) runs via `workflow_dispatch` from protected `main`.

## Q3: Quality Gates Required Before Merge / Promotion
- **Status**: Pre-affirmed (`team.md` §Testing Posture & §Code Style, `project.md` §Mandated, `build-and-test-summary.md`)
- **Answer**:
  1. `lint`: LF/shebang check, `shellcheck scripts/*.sh`, `ruff check` & `ruff format --check` (`scripts`, `tests`, `ros2_ws/src/amr_bringup`), `clang-format --dry-run --Werror` (`amr_simulation/{src,include,test}` + `firmware/esp32_robot_controller`), and `web-control-ui` offline build (`<= 150 KiB`) + `lint.mjs`.
  2. `quick`: `bash scripts/amr_release_checks.sh quick` enforcing `>= 90%` automated coverage across **all codebase layers** (root Python `scripts/` `>= 90%` branch, frontend `web-control-ui/src/*.js` `>= 90%` line/branch/func, C++17 `firmware/esp32_robot_controller/core/*.hpp` `>= 90%` line, C++17 `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp` `>= 90%` line, and ROS 2 Python `ros2_ws/src/amr_bringup/{amr_bringup,launch}` `>= 90%` branch) plus live offline `amr_web_gateway` HTTP `200`/CSP smoke verification.
  3. Release promotion (`workflow_dispatch`): `c4` (live headless Gazebo conformance), `c5` (2-hour `unshare --net` live mapping), `c6` (ESP-IDF `v6.1.1` firmware build + 2-hour C3 UDP loopback endurance), and `package` (`python3 -m scripts.amr_release build` with SHA-256 allowlist & offline smoke).

## Q4: Artifact Repositories
- **Status**: Pre-affirmed (`team.md` §Deployment, `requirements.md` `NFR7`, `\$0` cloud budget)
- **Answer**: **GitHub Actions Artifacts** (`reports-quick-*`, `c4-*`, `c5-*`, `c6-*`, and verified `amr-<version>.tar.gz` + `release-evidence.json` candidate bundles). Zero external cloud registries (no AWS ECR, CodeArtifact, or S3) and zero runtime external CDN fetches (`project.md` §Forbidden).
