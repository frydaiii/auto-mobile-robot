# User Stories — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Context & Story Map Overview

- **Upstream Sources**: `requirements.md` (`FR1`–`FR7`, `NFR1`–`NFR9`), `personas.md` (`P1`–`P3`), `business-overview.md`, `component-inventory.md`, `team-practices.md`, and confirmed planning choices in `user-stories-questions.md` (`Q1`–`Q3`).
- **Breakdown Approach**: 18 small, independently testable INVEST stories organized across 5 end-to-end operator workflow groups:
  1. **Group 1 (`US1.1`–`US1.5`)**: Local Launch, LAN Gateway & Auto-Reconnect
  2. **Group 2 (`US2.1`–`US2.5`)**: Live 2D Map, Pose & Status Awareness
  3. **Group 3 (`US3.1`–`US3.2`)**: Multi-Tab Viewing & Exclusive Control Ownership
  4. **Group 4 (`US4.1`–`US4.3`)**: Active Mapping Stop/Resume, Stationary Mode Switching & Inhibit Banner
  5. **Group 5 (`US5.1`–`US5.3`)**: Deadman Manual Driving, Speed Presets & Responsive Accessibility
- **Design Handoff Note (per `user-stories-questions.md` Q3)**: Operator-facing refinements (live pose continuity during `manual` driving while autonomous mapping is paused, distinct `Stop Mapping` vs. manual-drive `STOP` labels, hiding `Resume` when no paused resumable session exists, exact repository paths `amr_bringup` / `physical_mapping.launch.py` / `laptop_mapping.launch.py` / `robot.psk`, and startup mode expectations) are embedded directly in acceptance criteria below; the physical ESP32-S3 `250 ms` C3 drive watchdog vs. host manual-lease timing detail is carried forward explicitly for **Domain Design** and **Contract Design**.

---

## Group 1: Local Launch, LAN Gateway & Auto-Reconnect

### `US1.1`: Start Local Offline Web Gateway with LAN URL Discovery
- **Priority**: `Must Have`
- **Traces To**: `FR6.1`, `NFR3`, `NFR5`, `NFR8`
- **Dependencies**: None (Wave 1 foundation)
- **Story**: As a **Robotics Developer / Maintainer (`P3`)**, I want the local web gateway to serve the pre-built UI offline on `0.0.0.0:8080` by default with `--host`/`--port` overrides and printed `localhost` + LAN URLs while keeping ROS 2 DDS on `LOCALHOST`, so that operators can open the UI from laptop or phone browsers on the local Wi-Fi without exposing ROS internals or touching the internet.
- **Acceptance Criteria**:
  - **`AC1.1.1`**: *Given* the gateway launches with default parameters on the Ubuntu 26.04 LTS laptop, *when* startup completes, *then* it binds `0.0.0.0:8080`, serves static frontend assets and `/api/v1` + `/ws/v1` endpoints with CSP `default-src 'self'` (zero external HTTP/CDN requests), prints clickable `http://localhost:8080` and detected LAN IPv4 `http://<lan-ip>:8080` URLs in stdout/logs, and leaves `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` unchanged.
  - **`AC1.1.2`**: *Given* `--host 127.0.0.1 --port 8090` is passed at launch, *when* startup completes, *then* the gateway binds exclusively to `127.0.0.1:8090` and prints `http://127.0.0.1:8090` in the startup log.
  - **`AC1.1.3`**: *Given* port `8080` is already occupied, `--port 99999` is invalid, or the static frontend bundle directory is missing, *when* the gateway starts, *then* it exits non-zero with a plain diagnostic message naming the conflicting port, invalid parameter, or missing asset directory.
  - **`AC1.1.4`**: *Given* a client sends malformed JSON or a payload exceeding `64 KiB` to `/ws/v1` or `/api/v1`, *when* the gateway processes it, *then* it rejects the frame cleanly with a structured error, logs the rejection without crashing, and keeps all other active browser connections healthy.
- **INVEST Notes**: Independent vertical slice of gateway lifecycle; directly testable with offline Python HTTP/WebSocket tests.

### `US1.2`: Launch Unified Primary Simulation with Web Control UI
- **Priority**: `Must Have`
- **Traces To**: `FR6.2`
- **Dependencies**: `US1.1`
- **Story**: As a **Robotics Developer / Maintainer (`P3`)**, I want a single unified primary simulation launch command (integrated into `amr_bringup` and `.agents/skills/run-amr-project/`) that brings up Gazebo simulation, session-managed mapping, the motion gate, and the local web control UI together, so that operators no longer need standalone `mapping.launch.py` + `teleop_twist_keyboard` terminals for normal simulation runs.
- **Acceptance Criteria**:
  - **`AC1.2.1`**: *Given* a built workspace on Ubuntu 26.04 LTS, *when* `P3` runs the primary simulation launch command (directly via `ros2 launch` or `.agents/skills/run-amr-project/scripts/run.sh`), *then* Gazebo Sim, `SimulationProfile` (`SimulationModeGate`), `LaptopMappingService`, and the local web gateway start together and print the local/LAN web UI URL without requiring a separate `teleop_twist_keyboard` terminal.
  - **`AC1.2.2`**: *Given* the unified simulation finishes starting up before any CLI map command is sent, *when* an operator opens the web UI, *then* the initial operating mode (`autonomous` or `manual` as configured by the unified launch profile, defaulting to stationary safe state with zero motion) and initial map state (`No Map Loaded` if no session is active, or `Discovering Map` if a default simulation mapping session is started) are reported deterministically by the host.
  - **`AC1.2.3`**: *Given* existing automated regression tests still invoke legacy `mapping.launch.py` (`test_mapping_launch.py`), *when* the test suite runs, *then* legacy regression compatibility remains intact while operator documentation and `.agents/skills/run-amr-project/` present the unified simulation + web UI workflow as the primary simulation entry point.
- **INVEST Notes**: Vertical launch integration slice; testable via ROS launch tests and `run.sh` smoke tests.

### `US1.3`: Integrate Web Control UI with Physical Robot Host Profile
- **Priority**: `Must Have`
- **Traces To**: `FR6.3`, `NFR3`
- **Dependencies**: `US1.1`
- **Story**: As a **Robotics Developer / Maintainer (`P3`)**, I want the local web gateway to run alongside `physical_mapping.launch.py` and `laptop_mapping.launch.py` inside `amr_bringup` without exposing `robot.psk`, the private C3 UDP link, or ROS DDS to browser clients, so that operators can supervise and drive the physical robot safely from the same web interface used in simulation.
- **Acceptance Criteria**:
  - **`AC1.3.1`**: *Given* `physical_mapping.launch.py` (or `laptop_mapping.launch.py`) launches with the web gateway enabled on the Ubuntu 26.04 laptop, *when* an operator opens the LAN URL on a laptop or phone browser, *then* map, pose, mode, and manual control requests route through the local host gateway to `LaptopMappingService` and `PhysicalMotionGate`.
  - **`AC1.3.2`**: *Given* the physical host profile is running with `robot.psk` loaded (`0600`) and C3 UDP bound to the private Wi-Fi subnet (`physical_mapping.yaml`), *when* any browser inspects HTTP responses, WebSocket frames, or host gateway logs, *then* `robot.psk` material, raw C3 UDP credentials, and internal ROS DDS discovery never appear on the web interface or in logs.
  - **`AC1.3.3`**: *Given* the physical host profile starts up before any browser takes control, *when* a tab connects, *then* the physical motion gate begins safely stationary in `autonomous` mode (with zero velocity commanded) and the tab enters `Read-Only Viewing`.
- **INVEST Notes**: Independently testable with mocked/loopback `PhysicalRobotAdapter` and `PhysicalMotionGate` fixtures without moving real hardware.

### `US1.4`: Bundle and Offline Smoke-Verify Web UI in Release Archives
- **Priority**: `Must Have`
- **Traces To**: `FR6.4`, `NFR5`
- **Dependencies**: `US1.1`
- **Story**: As a **Robotics Developer / Maintainer (`P3`)**, I want `scripts/release_archive.py` and offline release smoke checks to include and verify all web gateway modules and compiled static frontend assets, so that relocatable release tarballs run 100% offline on a clean Ubuntu 26.04 laptop with no missing files.
- **Acceptance Criteria**:
  - **`AC1.4.1`**: *Given* the frontend static bundle is built and `python3 -m scripts.amr_release build` runs, *when* `scripts/release_archive.py` validates `_allowed()`, `ROS_COMMANDS`, and `REQUIRED_PAYLOADS`, *then* all web gateway Python modules, launch files, and compiled static frontend assets are explicitly allowlisted and recorded with SHA-256 digests in the archive manifest.
  - **`AC1.4.2`**: *Given* an extracted release archive in a network-isolated environment (`unshare --net` / no internet), *when* offline smoke verification executes, *then* the web gateway starts cleanly, serves `index.html` and all bundled JS/CSS assets with HTTP `200`, and passes health checks with zero external network calls.
  - **`AC1.4.3`**: *Given* a required static frontend asset or gateway entry point is accidentally omitted from the build output, *when* release packaging or verification runs, *then* the check fails fast with a clear error naming the missing payload path.
- **INVEST Notes**: Directly testable in root `tests/` and `scripts/amr_release_checks.sh`.

### `US1.5`: Auto-Reconnect and Safely Resync After Connection Drop or Host Restart
- **Priority**: `Must Have`
- **Traces To**: `FR5.3`
- **Dependencies**: `US1.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want my browser tab to detect a lost WebSocket connection or host restart immediately, disable manual controls, reconnect automatically with backoff, and resynchronize full state in `Read-Only Viewing`, so that brief Wi-Fi drops or gateway restarts never leave stale UI state or accidental driving active.
- **Acceptance Criteria**:
  - **`AC1.5.1`**: *Given* a browser tab is connected and holding `Controlling` ownership, *when* the WebSocket disconnects or the host gateway stops, *then* the UI immediately cancels any local hold-heartbeat timers, disables all driving and mode/session buttons, and updates the connection badge to `Reconnecting` / `Disconnected`.
  - **`AC1.5.2`**: *Given* the tab is disconnected, *when* it retries connecting, *then* it uses capped exponential backoff with jitter (`0.5 s` -> `1 s` -> `2 s` -> `5 s` cap) rather than hammering the server in a tight loop.
  - **`AC1.5.3`**: *Given* the host gateway comes back online, *when* the tab reconnects, *then* it automatically fetches and renders the latest mode, session phase, map classification, occupancy grid, pose, control ownership, and active inhibit state, entering `Read-Only Viewing` until the operator explicitly clicks `Take Control`.
- **INVEST Notes**: Testable independently using simulated WebSocket drop/restart fixtures in frontend tests.

---

## Group 2: Live 2D Map, Pose & Status Awareness

### `US2.1`: Automatically Distinguish and Badge `Known Map` vs. `Discovering Map`
- **Priority**: `Must Have`
- **Traces To**: `FR1.1`
- **Dependencies**: `US1.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want the web UI to automatically classify and badge the map view as `Known Map`, `Discovering Map`, or `No Map Loaded` based on session origin and active exploration phase, so that I always know whether the robot is localizing on a saved map or actively mapping new space without toggling views manually.
- **Acceptance Criteria**:
  - **`AC2.1.1`**: *Given* an existing saved map was loaded via `select-map` and `LaptopMappingService` phase is `paused` or `stopped` (not actively exploring), *when* any browser tab receives host status, *then* the UI displays the paired icon + text badge `Known Map`.
  - **`AC2.1.2`**: *Given* a new map session was started via `create-map` and has passed 20+ seconds so a periodic checkpoint populated `lastCommittedVersionId`, *when* the UI displays map status, *then* the badge stays `Discovering Map` (never flipping prematurely to `Known Map`).
  - **`AC2.1.3`**: *Given* a saved map loaded via `select-map` is resumed into active exploration (`running` or `recovering`), *when* the phase enters `running`, *then* the badge automatically changes to `Discovering Map` and returns to `Known Map` once paused or stopped.
  - **`AC2.1.4`**: *Given* no map session or occupancy grid is available yet (or while initial data is loading, or after a host fetch error), *when* the map panel renders, *then* `Loading`, empty (`No Map Loaded` with clear next-step guidance), and `Error` render as three distinct views.
- **INVEST Notes**: Pure host classification logic + UI badge rendering; fast unit and component TDD.

### `US2.2`: Render Live 2D Occupancy Grid with Accurate Origin Projection
- **Priority**: `Must Have`
- **Traces To**: `FR1.2`, `NFR2`
- **Dependencies**: `US2.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want the live 2D occupancy grid rendered in fixed-world orientation using the map's true `origin (x, y)` and `resolution`, so that walls, free floor space, and newly discovered frontiers align accurately with real robot coordinates as the map grows.
- **Acceptance Criteria**:
  - **`AC2.2.1`**: *Given* `LaptopMappingService.visualization_snapshot()` (and `/map` gateway feed) includes `origin: {x, y, yaw}`, `width`, `height`, `resolution`, and `occupancy`, *when* rendered on the dark-mode 2D canvas, *then* free, occupied, and unknown cells appear in fixed-world `map` orientation at `>= 1 Hz` (`<= 1.0 s` LAN refresh latency) with clear visual contrast.
  - **`AC2.2.2`**: *Given* the robot is actively discovering new territory, *when* updated occupancy grids arrive, *then* newly discovered cells render incrementally in place without resetting the user's current zoom level or manual pan offset and without blocking input responsiveness (`<= 50 ms`).
  - **`AC2.2.3`**: *Given* a malformed or degenerate occupancy payload arrives (`width <= 0`, `height <= 0`, `resolution <= 0`, or array length mismatch), *when* processed by the gateway or browser, *then* the invalid frame is discarded and logged, zero `NaN` canvas errors occur, and the last valid map stays visible with a stale indicator.
- **INVEST Notes**: Independently testable via pure coordinate-projection unit tests and canvas renderer tests.

### `US2.3`: Display Live Robot Position, Heading & Pose Validity (Including During Manual Mode)
- **Priority**: `Must Have`
- **Traces To**: `FR1.3`, `NFR2`
- **Dependencies**: `US2.2`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want to see the robot's real-time position and heading projected accurately onto the 2D map — including continuously while driving in `manual` mode with autonomous mapping paused — and clearly know whenever pose is unavailable, so that I always know exactly where the robot is and never confuse an unlocalized pose with origin `(0, 0)`.
- **Acceptance Criteria**:
  - **`AC2.3.1`**: *Given* valid robot pose `(x, y, yaw)` with `poseValid = true`, *when* pose telemetry arrives at `>= 5 Hz` (`<= 200 ms` LAN latency), *then* a high-contrast directional robot marker renders at the exact world-to-grid projected cell pointing along `yaw`.
  - **`AC2.3.2`**: *Given* the operator paused autonomous mapping (`Stop Mapping`) and switched to `manual` mode to drive the robot, *when* the robot moves under manual control, *then* live robot pose updates continue streaming and moving the robot marker on the 2D map at `>= 5 Hz` rather than freezing while `LaptopMappingService` exploration is paused.
  - **`AC2.3.3`**: *Given* `poseValid = false` or pose telemetry is missing during localization recovery, *when* status renders, *then* the UI shows `Pose Unavailable` (numeric pose readouts display `n/a`, never `0.00 m`) and never snaps the live marker to map origin `(0, 0)`.
- **INVEST Notes**: Directly tests coordinate math, `manual`-mode pose feed continuity, and unknown-vs-zero semantics.

### `US2.4`: Auto-Follow Robot Camera with Manual Pan/Zoom & Re-Center Control
- **Priority**: `Must Have`
- **Traces To**: `FR1.4`
- **Dependencies**: `US2.3`
- **Story**: As a **Concurrent Floor Observer (`P2`)**, I want the map viewport to follow the robot automatically by default while letting me pan and zoom freely to inspect explored areas and snap back with `Re-center on Robot`, so that I can inspect distant walls without the camera fighting my touch or mouse gestures.
- **Acceptance Criteria**:
  - **`AC2.4.1`**: *Given* the UI opens in default Auto-Follow mode and the robot moves across the room, *when* new valid poses arrive, *then* the viewport stays smoothly centered on the robot in fixed-world orientation.
  - **`AC2.4.2`**: *Given* Auto-Follow is active, *when* the user drags or scrolls (desktop) or drags/pinch-zooms (mobile touch) on the map canvas, *then* Auto-Follow disengages immediately and subsequent pose/map updates preserve the user's pan and zoom state.
  - **`AC2.4.3`**: *Given* Auto-Follow is disengaged, *when* the user activates the `Re-center on Robot` button (`>= 48x48 px`, keyboard-accessible), *then* the camera immediately snaps back to the robot's live pose (or fits the map bounds if `poseValid = false`) and re-enables Auto-Follow.
- **INVEST Notes**: Pure frontend viewport state machine + pointer/touch interaction tests.

### `US2.5`: View Always-Visible Paired Icon + Text Status Header & Freshness Indicator
- **Priority**: `Must Have`
- **Traces To**: `FR5.1`
- **Dependencies**: `US2.1`, `US2.3`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want an always-visible top status header displaying connection health, robot mode, control ownership, map state, and pose validity with paired icons, text, explicit units, and staleness warnings, so that I can verify robot safety state at a glance without relying on color alone.
- **Acceptance Criteria**:
  - **`AC2.5.1`**: *Given* a live connected session, *when* the top header renders, *then* all five badges are visible with paired icon + text labels: Connection (`Connected` / `Reconnecting` / `Disconnected`), Mode (`Autonomous` / `Manual`), Control Ownership (clearly stating tab role and host lock state, e.g. `Controlling`, `Read-Only · No Active Controller`, or `Read-Only · Controlled Elsewhere`), Map State (`Known Map` / `Discovering Map` / `No Map Loaded`), and Pose Status (`Localized` / `Pose Unavailable`).
  - **`AC2.5.2`**: *Given* numeric pose/velocity readouts appear in the status strip, *when* displayed, *then* every value includes explicit units (`m`, `deg`, `m/s`, `rad/s`) and renders identically anywhere the same metric appears on screen, showing `n/a` when unknown.
  - **`AC2.5.3`**: *Given* pose/status telemetry stops updating for `> 1.0 s` (or active discovery map updates pause for `> 3.0 s`) while the socket remains open, *when* the staleness threshold passes, *then* a visible freshness indicator displays `"Last updated Xs ago"`.
- **INVEST Notes**: Clean, independently testable presentation and freshness-timer component.

---

## Group 3: Multi-Tab Viewing & Exclusive Control Ownership

### `US3.1`: Default Read-Only Multi-Tab Viewing and Exclusive Control Claim/Release
- **Priority**: `Must Have`
- **Traces To**: `FR2.1`, `FR2.2`, `NFR4`
- **Dependencies**: `US1.1`
- **Story**: As a **Concurrent Floor Observer (`P2`)**, I want every newly opened or refreshed browser tab to start in `Read-Only Viewing` alongside other concurrent viewers, while allowing one tab at a time to claim or release exclusive `Controlling` ownership on the host, so that multiple people can watch safely without conflicting commands.
- **Acceptance Criteria**:
  - **`AC3.1.1`**: *Given* five read-only tabs are already open on desktop and mobile devices, *when* a sixth tab opens or refreshes, *then* it connects without degrading map/control responsiveness and starts in `Read-Only Viewing` with driving, mode-switch, and `Stop Mapping`/`Resume` controls disabled.
  - **`AC3.1.2`**: *Given* no tab currently holds control (`No Active Controller`), *when* Tab A clicks `Take Control`, *then* the host atomically assigns exclusive ownership to Tab A under a new monotonic `control_epoch`, updates Tab A to `Controlling`, and broadcasts the updated ownership state to all other connected tabs.
  - **`AC3.1.3`**: *Given* Tab A holds `Controlling` ownership, *when* Tab A clicks `Release Control`, *then* the host immediately zeroes any active manual velocity, clears Tab A's ownership back to `No Active Controller`, demotes Tab A to `Read-Only Viewing`, and broadcasts the release to all tabs.
  - **`AC3.1.4`**: *Given* two tabs click `Take Control` at the exact same instant when no controller is active, *when* the host processes both requests under its serialized lock, *then* exactly one tab wins `Controlling` ownership and the other remains in `Read-Only Viewing` with a clear status update.
- **INVEST Notes**: Core host concurrency contract; easily unit-tested with simulated multi-client sessions.

### `US3.2`: Stationary Multi-Tab Takeover and Automatic `3.0 s` Stale-Tab Recovery
- **Priority**: `Must Have`
- **Traces To**: `FR2.3`, `FR2.4`, `NFR4`
- **Dependencies**: `US3.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want to take over control from another tab only when the robot is stationary — and have the host automatically release a disconnected or sleeping controller tab's lock after `3.0 s` — so that control never gets hijacked mid-drive and never stays permanently stuck if a phone loses Wi-Fi.
- **Acceptance Criteria**:
  - **`AC3.2.1`**: *Given* Tab A holds `Controlling` ownership and the robot is stationary (zero velocity and no active drive hold), *when* Tab B clicks `Take Control`, *then* the host increments `control_epoch`, transfers `Controlling` ownership to Tab B, immediately demotes Tab A to `Read-Only Viewing` with a visible notice, and rejects any subsequent command carrying Tab A's stale `control_epoch`.
  - **`AC3.2.2`**: *Given* Tab A holds control and the robot is moving, *when* Tab B clicks `Take Control`, *then* the host rejects the takeover, keeps Tab A as `Controlling`, and sends Tab B a plain-language inhibit reason (`"Cannot take control while the robot is moving"`).
  - **`AC3.2.3`**: *Given* Tab A holds `Controlling` ownership (sending periodic tab-session heartbeats at `<= 1.0 s` cadence) and abruptly loses Wi-Fi, crashes, or enters mobile background sleep, *when* `3.0 s` elapse on the host monotonic clock without a session heartbeat from Tab A, *then* the host automatically revokes Tab A's ownership (after already zeroing any manual velocity on drive-lease expiry), transitions to `No Active Controller`, logs the revocation, and notifies all connected tabs.
- **INVEST Notes**: Testable deterministically using injected monotonic clocks in host gateway tests.

---

## Group 4: Active Mapping Stop/Resume, Stationary Mode Switching & Inhibit Banner

### `US4.1`: Pause (`Stop Mapping`) and `Resume` an Active Autonomous Mapping Session
- **Priority**: `Must Have`
- **Traces To**: `FR3.1`
- **Dependencies**: `US3.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want the UI to hide `Switch to Manual` and show `Stop Mapping` while autonomous mapping is actively running, and after I press `Stop Mapping` reveal both `Switch to Manual` and `Resume` (hiding `Resume` whenever no paused resumable session exists), so that I can safely pause exploration before switching modes or continue mapping without opening the CLI.
- **Acceptance Criteria**:
  - **`AC4.1.1`**: *Given* the robot is in `autonomous` mode and `LaptopMappingService` phase is `running` or `recovering`, *when* the `Controlling` tab renders the control panel, *then* `Switch to Manual` and `Resume` are hidden and a clearly labeled `Stop Mapping` button (`>= 48x48 px`, distinct ARIA name from manual-drive `STOP`) is visible and enabled.
  - **`AC4.1.2`**: *Given* autonomous mapping is `running`, *when* the `Controlling` tab clicks `Stop Mapping`, *then* the host cleanly pauses the active `LaptopMappingService` session, brings autonomous motion to a stop, and the UI reveals both `Switch to Manual` and `Resume`.
  - **`AC4.1.3`**: *Given* an autonomous mapping session is cleanly `paused` in `autonomous` mode, *when* the `Controlling` tab clicks `Resume`, *then* the host resumes `LaptopMappingService` exploration, hides `Resume` and `Switch to Manual`, and shows `Stop Mapping` again.
  - **`AC4.1.4`**: *Given* the robot is in `autonomous` mode with no resumable paused mapping session (`AutoIdle`, newly loaded `stopped` session, completed exploration, or `faulted` session), *when* the control panel renders, *then* `Resume` is hidden/unavailable while `Switch to Manual` remains available when stationary (except where blocked by a host fault).
- **INVEST Notes**: Directly encodes the user's Q2 active-mapping handoff state machine and Q3 `Resume`-visibility refinement.

### `US4.2`: Switch Cleanly Between Autonomous and Manual Modes (Simulation & Physical)
- **Priority**: `Must Have`
- **Traces To**: `FR3.2`, `FR3.3`, `FR3.4`
- **Dependencies**: `US3.1`, `US4.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want `Switch to Manual` (when autonomous mapping is paused/idle) and `Switch to Auto` (when in `manual` mode) to verify stationarity on both simulation (`SimulationModeGate`) and physical (`PhysicalMotionGate`) profiles before switching, so that mode transitions never fight an active autonomous planner or occur while the robot is rolling.
- **Acceptance Criteria**:
  - **`AC4.2.1`**: *Given* the `Controlling` tab is in `autonomous` mode with no active running mapping session and the robot is stationary, *when* the operator clicks `Switch to Manual`, *then* the host verifies stationarity fail-fast, guarantees any active autonomous mapping session is cleanly paused, switches `SimulationModeGate` or `PhysicalMotionGate` to `manual`, selects the `Slow` (`50%`) speed preset by default, and enables manual drive controls with zero initial motion.
  - **`AC4.2.2`**: *Given* the robot is in `manual` mode and stationary, *when* the `Controlling` tab clicks `Switch to Auto`, *then* the host verifies stationarity, switches the motion gate to `autonomous`, disables manual drive controls, and leaves any paused mapping session cleanly paused (showing `Switch to Manual` and `Resume`) rather than auto-moving unexpectedly.
  - **`AC4.2.3`**: *Given* the robot is still moving or decelerating when `Switch to Manual` or `Switch to Auto` is clicked, *when* the host evaluates stationarity, *then* the host rejects the mode switch immediately, keeps the current mode unchanged, and returns a plain-language inhibit reason.
  - **`AC4.2.4`**: *Given* the physical robot host profile (`PhysicalMotionGate` in `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py`) is active and healthy, *when* the operator switches to `manual` and drives or switches back to `autonomous`, *then* `PhysicalMotionGate` authorizes supervised `manual` mode and manages C3 drive permission/stopping cleanly without faulting into an unrecoverable state (exact `250 ms` ESP32-S3 watchdog vs. host drive-lease timing contract finalized in Domain & Contract Design).
- **INVEST Notes**: Covers both simulation and physical motion gates with explicit fail-fast stationarity checks.

### `US4.3`: See Plain-Language Host Inhibit and Fault Reasons
- **Priority**: `Should Have`
- **Traces To**: `FR5.2`
- **Dependencies**: `US2.5`, `US4.2`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want a read-only plain-language banner whenever the host blocks a mode switch, rejects a control takeover, or reports a safety/link inhibit, so that I immediately understand what prevented the action and what to do next without checking terminal logs.
- **Acceptance Criteria**:
  - **`AC4.3.1`**: *Given* the host rejects `Switch to Auto` or `Take Control` because the robot is moving, or reports a physical C3/mapping fault, *when* the response or telemetry arrives, *then* the UI displays a concise, plain-language banner inside an ARIA live region explaining the cause and next step (e.g., `"Stop the robot before switching to Auto"`).
  - **`AC4.3.2`**: *Given* an inhibit reason string contains HTML-like characters (`<script>`, `&`, quotes) or is unusually long, *when* rendered on a `360 px` mobile screen, *then* the string is rendered strictly as escaped plain text and wraps cleanly without breaking layout or clipping controls.
  - **`AC4.3.3`**: *Given* a transient inhibit condition clears (for example, the robot comes to a stop or the connection recovers), *when* subsequent host status reports clear state, *then* the banner clears automatically without requiring a page reload.
- **INVEST Notes**: Independently testable UI + host error-code-to-message mapping.

---

## Group 5: Deadman Manual Driving, Speed Presets & Responsive Accessibility

### `US5.1`: Hold-to-Move Manual Driving with Dual Browser + Host Deadman Stop
- **Priority**: `Must Have`
- **Traces To**: `FR4.1`, `FR4.2`, `FR4.3`, `NFR1`
- **Dependencies**: `US3.1`, `US4.2`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want discrete 4-way hold-to-move D-pad buttons and desktop keyboard bindings (`WASD`/Arrows + `Spacebar` `STOP`) backed by both browser and host deadman cutoffs, so that the robot moves only while I am actively holding a direction in `manual` mode and stops within a fraction of a second on any release, tab switch, screen lock, or Wi-Fi drop.
- **Acceptance Criteria**:
  - **`AC5.1.1`**: *Given* the tab is `Controlling` and robot mode is `manual`, *when* `P1` holds `Forward`, `Reverse`, `Turn Left`, or `Turn Right` via pointer, mobile touch (without text selection or page scroll), or keyboard (`W`/`ArrowUp`, `S`/`ArrowDown`, `A`/`ArrowLeft`, `D`/`ArrowRight`), *then* the browser streams manual drive heartbeats every `100 ms` with monotonically increasing sequence numbers (`seq`) and valid `control_epoch`.
  - **`AC5.1.2`**: *Given* `P1` simultaneously holds opposing directions (e.g., `W` + `S` or `A` + `D`), *when* both inputs are active, *then* the browser immediately commands zero velocity (`linear = 0, angular = 0`) until a single unambiguous direction is held.
  - **`AC5.1.3`**: *Given* `P1` is holding a direction in `manual` mode, *when* `P1` releases the control, presses the manual-drive **`STOP`** button (labeled `STOP` / accessible name `Stop Drive`, never `EMERGENCY STOP`) or `Spacebar`, switches tabs (`visibilitychange`), blurs the window, locks the phone screen, or loses `Controlling` ownership, *then* the browser emits an explicit zero-velocity stop frame within `<= 50 ms` and ignores held keys until released and pressed again.
  - **`AC5.1.4`**: *Given* Wi-Fi drops silently during a hold, OR a non-controlling tab / wrong-mode / stale-sequence / `NaN` manual drive packet reaches the host, *when* evaluated by the host gateway using its monotonic clock, *then* invalid frames are rejected and missed heartbeats trigger automatic zero-velocity cutoff within `<= 350 ms` end-to-end on local LAN (`<= 300 ms` host lease in simulation; physical C3 watchdog alignment finalized in Contract Design).
  - **`AC5.1.5`**: *Given* the tab is `Read-Only Viewing`, robot mode is `autonomous`, or connection is offline, *when* the control panel renders or drive keys/`Spacebar` are pressed, *then* the D-pad and manual-drive `STOP` button are visibly disabled and emit zero drive commands.
- **INVEST Notes**: Highest safety value slice; cleanly testable with deterministic timer mocks on frontend and host monotonic-clock tests on backend.

### `US5.2`: Choose `Slow` (50%) or `Normal` (100%) Manual Speed Preset Within `CommandGate` Caps
- **Priority**: `Should Have`
- **Traces To**: `FR4.4`
- **Dependencies**: `US5.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want to toggle between `Slow` (`50%`, selected by default when entering `manual` mode) and `Normal` (`100%`) manual speed presets bounded strictly by `CommandGate` (`0.15 m/s` linear, `0.60 rad/s` angular), so that I can maneuver carefully near walls at half speed and drive at full safe speed in open hallways.
- **Acceptance Criteria**:
  - **`AC5.2.1`**: *Given* `P1` enters `manual` mode via `Switch to Manual`, *when* manual controls activate, *then* `Slow` (`0.075 m/s` linear, `0.30 rad/s` angular) is selected by default.
  - **`AC5.2.2`**: *Given* `P1` selects `Normal` while in `manual` mode, *when* holding `Forward` or `Turn Left`, *then* manual drive commands scale to `0.15 m/s` linear or `0.60 rad/s` angular respectively.
  - **`AC5.2.3`**: *Given* a client sends any finite manual velocity exceeding `0.15 m/s` linear or `0.60 rad/s` angular, *when* processed by the host gateway and `CommandGate`, *then* the host deterministically clamps the velocity to `CommandGate` bounds (`±0.15 m/s`, `±0.60 rad/s`) so physical and simulated limits are never exceeded (while rejecting non-finite `NaN`/infinite inputs outright).
- **INVEST Notes**: Small, self-contained preset state + server-side `CommandGate` clamping tests.

### `US5.3`: Operate Responsive Dark-Mode Single-Screen UI with WCAG 2.1 AA Ergonomics
- **Priority**: `Must Have`
- **Traces To**: `FR7.1`, `FR7.2`, `NFR5`
- **Dependencies**: `US2.5`, `US5.1`
- **Story**: As a **Primary Robot Operator (`P1`)**, I want a focused dark-mode single-screen layout that adapts cleanly between desktop (`>= 1024 px`) and mobile/tablet (`360 px`–`1023 px`) with `>= 48x48 px` touch targets, full keyboard navigation, and WCAG 2.1 AA contrast, so that I can operate the robot comfortably one-handed on a phone or via keyboard on the laptop without scrolling or squinting.
- **Acceptance Criteria**:
  - **`AC5.3.1`**: *Given* desktop (`1440x900`), tablet (`768x1024`), and mobile portrait (`360x740`) viewports, *when* the single-screen dark-mode UI renders, *then* the map canvas occupies `>= 65%` width on desktop (with docked right control rail) and `>= 55%` height on mobile portrait (with bottom thumb-accessible control sheet), with zero horizontal page overflow or clipped buttons.
  - **`AC5.3.2`**: *Given* any interactive control (`Forward`, `Reverse`, `Turn Left`, `Turn Right`, `STOP`, `Stop Mapping`, `Resume`, `Switch to Manual`, `Switch to Auto`, `Take Control`, `Release Control`, `Slow`/`Normal`, `Re-center on Robot`), *when* measured at mobile and desktop breakpoints, *then* every hit target is at least `48x48 px` and text/UI contrast meets WCAG 2.1 AA (`>= 4.5:1` text, `>= 3:1` UI components).
  - **`AC5.3.3`**: *Given* a keyboard-only or assistive-technology user navigates the UI, *when* tabbing across controls and triggering mode or inhibit state changes, *then* every interactive control shows a visible focus ring, carries a unique semantic accessible label (distinguishing `Stop Mapping` from `Stop Drive`), and announces mode/inhibit changes via ARIA live regions without relying on color alone.
- **INVEST Notes**: Testable via responsive viewport assertions, DOM/ARIA accessibility checks, and keyboard focus tests.

---

## Story Dependency Summary

```mermaid
flowchart LR
    US11["US1.1 Offline LAN Gateway"] --> US12["US1.2 Unified Sim Launch"]
    US11 --> US13["US1.3 Physical Profile Launch"]
    US11 --> US14["US1.4 Release Archive Parity"]
    US11 --> US15["US1.5 Auto-Reconnect Resync"]
    US11 --> US21["US2.1 Known vs Discovering Map"]
    US21 --> US22["US2.2 2D Occupancy Grid"]
    US22 --> US23["US2.3 Live Pose & Validity"]
    US23 --> US24["US2.4 Auto-Follow & Pan/Zoom"]
    US21 --> US25["US2.5 Top Status Header"]
    US23 --> US25
    US11 --> US31["US3.1 Read-Only & Control Claim"]
    US31 --> US32["US3.2 Stationary Takeover & 3s Expiry"]
    US31 --> US41["US4.1 Stop Mapping & Resume"]
    US41 --> US42["US4.2 Stationary Mode Switch"]
    US25 --> US43["US4.3 Plain-Language Inhibit Banner"]
    US42 --> US43
    US42 --> US51["US5.1 Deadman Manual Drive"]
    US51 --> US52["US5.2 Speed Presets"]
    US25 --> US53["US5.3 Responsive Dark UI & A11y"]
    US51 --> US53
```
<!-- Text fallback: Wave 1 starts with US1.1 (Offline LAN Gateway), unlocking US1.2 (Unified Sim Launch), US1.3 (Physical Profile Launch), US1.4 (Release Archive Parity), and US1.5 (Auto-Reconnect Resync). Wave 2 builds US2.1 -> US2.2 -> US2.3 -> US2.4 and US2.5 for live map, pose, and status badges. Wave 3 adds US3.1 -> US3.2 (multi-tab control lock), US4.1 -> US4.2 -> US4.3 (active-mapping Stop Mapping/Resume, stationary mode switching, and inhibit banner), and US5.1 -> US5.2 + US5.3 (deadman manual driving, speed presets, and responsive accessible layout). -->
