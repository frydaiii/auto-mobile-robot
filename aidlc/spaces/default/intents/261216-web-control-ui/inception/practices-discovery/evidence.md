# Practices Discovery Evidence

## 1. Sources Inspected

### Active-Space Memory & Workflow Context
- `aidlc/spaces/default/intents/261216-web-control-ui/aidlc-state.md` — Brownfield project, `feature` scope, `Standard` depth, `Standard` test strategy, `Collaborators: off`, HEAD commit `d883526873f21a17f111989a6ed1efe5bb16923e`.
- `aidlc/spaces/default/memory/team.md` — Prior affirmed baseline from an earlier pre-CI phase of the repository.
- `aidlc/spaces/default/memory/project.md` — Empty template sections prior to this stage's affirmation.
- `aidlc/spaces/default/memory/org.md` — Framework defaults and English conversation-language mandate.

### Consumed Reverse Engineering Artifacts (`consumes[]`)
- `aidlc/spaces/default/codekb/auto-mobile-robot/code-structure.md` (`code-structure`) — Package/file classification across `ros2_ws/src/{amr_bringup,amr_description,amr_simulation}`, `firmware/esp32_robot_controller/{core,main,host,bench_diag}`, `scripts/`, `.agents/skills/run-amr-project/`, and `tests/`, plus pure-domain/thin-adapter and `0700`/`0600` hygiene patterns.
- `aidlc/spaces/default/codekb/auto-mobile-robot/technology-stack.md` (`technology-stack`) — Ubuntu 26.04 LTS, Python 3.12+/3.14, C++17, ROS 2 Lyrical, Gazebo Sim 10, SLAM Toolbox, Nav2 `NavfnPlanner`, ESP-IDF `v6.1.1`, OpenSSL, `colcon`, `cmake`/`ctest`, `pytest`/`unittest`/`coverage.py`, `ruff`, `clang-format`, `shellcheck`, and GitHub Actions.
- `aidlc/spaces/default/codekb/auto-mobile-robot/dependencies.md` (`dependencies`) — Internal cross-package couplings (`amr_bringup` <-> `amr_description`, `amr_simulation`, shared C3 v1 UDP wire contract with `firmware/esp32_robot_controller/core`, `scripts/release_archive.py` allowlist) and external build/CI dependencies.
- `aidlc/spaces/default/codekb/auto-mobile-robot/code-quality-assessment.md` (`code-quality-assessment`) — 24 ROS `pytest` suites, 5 root test modules, 3 host C++17 `CTest` binaries, `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`), CI supply-chain hygiene, dual `.clang-format` files, and `scripts/release_archive.py` packaging constraints.
- `aidlc/spaces/default/codekb/auto-mobile-robot/architecture.md` (`architecture`) — Profile-decoupled ROS 2 + Gazebo + ESP32-S3 C3 UDP architecture (`C1`–`C7`), UID-checked `AF_UNIX` `SOCK_SEQPACKET` sockets, steady-clock safety leases, disabled-by-default firmware builds (`CONFIG_AMR_MAX_DUTY=0`), and `LOCALHOST` DDS isolation on physical hardware.
- `aidlc/spaces/default/codekb/auto-mobile-robot/business-overview.md` (`business-overview`) — Solo-operator indoor AMR simulation, 100 m² multi-session SLAM mapping, authenticated physical robot operation, and relocatable offline release bundles.

### Direct Git & CI/Tooling Configuration Evidence
- **Git history (`git log`)**: Active branch `main` at `d883526873f21a17f111989a6ed1efe5bb16923e`; recent commits (`d883526`, `754cc8a`, `ffaa99b`, `02f2a10`, `1974139`, `aeb8096`, `85fe617`) confirm direct trunk commits on `main`, with historical PR merges (`#1`, `#2`) during early Stage 1 setup.
- **CI workflow (`.github/workflows/amr-release.yml`, `scripts/amr_release_checks.sh`)**: Runs `lint` (`shellcheck`, LF/shebang check, `ruff check`, `ruff format --check`, `clang-format --dry-run --Werror`) and `quick` (root `unittest`, host C++ `CTest`, `colcon build`/`test` `pytest`, `coverage.py`) on `push` and `pull_request`, plus `authorize`, `c4`, self-hosted `c5`/`c6`, and `package` (`python3 -m scripts.amr_release build`) on `workflow_dispatch`.
- **Style & Coverage Configs**: `ruff.toml` (`line-length = 120`, `py312`, `E/F/W`, `quote-style = "preserve"`), root `.clang-format` (4-space, 110-col), `ros2_ws/src/amr_simulation/.clang-format` (2-space, 100-col, Allman braces), `.gitattributes` (`*.sh text eol=lf`), and `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`).

---

## 2. Re-Run Delta Reconciled Against Prior `memory/team.md`

Three sections in `aidlc/spaces/default/memory/team.md` dated from before commit `85fe617` and contained pre-CI statements ("planned CI work", "package format and release mechanism will be defined in later delivery and CI work", "found no application formatter/linter configuration or CI style job"). All three sections were refreshed in `team-practices.md` to reflect the active CI jobs, linters, and `amr-<version>.tar.gz` + `release-evidence.json` release pipeline.

---

## 3. Confirmed Interview Decisions (`practices-discovery-questions.md`)

All six interview decisions were answered by the project owner and confirmed at the Consolidated Summary Confirmation checkpoint (`ad319b95bad359d917dbf7a763a7023f6ac6a67b629556bc546c225be875306e`):

| Question | Confirmed Choice | Effect on `team-practices.md` & `discovered-rules.md` |
| --- | --- | --- |
| **Q1 (Way of Working)** | `A` | Keeps `- **Integration branch**: main` and `- **Changes reach main**: by direct push`, allowing short-lived branches/PRs when isolation or protected-branch checks require them. |
| **Q2 (Deployment)** | `A` | Updates `Deployment` to reflect `amr-<version>.tar.gz` + `release-evidence.json` packaging and mandates bundling `web-control-ui` offline static assets and entry points into `scripts/release_archive.py`'s allowlist. |
| **Q3 (Walking Skeleton)** | `A` | Retains no separate walking-skeleton bootstrap checkpoint; work builds and verifies in normal risk-ordered feature increments across Waves 1–3. |
| **Q4 (Code Style)** | `A` | Records live `ruff`, dual `clang-format`, and `shellcheck`/LF CI gates, and requires automated JS/TS/CSS linting and formatting in CI whenever a frontend JS/TS toolchain is introduced. |
| **Q5 (Hard Rules)** | `A` (+ `Q6` whole-codebase coverage rule) | Populates `discovered-rules.md` with two `ALWAYS` rules (`>= 90%` whole-codebase test coverage; keeping `scripts/release_archive.py` allowlists & offline smoke checks in sync) and two `NEVER` rules (no runtime CDN/cloud/internet assets; never treating software/simulation passes as physical hardware readiness). |
| **Q6 (Testing Posture)** | `X` (`A` + `>= 90%` coverage across the entire codebase, not just Python) | Keeps `- **Methodology**: tdd` fail-first ordering, records CI `quick` and `c4`–`c6` verification, requires frontend + host-gateway tests in `quick`, and expands the `>= 90%` coverage floor to the entire codebase (Python, frontend JS/TS, and C++ components). |

---

## 4. Remaining Downstream Tooling Selections (No Open Practice Ambiguities)

- **Specific frontend JS/TS test/coverage runner & linter/formatter**: Deferred to Inception Domain Design and Construction Infrastructure/CI Pipeline stages once the `web-control-ui` frontend package structure is selected; whichever tools are chosen must enforce the affirmed `>= 90%` coverage floor and CI `lint` gate.
- **C++ & root `scripts/` coverage instrumentation in CI**: Today `ros2_ws/.coveragerc` measures `src/amr_bringup/amr_bringup` and `src/amr_bringup/launch` (`>= 90%` branch coverage), while `scripts/` and C++ targets (`amr_simulation`, `firmware/esp32_robot_controller/host`) run tests without an automated `gcov`/`llvm-cov` or root-scripts `fail_under = 90` gate in `amr_release_checks.sh quick`. Construction / CI Pipeline work must wire whole-codebase `>= 90%` coverage verification so CI enforces the affirmed rule across every language tier.
