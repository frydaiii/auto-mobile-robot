# Code Generation Plan — `u1-robot-runtime-bridges`

## Summary

- Builds: Additive local IPC bridges, continuous non-mutating passive pose, buffered `laptop_map.sock` streaming, and supervised physical/simulation manual motion-gate extensions in `amr_bringup`
- Touches: `ros2_ws/src/amr_bringup/amr_bringup/{laptop_mapping_models.py,laptop_mapping_session.py,laptop_mapping_node.py,simulation_mode_gate.py,simulation_profile_node.py,physical_robot_adapter.py,physical_mapping_node.py}` and `ros2_ws/src/amr_bringup/test/`
- Tests: 30+ unit and loopback integration tests across new `test_u1_runtime_bridges.py` plus existing `amr_bringup` regression suites (fail-first TDD, `>= 90%` Python branch coverage)

## Testing Contract & Ordering

Follows `team.md` (`Methodology: tdd`, fail-first Red -> Green -> Refactor) and `Standard` test strategy (`ros2_ws/.coveragerc` `branch = True`, `fail_under = 90`).

## Implementation Steps

- [x] **Step 1: Verify brownfield test runner readiness**
  - Run the unit-scoped pytest command recorded in `unit-test-instructions.md` against existing `amr_bringup` suites (`test_simulation_mode_gate.py`, `test_u3_physical_adapter.py`, `test_u3_physical_profile.py`) to confirm zero baseline failures before writing the first Red test.
  - *Traces to*: `NFR6.1`

- [x] **Step 2: Data model & mapping runtime status/pose/map streaming — Red**
  - Create `ros2_ws/src/amr_bringup/test/test_u1_runtime_bridges.py` with failing tests covering:
    - `OccupancyGrid.origin_yaw` optional field (default `0.0`, finite validation, ROS quaternion yaw extraction in `ros_occupancy_grid_to_model()`) (`US2.2`, `BR1.5`)
    - `MappingSessionRecord` / `SessionCoordinator` `sessionOrigin` (`none`/`created`/`selected` immutable across 20 s checkpoints), `canResume`, `pose_valid` property, and all-phase `pause` + preserved C7 1.1 `resume` fault recovery (`US2.1`, `US4.1`, `BR1.1`, `BR1.3`, `BR1.7`)
    - Passive `/map`-independent `>= 5 Hz` live pose in `ready`/`paused`/`stopped`/`completed` phases without mutating occupancy cells, strict unlocalized `pose=None, poseValid=False` precedence, and source-event monotonic `poseMonotonicNs` (`500 ms` ROS TF/`/odom` TTL) (`US2.3`, `BR1.6`, `NFR2.1`)
    - Safe `No Map Loaded` handling in `visualization_snapshot()` (with `origin: {x, y, yaw}`) and `EMSGSIZE`-safe `send_result()` (`US2.1`, `BR1.4`, `NFR6.2`)
    - Dual C7 1.1 (`{"requestId", "command"}`) and `C-IPC-01` (`{"op": "status"|"pause"|"resume"}`) requests on `laptop_status.sock` & `laptop_operator.sock` (`US1.3`, `US4.1`, `BR1.1`, `BR1.7`)
    - Buffered non-blocking `AF_UNIX` `SOCK_STREAM` `laptop_map.sock` (`0700`, `SO_PEERCRED`, immediate `> 4 KiB` header rejection, `(mapId, mapRevision)` `zlib` level-1 cache, `knownRevision` unchanged short-circuit, `hasMap: false` when `mapId == 'none'`, `<= 8 MiB` cap, 4-peer limit & `1.0 s` eviction) (`US2.2`, `BR1.2`, `BR1.4`, `BR1.5`, `NFR2.2`, `NFR3.1`, `NFR3.3`, `NFR4.1`, `NFR4.2`)
  - Record failing pytest output before editing production files.

- [x] **Step 3: Data model & mapping runtime status/pose/map streaming — Green**
  - Update `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_models.py`: add optional `origin_yaw: float = 0.0` (with `_require_finite` validation) on `OccupancyGrid` (`BR1.5`).
  - Update `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py`: track immutable `session_origin` (`'none'`/`'created'`/`'selected'`), expose `pose_valid` and `can_resume` properties, and add idempotent all-phase `pause` handling while preserving C7 1.1 `resume` fault recovery (`BR1.3`, `BR1.7`).
  - Update `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py`:
    - Extract `origin_yaw` in `ros_occupancy_grid_to_model()` (`BR1.5`).
    - Add monotonic receipt timestamps (`_last_odom_ns`, `_last_map_tf_ns`) and `latest_live_pose(now_ns, ttl_ns=500_000_000)` on `RosSlamBridge` (`BR1.6`, `NFR2.1`).
    - Implement `StreamedMapServer` (`AF_UNIX` `SOCK_STREAM`, `0700`, `SO_PEERCRED`, incremental per-peer read/write buffers, immediate `> 4 KiB` header rejection, `(mapId, mapRevision)` `zlib` level-1 cache, `<= 8 MiB` response cap, 4-peer cap, `1.0 s` deadline, `.sock` unlink + `.lock` FD close on `close()`) (`BR1.2`, `BR1.4`, `BR1.5`, `NFR2.2`, `NFR3.1`, `NFR3.3`, `NFR4.1`, `NFR4.2`).
    - Add `_step_passive_pose_observation()`, `mapRevision`/`mapMonotonicNs` tracking, safe `visualization_snapshot()` with `origin: {x, y, yaw}`, dual C7 1.1 + `C-IPC-01` request dispatch on `laptop_status.sock` and `laptop_operator.sock`, and `laptop_map.sock` polling/cleanup on `LaptopMappingService` (`BR1.1`–`BR1.7`).
  - Update `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py` `send_result()` to catch `OSError` (`EMSGSIZE`) cleanly (`BR1.4`, `NFR6.2`).
  - Run Step 2 tests and existing mapping regression tests until green.

- [x] **Step 4: Simulation motion gate bridge — Red**
  - Append failing tests to `ros2_ws/src/amr_bringup/test/test_u1_runtime_bridges.py` covering:
    - `SimulationModeGate` `_ever_ready` pre-sensor startup grace (`startup_mode='autonomous'`) and benign-only `'gate restart'` clearing (`US1.2`, `BR2.1`)
    - Dual legacy + `C-IPC-02` `operator.sock` `state` (`ok`, `profile`, `gateEpoch`/`gate_epoch`, `modeGeneration`/`generation`, `transitionState`/`transition_state`, `linearVelocityMps`, `angularVelocityRadps`, `stationary`, `hardwareInhibited` truth table including receiver/sensors/bumpers, `faultReason`) (`US4.2`, `BR2.2`, `NFR8.1`)
    - `init_autonomous`, `mode` (preserving legacy `{'accepted': bool}` on bare request and returning full `C-IPC-02` fields when `protocol == 'c-ipc-02'`), flat `C-IPC-02` `drive` with `CommandGate` clamping and optional `(gateEpoch, modeGeneration)` fencing, and `stop` returning `{ok, accepted, stopped, reason}` (`US4.2`, `US5.1`, `BR2.1`–`BR2.3`, `NFR1.2`, `NFR3.3`)
  - Record failing pytest output before modifying simulation gate files.

- [x] **Step 5: Simulation motion gate bridge — Green**
  - Update `ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py`: add optional `defer_startup_inhibit: bool = False`, `init_autonomous()` (clearing only benign initial `'gate restart'` when stationary), and `transition_state` helper while preserving 100% of existing `SimulationModeGate` test behavior (`BR2.1`, `BR2.2`).
  - Update `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py`: declare `startup_mode` (default `'manual'`), compute wheel-derived body velocity & `stationary` & `hardwareInhibited`/`faultReason` truth table in `state()`, and add `init_autonomous`, dual `mode`/`drive`, and normalized `stop` handlers on `_operator_request()` (`BR2.1`–`BR2.3`, `NFR1.2`, `NFR3.3`, `NFR8.1`).
  - Run Step 4 tests plus `test_simulation_mode_gate.py` and `test_simulation_profile.py` until green.

- [x] **Step 6: Physical supervised manual motion gate & `physical_operator.sock` — Red**
  - Append failing unit and native C++ `u3_robot_fixture` loopback integration tests to `ros2_ws/src/amr_bringup/test/test_u1_runtime_bridges.py` covering:
    - `PhysicalMotionGate` supervised `manual` mode switching (`autonomous <-> manual` via fresh stationary `wheel_feedback`, `2.0 s` `switch_failed`, rejection when disconnected/faulted/waiting_for_permission) (`US4.2`, `BR3.3`, `BR3.4`)
    - Continuous `_check_inputs()` supervision in `manual` and `transitioning` states + explicit stationary `clear_inhibit` recovery (never auto-clearing silently, never clearing `CONTROLLER_OUTPUT_FAULT`) (`US4.2`, `BR3.4`, `BR3.5`, `NFR6.2`)
    - Physical `CommandGate(require_bumpers=False)` clamping before C3 packing, `250 ms` on-wire `DRIVE` `valid_until` paired with `<= 180 ms` local lease-expiry C3 `STOP` (in both `ManualWaitingPermission` and `ManualForwarding`), zero-velocity `drive(0, 0)` -> explicit C3 `STOP`, fresh monotonic `authorization_id` on next press, deterministic `'manual-operator'` `sessionId` when `No Map Loaded`, structured secret-free `adapter.event()` logs, and real C++ `u3_robot_fixture` loopback verification (`DriveState::stopped`, `Fault::none`) (`US1.3`, `US4.2`, `US5.1`, `BR3.2`, `BR3.5`, `BR3.6`, `NFR1.1`, `NFR3.2`, `NFR8.1`, `NFR9.1`)
    - `PhysicalRuntime` `runtime_dir` / injectable `clock` / wheel geometry, owner-only `0700` `SO_PEERCRED` `physical_operator.sock`, `confirm_stationary()` polling in `poll()`, secret isolation (`robot.psk` never in IPC responses/logs), and `.sock` cleanup in `destroy_node()` (`US1.3`, `BR3.1`, `BR3.2`, `NFR3.1`, `NFR3.2`, `NFR6.2`)
  - Record failing pytest output before modifying physical adapter/runtime files.

- [x] **Step 7: Physical supervised manual motion gate & `physical_operator.sock` — Green**
  - Update `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py`:
    - Embed `CommandGate(require_bumpers=False)` in `PhysicalMotionGate`, run `_check_inputs(now)` across `autonomous`, `manual`, and `transitioning` states, support stationary `request_mode('manual' | 'autonomous')` (still rejecting when `waiting_for_permission` or faulted, keeping `test_u3_physical_adapter.py:367` green!), add `init_autonomous()`, `clear_inhibit()`, `admit_manual_drive()` (`<= 180 ms` local expiry across `ManualWaitingPermission` and `ManualForwarding`, full `250 ms` on-wire `DRIVE`, `drive(0, 0)` -> C3 `STOP`, fresh monotonic `authorization_id`), and structured secret-free `adapter.event()` logging (`BR3.2`–`BR3.6`, `NFR1.1`, `NFR3.2`, `NFR6.2`, `NFR8.1`).
  - Update `ros2_ws/src/amr_bringup/amr_bringup/physical_mapping_node.py`:
    - Extend `PhysicalRuntime(adapter, service, *, runtime_dir=None, clock=monotonic_ns, wheel_radius=0.0325, wheel_separation=0.220)` to bind owner-only `0700` `SO_PEERCRED` `physical_operator.sock`, run `confirm_stationary()` on fresh `wheel_feedback` and poll `physical_operator.sock` in `poll()`, serve normalized `C-IPC-02` (`state`, `init_autonomous`, `mode`, `drive`, `stop`, `clear_inhibit`) without exposing `robot.psk`/C3 frames, and close/unlink `physical_operator.sock` in `destroy_node()` (`BR3.1`, `BR3.2`, `NFR3.1`, `NFR3.2`, `NFR6.2`).
  - Run Step 6 tests and all existing physical regression tests until green.

- [x] **Step 8: Refactor, coverage check & full U1 verification**
  - Refactor shared velocity/stationarity/inhibit formatting helpers cleanly while keeping all tests green.
  - Run the unit-scoped pytest suite + full `bash scripts/amr_release_checks.sh quick` verifying `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`), all C++ host tests, and zero style/line-length issues (`ruff.toml`).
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
