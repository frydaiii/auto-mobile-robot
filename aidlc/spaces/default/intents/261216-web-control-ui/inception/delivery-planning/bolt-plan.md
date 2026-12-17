# Bolt Plan — `web-control-ui`

## Delivery Approach & Upstream Alignment

This plan sequences four **Bolts** (each Bolt is one build pass over a Unit of Work, ending in runnable, tested code) across our 4-Unit dependency graph from `unit-of-work.md`, `unit-of-work-dependency.md`, `unit-of-work-story-map.md`, `components.md`, `contract-summary.md`, `requirements.md`, `stories.md`, `mockups.md`, and `team-practices.md` (`delivery-planning-questions.md` `Q1 A`–`Q4 A`).

- **Way of Working (`team.md`)**: Integration branch `main`; solo changes merge/push directly to `main` (short-lived branch/worktree when isolation is helpful); `Construction Iteration: unit-major`, `Construction Execution: serial`, `Construction Checkpoints: enabled`.
- **Walking Skeleton Stance (`team.md`)**: No separate **walking skeleton** (a thin bootstrap end-to-end slice requiring its own pre-Bolt checkpoint) is used; work proceeds directly through risk-ordered single-Unit Bolts.
- **Testing & Coverage Gate (`team.md`, `project.md`)**: Fail-first TDD ordering across all 4 Bolts, enforcing `>= 90%` automated test coverage across the entire codebase — Python branch coverage (`ros2_ws/.coveragerc` `branch = True`, plus root `scripts/`), frontend JS/TS (`web-control-ui`), and C++ (`amr_simulation` and `firmware/esp32_robot_controller/core`) — verified locally with `bash scripts/amr_release_checks.sh quick` (extended in Bolt 3/4 to cover frontend and root `scripts/`).

---

## Ordered Bolt Sequence

```mermaid
flowchart LR
    B1["Bolt 1: U1 u1-robot-runtime-bridges (service)"] --> B2["Bolt 2: U2 u2-web-control-gateway (service)"]
    B2 --> B3["Bolt 3: U3 u3-web-control-ui (ui)"]
    B3 --> B4["Bolt 4: U4 u4-launch-and-packaging (packaging)"]
```
<!-- Text fallback: Construction executes four serial single-Unit Bolts in risk-first order: Bolt 1 builds U1 (u1-robot-runtime-bridges), Bolt 2 builds U2 (u2-web-control-gateway), Bolt 3 builds U3 (u3-web-control-ui), and Bolt 4 builds U4 (u4-launch-and-packaging). -->

---

### Bolt 1 — Brownfield ROS 2 Runtime & Physical Manual Gate Bridges
- **Bundled Unit**: `U1` (`u1-robot-runtime-bridges`, `kind: service`)
- **Walking Skeleton**: No (risk-first foundation Bolt per `team.md`)
- **Assigned Team**: AI Developer (`aidlc-developer-agent`; see `team-allocation.md`)
- **Stories & Contracts Addressed**: `US1.2` (startup mode), `US1.3` (physical isolation), `US2.1`, `US2.2`, `US2.3`, `US4.1`, `US4.2`, `US5.1`; owns `C-IPC-01` and `C-IPC-02`.
- **Definition of Done**:
  1. `LaptopMappingService` (`laptop_mapping_node.py`) preserves the existing C7 1.1 `{"requestId", "command"}` -> `{"requestId", "disposition", "reason", "status"}` envelope on `laptop_status.sock` and `laptop_operator.sock` (keeping `laptop_mapping_operator` CLI and `RequestIdempotencyLog` 100% compatible), extends nested `status` with `sessionOrigin`, `mapRevision`, `pose`, `poseValid`, `poseMonotonicNs`, `mapMonotonicNs`, `canResume`, and includes `completed` phase.
  2. Owner-only `0700` `SO_PEERCRED` length-prefixed `AF_UNIX` `SOCK_STREAM` `laptop_map.sock` serves `zlib`-compressed `int8` occupancy grids + `origin {x, y, yaw}` with non-blocking send buffering and safe `No Map Loaded` (`hasMap: false`) handling (preventing `SOCK_SEQPACKET` `16 KiB`/`EMSGSIZE` failures).
  3. `/map`-independent `>= 5 Hz` pose readout runs continuously while autonomous exploration is `ready`/`paused`/`stopped` without mutating a paused `Known Map` occupancy grid.
  4. `SimulationProfile` (`operator.sock`) exposes measured velocity, `stationary`, transition state, and safe stationary `autonomous` startup initialization via `U1` launch parameters while preserving string `gate_epoch`, `modeGeneration` drive fencing, and legacy `simulation_operator` compatibility.
  5. `PhysicalMotionGate` (`physical_robot_adapter.py`) supports supervised `manual` mode with `_check_inputs()`, `confirm_stationary()`, `physical_operator.sock` (`0700` `SO_PEERCRED`, zero `robot.psk` leakage), `valid_until = 250 ms` on-wire C3 `DRIVE` + `<= 180 ms` local lease-expiry C3 `STOP` -> `DriveState::stopped` (`Fault::none`) + fresh `authorization_id` on next press (`controller.hpp:66,97-104`).
  6. All new/modified Python and C++ tests written fail-first (TDD) pass with `>= 90%` Python branch coverage and `bash scripts/amr_release_checks.sh quick` green.
- **Confidence Hypothesis** (the observable behavior shipping this Bolt proves): Both simulation and physical host runtimes stream `< 1 KiB` `>= 5 Hz` live pose during paused-mapping manual driving, transfer large `400x400` occupancy grids over `laptop_map.sock` with zero `EMSGSIZE` errors, and stop physical C3 loopback hardware cleanly into `DriveState::stopped` (`Fault::none`) before the `250 ms` firmware watchdog trips.
- **Expected Demo**: Automated `pytest` + C++ CTest loopback test run demonstrating live `>= 5 Hz` pose during paused mapping, `zlib` map streaming over `laptop_map.sock`, stationary mode switches, and clean C3 `STOP` on manual release/lease expiry.

---

### Bolt 2 — Local Offline Web Gateway & Safety Coordinator
- **Bundled Unit**: `U2` (`u2-web-control-gateway`, `kind: service`)
- **Walking Skeleton**: No
- **Assigned Team**: AI Developer (`aidlc-developer-agent`)
- **Stories & Contracts Addressed**: `US1.1`, `US1.3`, `US1.5`, `US2.1`, `US2.2`, `US2.3`, `US2.5`, `US3.1`, `US3.2`, `US4.1`, `US4.2`, `US4.3`, `US5.1`, `US5.2`; owns `C-UI-01`, `C-UI-02`, and `C-RUN-01` (gateway CLI).
- **Definition of Done**:
  1. Pure-Python `OperatorControlCoordinator` (injected monotonic clocks, serialized lock) owns exclusive single-tab `ControlLease` (`controlEpoch`, stationary multi-tab takeover, `3.0 s` stale-tab auto-release), `ManualDriveLease` (stable `driveLeaseId`, per-epoch monotonic `seq`, `Slow` 50% / `Normal` 100% speed-preset reset-on-manual-entry & `CommandGate` `±0.15 m/s` / `±0.60 rad/s` clamping, `<= 180 ms` physical / `<= 300 ms` simulation deadman cutoff), and fail-fast stationarity + `Stop Mapping`/`Resume` orchestration.
  2. Pure-Python `LiveMapTelemetryProjector` classifies `Known Map` / `Discovering Map` / `No Map Loaded` (including `ready` and `completed` phases), puts `mapClassification` and per-connection personalized `ownershipState` directly on `>= 5 Hz` `OperatorStatusSnapshot`, validates grids, computes independent `poseAgeMs`/`mapAgeMs`, and emits plain-language inhibit messages.
  3. Standalone `amr_web_gateway` console entry point (registered in `ros2_ws/src/amr_bringup/setup.py` with `amr_bringup.web_control` subpackage) binds configurable `--host`/`--port` (`0.0.0.0:8080` default), prints `localhost` + LAN IPv4 URLs, serves static files with CSP `default-src 'self'`, serves `/api/v1/health`, `/api/v1/snapshot`, and `/ws/v1/session` (`<= 64 KiB` client frame limit, `rle-u16le-i8-base64` with `> 65535` run splitting & `{-1, 0, 100}` validation), redacts `robot.psk`, and emits structured ISO 8601 UTC + monotonic logs.
  4. All fail-first TDD unit and multi-tab concurrency/latency tests pass with `>= 90%` Python branch coverage and `bash scripts/amr_release_checks.sh quick` green.
- **Confidence Hypothesis**: Six concurrent simulated WebSocket clients (1 controlling + 5 read-only) receive `>= 5 Hz` status and `>= 1 Hz` RLE maps within `<= 10%` single-core overhead, concurrent `Take Control` races resolve atomically without split-brain, stale controlling tabs lose motion in `<= 350 ms` and lock in `3.0 s`, and malformed/oversized frames never disrupt connected viewers.
- **Expected Demo**: Live local `amr_web_gateway` started against `U1` sockets, verified via `/api/v1/health`, `/ws/v1/session` multi-client test harness, and automated deadman/takeover assertions.

---

### Bolt 3 — Single-Screen Responsive Dark-Mode Browser UI
- **Bundled Unit**: `U3` (`u3-web-control-ui`, `kind: ui`)
- **Walking Skeleton**: No
- **Assigned Team**: AI Developer (`aidlc-developer-agent`)
- **Stories & Contracts Addressed**: `US1.5`, `US2.1`–`US2.5`, `US3.1`, `US3.2`, `US4.1`–`US4.3`, `US5.1`–`US5.3`; owns `C-PKG-01` and all 17 `UX` decisions (`UX0.0.1`–`UX5.3.1`).
- **Definition of Done**:
  1. Self-contained offline JS/TS frontend inside `web-control-ui/` (strictly isolated from `ros2_ws/`, permissive OSS dependencies only, pinned lockfile, zero runtime external HTTP/CDN/font URLs, CSP-clean no inline scripts/styles) compiling deterministically to `web-control-ui/dist/` + `asset-manifest.json`.
  2. Implements all components and states from `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md` — resolving every Inception UX polish item: true `360x740` single-screen mobile vertical fit, WCAG `>= 3:1` interactive borders (`#5B7290`+) and legible free-vs-unknown map tones, deterministic `Spacebar` unconditional `Stop Drive` precedence in `Manual` mode, valid `role="radiogroup"`/`role="radio"` (or `aria-pressed`) on `Slow`/`Normal`, `ManualStopButton` staying enabled during manual hardware inhibit, distinct `Stop Mapping` vs. `STOP` (`Stop Drive`) labels, and `Pose Unavailable` (`n/a`, never `(0, 0)`).
  3. Implements `100 ms` hold-to-move heartbeats, `<= 50 ms` stop emission on release/`STOP`/`Spacebar`/`blur`/`visibilitychange`/`pagehide`/`pointercancel`/demotion, simultaneous multi-key cancellation, `<= 1.0 s` session heartbeats, and capped backoff reconnect (`0.5 s`–`5 s`) into `Read-Only Viewing`.
  4. Automated frontend unit, state-machine, canvas-projection, deadman-timer, responsive, and ARIA tests written fail-first pass with **`>= 90%` JS/TS coverage** alongside `bash scripts/amr_release_checks.sh quick`.
- **Confidence Hypothesis**: Operators can view Known vs. Discovering maps, pan/zoom/re-center, pause/resume active mapping, switch modes, and drive smoothly with `< 50 ms` input responsiveness and zero horizontal or vertical overflow across `360x740`, `768x1024`, and `1440x900` viewports with zero network requests outside `'self'`.
- **Expected Demo**: Serving `web-control-ui/dist/` through `U2` against live `U1` in a real browser (desktop and `360x740` mobile emulation) plus `>= 90%` frontend coverage report.

---

### Bolt 4 — Unified Launches, Offline Release Packaging & Whole-Codebase CI
- **Bundled Unit**: `U4` (`u4-launch-and-packaging`, `kind: packaging`)
- **Walking Skeleton**: No
- **Assigned Team**: AI Developer (`aidlc-developer-agent`)
- **Stories & Contracts Addressed**: `US1.2`, `US1.3`, `US1.4`; integrates `C-PKG-01` and `C-RUN-01`.
- **Definition of Done**:
  1. Unified session-managed simulation + web control UI launch in `ros2_ws/src/amr_bringup/launch/` replaces standalone `mapping.launch.py` + `teleop_twist_keyboard` as the primary simulation entry point (while keeping legacy `mapping.launch.py` regression tests passing); `.agents/skills/run-amr-project/scripts/run.sh`, `SKILL.md`, and operator docs updated accordingly.
  2. `physical_mapping.launch.py` and `laptop_mapping.launch.py` wire `amr_web_gateway` cleanly with configurable `--host`/`--port`, preserving `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` and `robot.psk` isolation.
  3. Staging step copies `web-control-ui/dist/` into `ros2_ws/src/amr_bringup/web_static/`, `setup.py` installs `share/amr_bringup/web_static/`, `scripts/amr_release_checks.sh` (`build_release_ros`, `quick`) stages frontend assets and runs root `scripts/` coverage + `web-control-ui` tests/coverage + C++ tests/coverage, and `scripts/release_archive.py` allowlists `amr_bringup/web_control/*.py`, `amr_web_gateway`, and `share/amr_bringup/web_static/*`.
  4. Relocatable release archive built via `python3 -m scripts.amr_release build` passes network-isolated (`unshare --net`) HTTP `200` `/api/v1/health` + static UI smoke verification and `>= 90%` whole-codebase coverage enforcement in `.github/workflows/amr-release.yml` (`lint` + `quick`).
- **Confidence Hypothesis**: A clean offline release tarball extracted on Ubuntu 26.04 LTS with networking disabled (`unshare --net`) launches the unified simulation + web control UI, serves the browser UI with zero missing files, and passes `>= 90%` coverage across Python, JS/TS, and C++.
- **Expected Demo**: One-command unified simulation launch printing clickable `localhost` and LAN URLs, plus clean offline release archive build and `unshare --net` smoke verification.
