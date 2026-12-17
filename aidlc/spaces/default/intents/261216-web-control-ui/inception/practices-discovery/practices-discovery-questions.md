# Practices Discovery — Questions

These questions refresh our working practices in `aidlc/spaces/default/memory/team.md` and `aidlc/spaces/default/memory/project.md` against what now exists in the repository (`.github/workflows/amr-release.yml`, `ruff.toml`, `.clang-format`, `scripts/amr_release*.py`) and settle how `web-control-ui` fits into CI, testing, and offline release packaging.

## Q1. [Release Engineer] Integration branch and how changes reach `main`

Our current affirmed practice in `team.md` sets `main` as the integration branch and commits directly on `main` for solo work (using a short-lived branch only when requested or when work needs isolation). Meanwhile, `.github/workflows/amr-release.yml` runs `lint` and `quick` on every `push` and `pull_request`, and requires branch protection on `main` when dispatching a numbered release (`authorize` job). How should day-to-day changes reach `main`?

A. Keep `main` with direct pushes for routine solo work (including local squash-merges onto `main`), using short-lived branches or pull requests only when isolation or protected-branch checks require them (Recommended — matches current `team.md` and git history)
B. Switch to pull-request-only delivery into `main` so every change merges through a GitHub pull request after `lint` and `quick` pass
X. Other (please specify)

[Answer]: A

## Q2. [Release Engineer] Release packaging and offline Web Control UI bundling

`team.md` still says the release bundle format "will be defined in later delivery and CI work", whereas the repository now builds SHA-256-verified relocatable archives (`amr-<version>.tar.gz` + `release-evidence.json`) via `scripts/amr_release.py` and an explicit filename allowlist in `scripts/release_archive.py`. How should our deployment practice be updated for `web-control-ui`?

A. Update `Deployment` to reflect `amr-<version>.tar.gz` + `release-evidence.json` packaging and require bundling all `web-control-ui` offline static assets and launch/gateway entry points into `scripts/release_archive.py`'s allowlist, while keeping installation, ROS/web launch, firmware flashing, and physical commissioning operator-controlled and 100% offline (Recommended)
B. Update `Deployment` to reflect `amr-<version>.tar.gz` packaging for ROS and firmware only, leaving `web-control-ui` outside the release tarball for now
X. Other (please specify)

[Answer]: A

## Q3. [Developer] Build a thin end-to-end slice first?

Build a thin end-to-end slice first? A walking skeleton is a minimal version that runs the whole way through, built first to prove the pieces connect before the real features go in. Our current `team.md` declines a separate walking-skeleton checkpoint in favor of normal feature increments, and our approved scope sequences delivery across Wave 1 (unified simulation/physical host foundation + web gateway) -> Wave 2 (live map & status) -> Wave 3 (stationary mode switch & deadman manual driving).

A. No — keep our current practice: no separate walking-skeleton bootstrap checkpoint; build and verify through normal risk-ordered feature increments (Recommended — matches `team.md` and the approved 3-wave plan)
B. Yes — build and approve a minimal browser-to-host walking skeleton slice first before building the full units
X. Other (please specify)

[Answer]: A

## Q4. [Developer] Code style, linters, and frontend formatting checks

`team.md` still says "no application formatter/linter configuration or CI style job" exists, whereas `.github/workflows/amr-release.yml` (`lint` job) now enforces `ruff check` + `ruff format --check` (`ruff.toml`), `clang-format --dry-run --Werror` (root 4-space `.clang-format` for `firmware/` and 2-space `ros2_ws/src/amr_simulation/.clang-format` for Gazebo plugins), `shellcheck scripts/*.sh`, `#!` shebangs, and LF line endings. How should `Code Style` handle `web-control-ui` frontend code alongside those existing checks?

A. Update `Code Style` to record the active `ruff`, dual `clang-format`, and `shellcheck`/LF CI gates, and enforce automated JS/TS/CSS linting and formatting in the CI `lint` job whenever a frontend JS/TS toolchain is added (deferring exact tool choice — such as Biome or ESLint/Prettier — to design) (Recommended)
B. Update `Code Style` to record the active Python, C++, and Bash CI gates only, without adding a mandatory CI linter/formatter gate for frontend web files in v1
X. Other (please specify)

[Answer]: A

## Q5. [Developer] Durable project-level hard rules (`ALWAYS` / `NEVER`)

`aidlc/spaces/default/memory/project.md` currently has no stamped `ALWAYS` or `NEVER` rules under `## Mandated` and `## Forbidden`. Would you like to promote any standing hard rules across the whole `auto-mobile-robot` project, or keep `project.md` clean and let `team.md` + intent requirements carry them?

A. Promote three standing project guardrails into `project.md`: (1) `NEVER` load external CDN, cloud, or internet assets at runtime in robot or operator UI software; (2) `NEVER` treat software or simulation pass results as proof of physical robot hardware readiness; and (3) `ALWAYS` keep `scripts/release_archive.py` allowlists and offline smoke checks in sync when adding packaged runtime entry points or assets (Recommended)
B. Keep `project.md` `## Mandated` and `## Forbidden` empty (`None.`) and rely on `team.md` plus per-feature requirements
X. Other (please specify)

[Answer]: A

## Q6. [Quality Engineer] Testing methodology and frontend test verification

Our affirmed `Testing Posture` in `team.md` uses **TDD** (write a failing test first, implement enough behavior to pass it, then refactor while keeping tests green) and enforces the `>= 90%` Python branch-coverage floor in `ros2_ws/.coveragerc`, now run automatically in `scripts/amr_release_checks.sh quick` alongside root `unittest` and host C++17 `CTest`. How should `Testing Posture` cover `web-control-ui`?

A. Keep **TDD** fail-first ordering and the `>= 90%` Python branch-coverage floor, update `team.md` to record the active CI `quick` and `c4`–`c6` suites, and require automated frontend unit/state tests plus host-gateway integration tests in `quick` checks for `web-control-ui` (without imposing a separate numeric JS/TS coverage percentage in `team.md` before the UI framework is chosen) (Recommended)
B. Keep **TDD** and `>= 90%` Python branch coverage, and also mandate a `>= 80%` line-coverage floor on frontend JS/TS logic in `quick` checks
C. Use TDD for Python/ROS backend and gateway code only, and allow test-after verification (`custom` mixed cadence) for frontend UI view components
X. Other (please specify)

[Answer]: X — go with A for all; notice that i want 90% test coverage for all codebase, not just Python code

## Consolidated Summary Confirmation

- **Way of Working (`Q1: A`)**: Keep `main` as the integration branch with direct pushes for routine solo work (including local squash-merges onto `main`), using short-lived branches or pull requests when isolation or protected-branch release rules require them.
- **Deployment & Release Packaging (`Q2: A`)**: Update `Deployment` to reflect relocatable `amr-<version>.tar.gz` + `release-evidence.json` packaging (`scripts/amr_release.py`) and bundle all `web-control-ui` offline static assets and launch/gateway entry points into `scripts/release_archive.py`'s allowlist, while keeping installation, launch, firmware flashing, and physical commissioning operator-controlled and 100% offline.
- **Walking Skeleton (`Q3: A`)**: Keep no separate walking-skeleton bootstrap checkpoint; build and verify through normal risk-ordered feature increments across Waves 1–3.
- **Code Style & Linters (`Q4: A`)**: Update `Code Style` to record the active CI `lint` gates (`ruff`, dual `clang-format` configs, `shellcheck`, shebang, and LF checks) and enforce automated JS/TS/CSS linting and formatting in CI whenever a frontend JS/TS toolchain is added.
- **Project-Level Hard Rules (`Q5: A` + `Q6` whole-codebase coverage mandate)**: Promote standing `project.md` guardrails to (1) `NEVER` load external CDN, cloud, or internet assets at runtime; (2) `NEVER` treat software or simulation pass results as proof of physical robot hardware readiness; (3) `ALWAYS` keep `scripts/release_archive.py` allowlists and offline smoke checks in sync when adding packaged runtime entry points or assets; and (4) `ALWAYS` enforce `>= 90%` automated test coverage across the entire codebase (not just Python code).
- **Testing Posture (`Q6: X`)**: Keep **TDD** fail-first ordering, record the active CI `quick` and `c4`–`c6` verification suites, require automated frontend unit/state and host-gateway integration tests in `quick` checks, and enforce a **`>= 90%` test coverage floor across the entire codebase** (covering Python, frontend `web-control-ui` JS/TS code, and C++ components — not just Python code).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
