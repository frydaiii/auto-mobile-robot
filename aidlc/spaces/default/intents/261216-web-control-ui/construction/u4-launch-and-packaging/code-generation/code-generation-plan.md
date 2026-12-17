# Code Generation Plan — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `infrastructure-specification.md`, `monitoring-design.md`, `cicd-pipeline.md`, `security-design.md`, `contract-summary.md` (`C-PKG-01`, `C-RUN-01`), `unit-of-work.md`, `requirements.md`, `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, `accessibility-checklist.md`, `team.md`, and `project.md`.

## Ordered Implementation Steps (Fail-First TDD)

- [x] **Step 1 — Stage `U3` Offline Static Assets & ROS 2 Launch Composition (`C-PKG-01`, `C-RUN-01`, `NFR1.1`, `NFR1.2`, `NFR2.1`, `NFR3.3`)**
  - Copy compiled `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` into `ros2_ws/src/amr_bringup/web_static/` and install `('share/amr_bringup/web_static', glob('web_static/*'))` in `ros2_ws/src/amr_bringup/setup.py`.
  - Write fail-first launch tests in `ros2_ws/src/amr_bringup/test/test_u4_web_control_launches.py` covering `web_control_simulation.launch.py`, `simulation_profiles.launch.py` (`startup_mode`), `laptop_mapping.launch.py` (`with_web_gateway`), and `physical_mapping.launch.py` (`with_web_gateway` with `robot.psk` isolation and `LOCALHOST` discovery).
  - Create `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` and extend `simulation_profiles.launch.py`, `laptop_mapping.launch.py`, and `physical_mapping.launch.py` while keeping `mapping.launch.py` and all existing launch tests green.

- [x] **Step 2 — Repository Runner & Operator Documentation (`.agents/skills/run-amr-project/`, `README.md`, `docs/release-packaging.md`, `NFR9.1`)**
  - Add failing test for `run.sh web` mode in `tests/test_run_skill.py` (while keeping existing `launch` and `keyboard` regression tests green).
  - Update `.agents/skills/run-amr-project/scripts/run.sh`, `.agents/skills/run-amr-project/SKILL.md`, `README.md`, and `docs/release-packaging.md` to support `web` mode (building `web-control-ui/dist/`, syncing `web_static/`, running `colcon build`, and launching `web_control_simulation.launch.py`) while preserving `NFR9` hardware commissioning boundaries.

- [x] **Step 3 — Release Archive Allowlist, CLI Smoke Check & Root `scripts/` `>= 90%` Coverage (`NFR3.1`, `NFR3.2`, `NFR4.1`, `NFR5.1`)**
  - Add failing tests in `tests/test_release_archive.py`, `tests/test_release_cli.py`, `tests/test_release_evidence.py`, and new `tests/test_hw_verify.py` verifying `amr_web_gateway`, `amr_bringup/web_control/*.py`, `share/amr_bringup/web_static/*`, `web_control_simulation.launch.py`, and bringing root `scripts/` (`amr_release.py`, `hw_verify.py`, `release_archive.py`, `release_evidence.py`) to `>= 90%` branch coverage.
  - Update `scripts/release_archive.py` (`ROS_COMMANDS`, `REQUIRED_PAYLOADS`, `_allowed()`) and `scripts/amr_release.py` (`RELEASE_INPUT_PATHS`, `smoke_installed_ros()`).

- [x] **Step 4 — C++17 `>= 90%` Coverage (`firmware/esp32_robot_controller/core/*.hpp` & `ros2_ws/src/amr_simulation/`, `NFR5.1`)**
  - Add `firmware/esp32_robot_controller/host/test_endpoint.cpp` (`u3_endpoint` in `firmware/esp32_robot_controller/host/CMakeLists.txt`) exercising `RobotEndpoint` and `ServerHandshake` to bring all 6 headers in `firmware/esp32_robot_controller/core/` to `>= 90%` `gcov` line coverage.
  - Extract pure non-Gazebo helper logic from `bumper_state.cpp` and `mode_profile_system.cpp` into `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`, wire `bumper_state.cpp` / `mode_profile_system.cpp` to use it, and add host C++17 unit test `ros2_ws/src/amr_simulation/test/test_profile_core.cpp` + `CMakeLists.txt` achieving `>= 90%` `gcov` line coverage while matching directory `.clang-format` styles.

- [x] **Step 5 — Whole-Codebase `>= 90%` Gate & Offline Smoke Check in `scripts/amr_release_checks.sh` and `.github/workflows/amr-release.yml` (`NFR3.1`, `NFR5.1`, `NFR5.2`, `NFR8.1`)**
  - Update `scripts/amr_release_checks.sh`:
    - `build_release_ros()`: archive `ros2_ws/src` + `web-control-ui`, build `web-control-ui/dist/`, stage into `ros2_ws/src/amr_bringup/web_static/`.
    - `quick`: run (1) root `scripts/` branch coverage `>= 90%`, (2) frontend `web-control-ui` build + lint + `>= 90%` coverage tests, (3) C++17 firmware + `amr_simulation` `--coverage`/`gcov >= 90%` tests, (4) `colcon build` + `colcon test` + `ros2_ws` `>= 90%` branch coverage, and (5) offline `amr_web_gateway` HTTP `200` `/` + `/api/v1/health` + CSP `default-src 'self'` smoke check (inside `unshare --user --map-root-user --net` when supported by host kernel; mandatory under `AMR_REQUIRE_UNSHARE=1`).
  - Update `.github/workflows/amr-release.yml` (`lint` job) to install/use `nodejs` and run `node web-control-ui/scripts/build.mjs && node web-control-ui/scripts/lint.mjs`, and include `ros2_ws/src/amr_simulation/{include,test}` in `clang-format`.

- [x] **Step 6 — End-to-End Verification, `source-manifest.json`, `code-summary.md`, and `traceability.json`**
  - Run `bash scripts/amr_release_checks.sh quick` and confirm every single language coverage gate (`>= 90%` Python `ros2_ws/`, `>= 90%` Python `scripts/`, `>= 90%` JS `web-control-ui/`, `>= 90%` C++ `firmware/` + `amr_simulation/`) and offline smoke check passes with `exit 0`.

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.",
  "scope": "feature",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: Affirmed by the project owner in `practices-discovery-questions.md` (`Q6`) and confirmed in the consolidated summary checkpoint (`ad319b95...`), carrying forward the team's established fail-first TDD practice.\n- **Ordering**: Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.\n- We enforce at least `90%` automated test coverage across the entire codebase — not only Python code — including Python (`ros2_ws/.coveragerc` with `branch = True` and `fail_under = 90`, plus root `scripts/`), frontend JavaScript/TypeScript `web-control-ui` modules, and C++ components (`amr_simulation` and `firmware/esp32_robot_controller/core`).\n- Automated CI verification runs in `.github/workflows/amr-release.yml` via `scripts/amr_release_checks.sh`:\n  - `quick` (on every `push` and `pull_request`): root `unittest` discovery (`tests/`), Linux host C++17 `CTest` suites (`u3_codec`, `u3_controller`, `u3_acquisition`), `colcon build` + `colcon test` (`pytest` across `ros2_ws/src/amr_bringup/test/`), frontend `web-control-ui` unit/state and host-gateway integration suites, and `>= 90%` codebase coverage enforcement.\n  - `c4`, `c5`, and `c6` (on release `workflow_dispatch`): live headless Gazebo simulation conformance (`C4`), 2-hour network-isolated (`unshare --net`) live mapping acceptance (`C5`), and ESP-IDF `v6.1.1` firmware build + 2-hour C3 UDP loopback endurance (`C6`)."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Meet an 80% line-coverage floor.",
      "Run the selected tests in CI before merge."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:0b6a99b41cad1fe137c61ec57cf940062824c90bdf074c5fde7f1e75469e2e49",
  "contract_sha256": "sha256:250d3cc72635ac2c12cc9129dcdb5e15905e7ba6784085dc5db439c06a5d29a9"
}
```
