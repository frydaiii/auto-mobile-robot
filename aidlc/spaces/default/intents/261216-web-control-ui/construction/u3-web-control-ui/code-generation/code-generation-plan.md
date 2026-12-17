# Code Generation Plan — `u3-web-control-ui`

## Summary

- Builds: 100% offline, zero-dependency responsive dark-mode browser frontend (`WebControlApp`) inside `web-control-ui/` emitting `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` (`C-PKG-01`)
- Touches: `web-control-ui/{package.json,src/*,scripts/*,test/*,dist/*}` (zero edits to `ros2_ws/`)
- Tests: Fail-first TDD Node.js v26 test suites (`web-control-ui/test/*.test.js`) achieving `>= 90%` line, branch, and function coverage across all `web-control-ui/src/*.js` modules via built-in V8 instrumentation (`node web-control-ui/scripts/test.mjs`)

## Testing Contract & Ordering

Follows `team.md` (`Methodology: tdd`, fail-first Red -> Green -> Refactor) and `Standard` test strategy (`>= 90%` line, branch, and function coverage across `web-control-ui/src/**/*.js`).

## Implementation Steps

- [x] **Step 1: Project skeleton, offline build/lint/test scripts & runner check**
  - Create `web-control-ui/package.json` (`"type": "module"`, zero dependencies) and `web-control-ui/scripts/{build.mjs,lint.mjs,test.mjs}` plus verify `node --version` and `node --test` readiness.
  - *Traces to*: `NFR5.1`, `NFR3.1`, `NFR9.1`, `BR-UI-15`

- [x] **Step 2: Protocol validators & RLE decoder (`src/protocol.js`) — Red & Green**
  - Write failing tests in `web-control-ui/test/protocol.test.js` covering same-origin `buildWsUrl`/`buildSnapshotUrl`, `8 MiB` inbound raw cap, `welcome.apiVersion === '1.0.0'`, `<= 4,000,000` cell pre-allocation OOM guard, RLE `[uint16_le, int8]` decode & corruption rejection (`run_length == 0`, `% 3 != 0`, invalid cell values, length mismatch), `mapClassification === 'none'` reset, and UTF-8 `<= 64 KiB` outbound `encodeClientFrame` cap.
  - Implement `web-control-ui/src/protocol.js` until green.
  - *Traces to*: `BR-UI-1`, `BR-UI-3`, `NFR3.1`, `NFR3.3`

- [x] **Step 3: Deterministic UI store (`src/store.js`) — Red & Green**
  - Write failing tests in `web-control-ui/test/store.test.js` covering safe `Read-Only Viewing` entry/reconnect, capped jittered backoff (`0.5 s`–`5 s`) and `3`-retry `reconnecting -> disconnected`, `MapViewSnapshot` empty reset + corrupt retention + reconnect `lastMapRevision` reset, `C-UI-01` `gateTransitionState` (`transitioning`/`faulted`) + `driveInhibited` gating, `SpeedPreset` `Slow` reset on manual entry, prioritized `InhibitBanner` (`offline > host_inhibit > demotion_notice > command_rejection`) with auto-clear and `role="alert"` vs. `role="status"`, and `250 ms` local staleness (active-discovery-only `> 3000 ms` map staleness + silent-socket `> 1000 ms` pose staleness).
  - Implement `web-control-ui/src/store.js` until green.
  - *Traces to*: `BR-UI-2`, `BR-UI-4`, `BR-UI-5`, `BR-UI-6`, `BR-UI-7`, `BR-UI-8`, `NFR3.4`, `NFR8.1`

- [x] **Step 4: Fixed-world ROS-to-Canvas camera (`src/camera.js`) — Red & Green**
  - Write failing tests in `web-control-ui/test/camera.test.js` covering ROS `+Y`-up -> Canvas `+Y`-down projection, `origin {x, y, yaw}` rotation, `-pose.yaw` robot heading, Auto-Follow tracking, manual drag/wheel/pinch override, `Re-center on Robot` with fit-bounds fallback when `poseValid === false`, and `Pose Unavailable` non-`(0, 0)` behavior.
  - Implement `web-control-ui/src/camera.js` until green.
  - *Traces to*: `BR-UI-9`, `BR-UI-10`, `UX2.2.1`, `UX2.3.1`, `UX2.4.1`

- [x] **Step 5: Deadman manual drive controller (`src/drive_controller.js`) — Red & Green**
  - Write failing tests in `web-control-ui/test/drive_controller.test.js` covering REP-103 signs, `t = 0` immediate `drive_hold` + `100 ms` heartbeat, `800 ms` `session_heartbeat` while `Controlling`, shared strictly increasing per-epoch `seq >= 1`, opposing/multi-hold `conflict` cancellation, `suppressedDirections` post-stop safety latch, global `Spacebar` `preventDefault()` in `Controlling + Manual`, `STOP` enabled during manual inhibit, and all 8 `drive_stop` reason codes (`release`, `stop_button`, `spacebar`, `blur`, `visibility`, `pagehide`, `demoted`, `conflict`).
  - Implement `web-control-ui/src/drive_controller.js` until green.
  - *Traces to*: `BR-UI-11`, `BR-UI-12`, `BR-UI-13`, `BR-UI-14`, `NFR1.1`, `NFR1.2`, `NFR4.1`

- [x] **Step 6: Semantic HTML, dark-mode responsive CSS, Canvas/DOM renderer & WebControlApp (`src/{index.html,styles.css,renderer.js,app.js}`) — Red & Green**
  - Write failing headless DOM/Canvas/WebSocket tests in `web-control-ui/test/app_renderer.test.js` covering all 5 paired icon+text header badges, XSS `<script>` `textContent` escaping, `Stop Mapping` -> `Switch to Manual` focus transfer, `STOP` (`aria-label="Stop Drive"`, never `EMERGENCY STOP`), `role="group"` + `aria-pressed` speed preset buttons, `n/a` HUD readouts with units (`m`, `deg`, `m/s`, `rad/s`), offscreen RGBA `drawImage(offscreenMap, 0, -height)` + `imageSmoothingEnabled = false` + `400x400 <= 16 ms` timing benchmark, `/api/v1/snapshot` fallback (`200`/`503`), reconnect resync, and `C-PKG-01` `dist/` + `asset-manifest.json` build verification.
  - Implement `web-control-ui/src/{index.html,styles.css,renderer.js,app.js}` until green.
  - *Traces to*: `BR-UI-15`, `UX0.0.1`–`UX5.3.1`, `NFR2.1`–`NFR2.3`, `NFR3.1`–`NFR3.4`, `NFR9.1`

- [x] **Step 7: Refactor, offline build, lint, `>= 90%` coverage & traceability**
  - Run `node web-control-ui/scripts/build.mjs`, `node web-control-ui/scripts/lint.mjs`, and `node web-control-ui/scripts/test.mjs` (`>= 90%` line, branch, and function coverage across ALL 6 `src/*.js` files).
  - Verify `bash scripts/amr_release_checks.sh quick` remains green with zero regressions.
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
