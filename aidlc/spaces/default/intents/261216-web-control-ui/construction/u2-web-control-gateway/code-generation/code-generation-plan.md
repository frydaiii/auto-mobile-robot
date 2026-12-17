# Code Generation Plan — `u2-web-control-gateway`

## Summary

- Builds: Zero-dependency Python stdlib standalone local web gateway (`amr_web_gateway`) inside `ros2_ws/src/amr_bringup/amr_bringup/web_control/` (`__init__.py`, `ipc_clients.py`, `coordinator.py`, `projector.py`, `server.py`) plus `setup.py` package & console script registration (`C-UI-01`, `C-UI-02`, `C-IPC-01`, `C-IPC-02`, `C-RUN-01`).
- Touches: `ros2_ws/src/amr_bringup/amr_bringup/web_control/*.py`, `ros2_ws/src/amr_bringup/setup.py`, and `ros2_ws/src/amr_bringup/test/test_u2_web_control_*.py`.
- Tests: Fail-first TDD `pytest` suites achieving `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`).

## Testing Contract & Ordering

Follows `team.md` (`Methodology: tdd`, fail-first Red -> Green -> Refactor) and `Standard` test strategy (`>= 90%` Python branch coverage across all `amr_bringup` modules including `amr_bringup/web_control/`).

## Implementation Steps

- [x] **Step 1: Package skeleton, `setup.py` registration & test runner check**
  - Create `ros2_ws/src/amr_bringup/amr_bringup/web_control/__init__.py` and register `amr_bringup.web_control` + `amr_web_gateway = amr_bringup.web_control.server:main` in `ros2_ws/src/amr_bringup/setup.py`; verify `pytest` + `coverage` readiness.
  - *Traces to*: `BR1.11`, `NFR9.1`

- [x] **Step 2: Local Unix IPC adapters (`ipc_clients.py`) — Red & Green**
  - Write failing tests in `ros2_ws/src/amr_bringup/test/test_u2_web_control_ipc.py` covering owner-only `0700` `--runtime-dir` validation, `C-IPC-01` (`laptop_status.sock`, `laptop_operator.sock`, length-prefixed `SOCK_STREAM` `laptop_map.sock`), `C-IPC-02` (`operator.sock` / `physical_operator.sock` with `"protocol": "c-ipc-02"` on `mode`, `gateEpoch: str`, `modeGeneration`), and graceful unavailability/timeout handling.
  - Implement `ros2_ws/src/amr_bringup/amr_bringup/web_control/ipc_clients.py` until green.
  - *Traces to*: `BR1.3`, `BR1.4`, `BR1.5`, `BR1.11`, `NFR3.3`, `NFR5.1`

- [x] **Step 3: Pure-Python telemetry projector & RLE encoder (`projector.py`) — Red & Green**
  - Write failing tests in `ros2_ws/src/amr_bringup/test/test_u2_web_control_projector.py` covering total ordered `Known`/`Discovering`/`No Map Loaded` classification, `zlib-i8-base64` -> `rle-u16le-i8-base64` (including runs `> 65535` splitting & `400x400 <= 25 ms` benchmark), corrupt-grid retention, `No Map Loaded` cache clearing, `poseValid = False` non-`(0, 0)` normalization, independent `poseAgeMs`/`mapAgeMs`, persistent inhibit precedence (`BACKEND_UNAVAILABLE > HARDWARE_INHIBITED > MAPPING_SAVING > MAPPING_RUNNING`), and per-client `ownershipState` (never `'controlling'` on HTTP snapshot).
  - Implement `ros2_ws/src/amr_bringup/amr_bringup/web_control/projector.py` until green.
  - *Traces to*: `BR1.7`, `BR1.8`, `BR1.9`, `NFR2.1`, `NFR2.2`

- [x] **Step 4: Pure-Python control coordinator & audit logger (`coordinator.py`) — Red & Green**
  - Write failing tests in `ros2_ws/src/amr_bringup/test/test_u2_web_control_coordinator.py` covering exclusive `ControlLease` + concurrent `take_control` race, stationary takeover (`stationary and not drive_lease.active`), `release_control` stop dispatch, `3.0 s` stale-tab expiration, `stop_mapping`/`resume_mapping` guards, fail-fast stationary `switch_mode` + `SpeedPreset` `slow` reset + `set_speed_preset`, dual-domain `last_client_seq` vs. host-owned `ipc_drive_seq`, preset clamping + `CommandGate(require_bumpers=False)`, `waiting_for_permission`, `180 ms`/`280 ms` deadman cutoff, unconditional `drive_stop` (even when `driveInhibited` or `seq <= last_client_seq`), and redacted JSON audit logging.
  - Implement `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py` until green.
  - *Traces to*: `BR1.1`, `BR1.2`, `BR1.3`, `BR1.4`, `BR1.5`, `BR1.6`, `BR1.12`, `NFR1.1`, `NFR1.2`, `NFR5.1`, `NFR8.1`

- [x] **Step 5: Stdlib `asyncio` HTTP/1.1 + RFC 6455 WebSocket server & CLI (`server.py`) — Red & Green**
  - Write failing tests in `ros2_ws/src/amr_bringup/test/test_u2_web_control_server.py` covering CLI validation & exit codes (`0`/`2`/`3`), exact `C-RUN-01` local & LAN startup URL banners, static serving with strict CSP `default-src 'self'` + `nosniff` + path-traversal `404` rejection, `GET /api/v1/health` (`ok`/`degraded`), `GET /api/v1/snapshot` (`200`/`503`), RFC 6455 handshake/masking/fragmentation/`PING`/`PONG`/`CLOSE`/binary & `> 64 KiB` rejection, non-blocking async `switch_mode` polling (`50 ms` deadman & `5 Hz` broadcast continue uninterrupted), `6`-tab fan-out (`5` viewers + `1` controller), reconnect full resync, and end-to-end integration against live `U1` sockets.
  - Implement `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py` until green.
  - *Traces to*: `BR1.10`, `BR1.11`, `BR1.12`, `NFR2.1`, `NFR3.1`, `NFR3.2`, `NFR4.1`, `NFR4.2`, `NFR5.2`, `NFR8.1`

- [x] **Step 6: Refactor, `>= 90%` Python branch coverage, full regression & traceability**
  - Verify `python3 -m coverage run -m pytest src/amr_bringup/test` (`>= 90%` branch coverage across `amr_bringup` and all `web_control/*.py`), formatting (`<= 120` chars, LF, AST clean), and `bash scripts/amr_release_checks.sh quick` (`exit 0`).
  - Write `code-summary.md`, `source-manifest.json`, and `traceability.json` (verified via `sensor-traceability`).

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
