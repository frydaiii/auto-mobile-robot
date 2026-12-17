# CI Pipeline Configuration — `web-control-ui`

## Upstream Provenance

Derived from `u1`–`u4` `code-summary.md`, `build-and-test-summary.md`, `test-results.md`, `u4` `cicd-pipeline.md`, `team.md`, and `project.md`. Authoritative executable workflow files live at `.github/workflows/amr-release.yml` and `scripts/amr_release_checks.sh`.

## Pipeline Architecture

```mermaid
flowchart LR
    Trigger["push / pull_request"] --> Lint["lint (ubuntu-26.04, 15m)"]
    Trigger --> Quick["quick (ubuntu-26.04, 45m)"]
    Dispatch["workflow_dispatch (protected main)"] --> Authorize["authorize (5m)"]
    Lint --> C4["c4: Gazebo conformance"]
    Quick --> C4
    Authorize --> C4
    Lint --> C5["c5: 2h unshare --net mapping"]
    Quick --> C5
    Authorize --> C5
    Lint --> C6["c6: ESP-IDF v6.1.1 + 2h C3 loopback"]
    Quick --> C6
    Authorize --> C6
    C4 --> Package["package: amr-<ver>.tar.gz + evidence"]
    C5 --> Package
    C6 --> Package
```
<!-- Text fallback: push and pull_request trigger lint (ubuntu-26.04, 15m) and quick (ubuntu-26.04, 45m) in parallel. workflow_dispatch on protected main additionally triggers authorize, then c4, c5, and c6 in parallel once lint, quick, and authorize pass, and finally package once c4, c5, and c6 all pass. -->

## Triggers, Permissions & Runner Topology

- **Workflow File**: `.github/workflows/amr-release.yml`
- **Triggers**:
  - `pull_request` and `push`: runs `lint` and `quick` (satisfies `T-CI-MERGE` — runs all selected tests and whole-codebase `>= 90%` coverage gates before merge).
  - `workflow_dispatch` (with `version` semver input): requires protected default branch (`main`) in `authorize`, then runs `c4`, `c5`, `c6`, and `package`.
- **Least-Privilege Permissions**: Top-level `permissions: { contents: read }`; `package` adds `actions: read` solely to fetch same-run qualification artifacts (`scripts/release_evidence.py`). `actions/checkout` is pinned by full commit SHA with `persist-credentials: false`; `actions/upload-artifact` is pinned by full commit SHA.
- **Runners**:
  - `lint`, `quick`, `authorize`, `c4`, `package`: GitHub-hosted `ubuntu-26.04` (with `ROS 2 Lyrical`, `nodejs`, `cmake`, `g++`, `pytest`, `coverage` installed via pinned SHA-256 `ros2-apt-source` in `scripts/amr_release_checks.sh install-ros`).
  - `c5`, `c6`: `[self-hosted, linux, x64, amr-qualification]` scoped to the `amr-release-qualification` GitHub Environment.

## Job-by-Job Specification

| Job | Timeout | Exact Executed Commands | Artifacts Uploaded |
| --- | --- | --- | --- |
| `lint` | `15 min` | LF/shebang check (`scripts/*.sh`), `shellcheck scripts/*.sh`, `ruff check` & `ruff format --check` (`scripts`, `tests`, `ros2_ws/src/amr_bringup`), `clang-format --dry-run --Werror` (`ros2_ws/src/amr_simulation/{src,include,test}` + `firmware/esp32_robot_controller`), `node web-control-ui/scripts/build.mjs`, `node web-control-ui/scripts/lint.mjs` | None (fast fail-closed status) |
| `quick` | `45 min` | `bash scripts/amr_release_checks.sh install-ros` then `bash scripts/amr_release_checks.sh quick` (runs `repo_tests`, `web_ui_tests`, `build_host`, `cpp_coverage`, `colcon build --symlink-install`, `colcon test`, ROS 2 `coverage`, `web_offline_smoke`) | `reports-quick-<attempt>` (`repository-tests.json`, `scripts-coverage.json`, `firmware-host.xml`, `cpp-coverage.json`, `colcon-pytest.xml`, `coverage-pytest.xml`, `coverage.json`, `web-smoke.json`, `status.json`) |
| `authorize` | `5 min` | Asserts `GITHUB_REF == refs/heads/<default_branch>`, `GITHUB_REF_PROTECTED == true`, and strict semver `X.Y.Z` | None |
| `c4` | `45 min` | `bash scripts/amr_release_checks.sh c4` (live headless Gazebo conformance + manual/bumper/receiver-stop checks) | `reports-c4-<attempt>`, `c4-<attempt>` (`C4.json`) |
| `c5` | `165 min` | `bash scripts/amr_release_checks.sh c5` (2-hour `unshare --user --map-root-user --net` live mapping acceptance) | `reports-c5-<attempt>`, `c5-<attempt>` (`C5.json`) |
| `c6` | `165 min` | `bash scripts/amr_release_checks.sh c6` (ESP-IDF `v6.1.1` firmware build with `CONFIG_AMR_MAX_DUTY=0` + 2-hour C3 UDP loopback endurance) | `reports-c6-<attempt>`, `c6-<attempt>` (`C6.json` + firmware binaries) |
| `package` | `45 min` | `python3 -m scripts.amr_release build --output "$RUNNER_TEMP/amr-release" --version "$CANDIDATE_VERSION"` (builds clean non-symlinked ROS + staged `web-control-ui` assets, verifies SHA-256 allowlist in `scripts/release_archive.py`, runs relocated offline `smoke_installed_ros`) | `amr-<version>-run-<id>-attempt-<attempt>` (`amr-<version>.tar.gz`, `amr-<version>.tar.gz.sha256`, `release-evidence.json`) |

## Build & Local Verification Alignment

- **Build-and-Test Parity**: The `quick` CI job runs the exact authoritative command verified in `build-and-test-summary.md` and `test-results.md` (`bash scripts/amr_release_checks.sh quick`).
- **Static Workflow Verification**: Verified `.github/workflows/amr-release.yml` parses cleanly as valid YAML with all 7 jobs intact, and confirmed `bash -n`, LF line endings, and `#!/` shebangs pass across `scripts/*.sh` and `.agents/skills/run-amr-project/scripts/run.sh`.
- **Offline & Safety Guarantees**: `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` is forced in `scripts/amr_release_checks.sh`; `web-control-ui` builds and tests with zero internet access (`0` npm dependencies); CI never actuates physical hardware (`NFR9`).
