# Requirements Specification — Local Web Control & Live Map UI (`web-control-ui`)

## Provenance & Upstream Traceability

- **Authoritative Request**:
  > i want add control UI for the robot. It should run as a web, and allow 2 things:
  > - control the robot when in manual mode
  > - show map and current location if the map already discovered, else show the dicovering map
- **Upstream Artifacts Consumed**:
  - `intent-statement.md` (Ideation `intent-capture`: core intent, success outcomes, operator personas)
  - `scope-document.md` (Ideation `scope-definition`: v1 scope, exclusions `EX-01`–`EX-04`, unified simulation primary entry point `ID-09`)
  - `business-overview.md` (CodeKB `reverse-engineering`: current Stage 1–3 operational workflow, simulation vs. physical host profiles)
  - `architecture.md` (CodeKB `reverse-engineering`: `LaptopMappingService`, `SimulationModeGate`, `PhysicalMotionGate`, `CommandGate`, ESP32-S3 C3 UDP protocol)
  - `code-structure.md` (CodeKB `reverse-engineering`: `ros2_ws/src/amr_*`, `firmware/esp32_robot_controller/`, `scripts/release_archive.py`, `.agents/skills/run-amr-project/`)
  - `team-practices.md` (Inception `practices-discovery`: affirmed TDD posture, `>= 90%` whole-codebase test coverage mandate, offline/no-CDN rule, `scripts/release_archive.py` packaging rule)
- **Stage Clarification Record**: `requirements-analysis-questions.md` (Q1–Q6 confirmed via Consolidated Summary Confirmation).
- **Scope Refinement Note**: Q2 narrows Ideation exclusion `EX-01` by adding browser **Stop** and **Resume** buttons for an already-active autonomous mapping session as part of safe manual mode handoff; map creation, saved-map selection, and saved-map CRUD remain exclusively in the `laptop_mapping_operator` CLI.

---

## Intent Analysis

### Primary Goals
1. **Unified, Browser-Accessible Robot Supervision & Manual Control**: Give operators a single, clean dark-mode web application hosted locally on the Ubuntu 26.04 LTS operator laptop and reachable from both the laptop browser and phones/tablets on the same local Wi-Fi network — eliminating reliance on standalone terminal `teleop_twist_keyboard` workflows in simulation (`scope-document.md`, `ID-09`) and extending supervised manual control to the physical robot host profile (`architecture.md`).
2. **Immediate Spatial Situational Awareness**: Automatically show either the loaded **Known Map** or the live-growing **Discovering Map** together with the robot's real-time position and heading, without requiring the operator to manually toggle map views or launch heavy desktop visualization tools like RViz2.
3. **Fail-Safe Shared-Environment Control**: Enforce exclusive single-tab control ownership, context-aware active-mapping `Stop`/`Resume` handoff, stationary mode transitions, dual browser + host manual-mode interlocks, and sub-second deadman velocity cutoff so Wi-Fi drops, tab sleep, or multi-tab access never leave the robot moving unattended.
4. **Offline, Maintainable Brownfield Integration**: Integrate cleanly into the existing ROS 2 (`ros2_ws/src/amr_bringup`, `amr_hardware_bridge`, `amr_navigation`, `amr_simulation`) and ESP32-S3 C3 architecture (`code-structure.md`) with 100% offline execution, permissive open-source dependencies, release-archive parity, and `>= 90%` automated test coverage across Python, JS/TS, and C++ (`team-practices.md`).

### Deployment Shape (Corner-Checklist Baseline)
- **Users & Tenancy**: Single-operator-team, single-tenant, trusted local Wi-Fi LAN / laptop environment (no multi-tenant isolation, no user accounts, no cloud backend).
- **Concurrency**: One exclusive `Controlling` browser tab at a time alongside multiple concurrent `Read-Only Viewing` tabs on desktop/mobile devices, communicating with one local web gateway on the operator laptop (`0.0.0.0:8080` default) over a private `LOCALHOST` ROS 2 DDS domain and authenticated private ESP32-S3 C3 UDP link (`10.42.0.2:4210`).

### Mode & Active Mapping Session State Machine

```mermaid
stateDiagram-v2
    [*] --> AutoIdle: "No active mapping session"
    [*] --> AutoMappingRunning: "Mapping session running/recovering"
    AutoMappingRunning --> AutoMappingPaused: "Controlling tab presses Stop"
    AutoMappingPaused --> AutoMappingRunning: "Controlling tab presses Resume"
    AutoMappingPaused --> ManualMode: "Controlling tab presses Switch to Manual (stationary + paused)"
    AutoIdle --> ManualMode: "Controlling tab presses Switch to Manual (stationary)"
    ManualMode --> AutoMappingPaused: "Controlling tab presses Switch to Auto (stationary, session paused)"
    ManualMode --> AutoIdle: "Controlling tab presses Switch to Auto (stationary, no session)"
```
<!-- Text fallback: Autonomous mode with an active mapping session (running or recovering) hides Switch to Manual and exposes Stop. Pressing Stop pauses the session cleanly into AutoMappingPaused, which exposes both Switch to Manual and Resume. Pressing Resume returns to AutoMappingRunning. Pressing Switch to Manual (from AutoMappingPaused or AutoIdle, when stationary) enters ManualMode with Slow (50%) speed preset selected. In ManualMode, Switch to Auto checks that the robot is stationary and returns to AutoMappingPaused (if a session exists, staying paused until Resume is pressed) or AutoIdle (if no session exists). -->

---

## Functional Requirements

### FR1: Live 2D Map & Robot Pose Visualization (`Must-Have`)

The web UI shall automatically render the robot's 2D occupancy map and live pose, automatically classifying whether the operator is viewing a previously saved map or a map currently being discovered (`intent-statement.md`, `business-overview.md`).

#### FR1.1: Automatic Known Map vs. Discovering Map Classification & Badge (`Must-Have`)
- The host gateway shall derive and publish an authoritative map-view classification using the confirmed session-origin + active-exploration rule (Q1):
  - **`Known Map`**: active session loaded a pre-existing saved map (`select-map`) **and** autonomous frontier exploration is not actively running (`stopped` or `paused` / localizing).
  - **`Discovering Map`**: active session was started on a newly created map (`create-map`), **or** autonomous frontier exploration is actively `running` or `recovering` on any map (including a resumed saved map), regardless of whether 20-second periodic checkpoints have populated `lastCommittedVersionId`.
  - **`No Map Loaded`**: no active map grid is currently available from `LaptopMappingService` or `/map`.
- **Acceptance Criteria**:
  - *Given* an operator loads a saved map via `select-map` and the session phase is `paused` or `stopped`, *when* any browser tab connects, *then* the top header displays the paired icon + text badge `Known Map` and renders the loaded map.
  - *Given* an operator starts a new map via `create-map` and 25 seconds elapse (triggering a periodic checkpoint commit), *when* viewing the web UI, *then* the badge remains `Discovering Map` rather than flipping prematurely to `Known Map`.
  - *Given* a saved map loaded via `select-map` is resumed into active exploration (`running` or `recovering`), *when* the phase changes to `running`, *then* the badge automatically transitions to `Discovering Map` and returns to `Known Map` once paused/stopped.
  - *Given* the backend has not yet published a map, *when* a browser tab opens, *then* the map panel displays a distinct empty state (`No Map Loaded`) separate from loading and error states, telling the operator what to do next.

#### FR1.2: Live 2D Occupancy Grid Rendering & Coordinate Origin Projection (`Must-Have`)
- Extend the host map visualization snapshot (`LaptopMappingService.visualization_snapshot()` in `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py` and/or `/map` gateway feed) to include `origin: {x, y, yaw}` alongside `width`, `height`, `resolution`, `frameId`, and `occupancy`, so world-frame coordinates project accurately onto grid cells.
- Render occupancy values cleanly in fixed-world orientation (`map` frame) with visually distinct dark-mode fills for free space, occupied obstacles, and unknown territory.
- Handle invalid or degenerate grid metadata (`width <= 0`, `height <= 0`, `resolution <= 0`, or occupancy length mismatch) by rejecting the corrupt frame, retaining the last valid rendered map with a stale indicator, and never producing `NaN` transforms or crashing the canvas.
- **Acceptance Criteria**:
  - *Given* a valid occupancy grid with non-zero `origin (x, y)` and `resolution = 0.05 m/cell`, *when* rendered in the web UI, *then* obstacles, free space, and unknown cells align with the fixed-world `map` frame without rotation jitter as the robot turns.
  - *Given* an active discovery session expanding frontiers, *when* new cells are mapped, *then* the rendered 2D map grows incrementally in place without resetting the user's zoom or manual pan viewport.
  - *Given* a malformed or truncated map update packet, *when* received by the gateway or browser, *then* the malformed update is skipped and logged while the last valid map remains visible with a staleness warning.

#### FR1.3: Live Robot Position, Heading & Pose-Validity Display (`Must-Have`)
- Render a high-contrast directional robot marker (position + heading arrow/wedge) projected onto the 2D occupancy grid using the map `origin` and `resolution`.
- Treat `poseValid = false` (or missing/stale pose telemetry) as strictly distinct from `(0, 0, 0)` (`corner-checklist.md`: unknown vs. zero): when pose is invalid or unavailable, hide or ghost-mark the live robot marker at its last known valid location with an explicit `Pose Unavailable` badge rather than snapping the marker to map origin `(0, 0)`.
- **Acceptance Criteria**:
  - *Given* valid robot pose `(x = 1.25 m, y = -0.40 m, yaw = 1.57 rad)` with `poseValid = true`, *when* rendered on the 2D map, *then* the robot marker appears at the corresponding world cell pointing north (`+Y`).
  - *Given* `poseValid = false` during localization recovery, *when* status telemetry arrives, *then* the UI displays the `Pose Unavailable` badge and does not snap the marker to `(0, 0)`.

#### FR1.4: Auto-Follow Camera, Manual Pan/Zoom Override & Re-Center Control (`Must-Have`)
- Default the map viewport to **Auto-Follow** mode centered on the robot's live pose in fixed-world orientation.
- Allow desktop pointer drag/scroll-wheel zoom and mobile single-finger drag/two-finger pinch-zoom to switch the viewport immediately into manual inspection mode without fighting the user on subsequent pose updates.
- Provide a `Re-center on Robot` button (`>= 48x48 px` touch target, keyboard-accessible) that immediately re-engages Auto-Follow centered on the robot (or fits the map bounds if pose is unavailable).
- **Acceptance Criteria**:
  - *Given* Auto-Follow is active and the robot moves 1.0 m forward, *when* pose updates arrive, *then* the viewport tracks the robot smoothly without user input.
  - *Given* the operator pans or zooms the map manually, *when* new pose or map updates arrive, *then* the viewport preserves the operator's pan/zoom position until `Re-center on Robot` is activated.

---

### FR2: Multi-Tab Observation & Exclusive Single-Tab Control Ownership (`Must-Have`)

The system shall allow concurrent read-only viewing from multiple browsers/devices while enforcing strict single-tab control ownership on the trusted host (`scope-document.md`, `architecture.md`).

#### FR2.1: Default Read-Only Viewing & Concurrent Multi-Tab Observation (`Must-Have`)
- Every newly opened, reloaded, or reconnected browser tab shall start in **`Read-Only Viewing`** state with manual driving, mode switching, and session `Stop`/`Resume` controls disabled.
- Multiple read-only tabs across laptops, phones, and tablets shall simultaneously view live map, pose, mode, ownership, and inhibit status without interfering with the `Controlling` tab.
- **Acceptance Criteria**:
  - *Given* a robot is currently in `manual` mode and Tab A holds control, *when* Tab B opens the web UI on a phone, *then* Tab B renders live map and status in `Read-Only Viewing` with all driving and mode controls disabled.

#### FR2.2: Exclusive Single-Tab Control Claim (`Take Control` / `Release Control`) (`Must-Have`)
- Maintain authoritative control ownership (`controller_tab_id`, monotonic `control_epoch`) inside the local host gateway — never trusting client-side UI flags alone.
- When host ownership is **`No Active Controller`**, clicking **`Take Control`** grants **`Controlling`** ownership immediately and broadcasts the new ownership state to all connected tabs.
- Clicking **`Release Control`** immediately zeroes any active manual velocity, cancels held inputs, releases host ownership back to **`No Active Controller`**, and transitions the tab to **`Read-Only Viewing`**.
- **Acceptance Criteria**:
  - *Given* no tab currently holds control, *when* Tab A clicks `Take Control`, *then* Tab A receives a new monotonic `control_epoch`, displays `Controlling`, and other open tabs display `Read-Only Viewing (Controlled by another tab)`.
  - *Given* Tab A holds control, *when* Tab A clicks `Release Control`, *then* manual velocity is zeroed, Tab A returns to `Read-Only Viewing`, and any tab may immediately claim control.

#### FR2.3: Stationary Multi-Tab Control Takeover (`Must-Have`)
- When Tab A already holds `Controlling` ownership and Tab B clicks **`Take Control`**, the host shall verify that the robot is stationary (measured linear and angular velocities within stationary tolerance and no active non-zero drive command).
- If stationary: atomically transfer control to Tab B under an incremented `control_epoch`, immediately demote Tab A to `Read-Only Viewing` with a visible notice, and reject any subsequent drive/mode commands carrying Tab A's obsolete `control_epoch`.
- If moving: reject Tab B's request, keep Tab A as `Controlling`, and return a plain-language inhibit reason (`"Cannot take control while the robot is moving"`).
- **Acceptance Criteria**:
  - *Given* Tab A holds control and the robot is stationary, *when* Tab B clicks `Take Control`, *then* Tab B becomes `Controlling`, Tab A immediately switches to `Read-Only Viewing`, and any late packet from Tab A is rejected by the host.
  - *Given* Tab A is actively driving the robot forward, *when* Tab B clicks `Take Control`, *then* the host rejects the takeover, Tab A keeps control, and Tab B displays the plain-language moving-robot inhibit reason.

#### FR2.4: Automatic Stale Controlling-Tab Recovery (`Must-Have`)
- Per Q5, the `Controlling` tab shall send lightweight session heartbeats to the host.
- If the `Controlling` tab disconnects, loses Wi-Fi, crashes, or enters mobile background sleep without releasing control:
  1. Manual motion stops immediately upon drive-lease expiry (`<= 300 ms`, see `FR4.3` / `NFR1`).
  2. After `3.0 s` of missed tab-session heartbeats (measured by host monotonic clock), the host automatically revokes the stale tab's control ownership, transitions to **`No Active Controller`**, logs the revocation, and broadcasts the change to all connected tabs.
- Stationary takeover from another live tab (`FR2.3`) remains available immediately without waiting for the `3.0 s` timeout.
- **Acceptance Criteria**:
  - *Given* Tab A holds control and its Wi-Fi drops abruptly while idle, *when* `3.0 s` elapse without a session heartbeat from Tab A, *then* the host revokes Tab A's ownership, broadcasts `No Active Controller`, and Tab B can immediately claim control.

---

### FR3: Autonomous Mapping Session Controls & Stationary Mode Switching (`Must-Have`)

The system shall provide safe, context-aware controls for pausing/resuming an active mapping session and switching cleanly between `autonomous` and `manual` modes across both simulation and physical host profiles (Q2, `architecture.md`).

#### FR3.1: Active Mapping Session `Stop` and `Resume` Controls (`Must-Have`, Narrowing `EX-01`)
- Per Q2, when robot mode is `autonomous` **and** an autonomous mapping session is actively `running` or `recovering`:
  - The UI shall **hide** the `Switch to Manual` button and instead display a **`Stop`** button (enabled only for the `Controlling` tab).
  - Pressing **`Stop`** sends a host command to pause/stop the active autonomous mapping session cleanly (`LaptopMappingService` pause), halting autonomous robot motion.
  - Once the active mapping session is paused/stopped (still in `autonomous` mode), the UI reveals both **`Switch to Manual`** and **`Resume`** (which resumes the paused autonomous mapping session via `LaptopMappingService`).
- Creating new maps, selecting saved maps, and deleting/managing saved maps remain outside the web UI in the `laptop_mapping_operator` CLI (`EX-01`).
- **Acceptance Criteria**:
  - *Given* the robot is in `autonomous` mode and `LaptopMappingService` phase is `running`, *when* the `Controlling` tab views the control panel, *then* `Switch to Manual` is not shown and the `Stop` button is visible and enabled.
  - *Given* the `Controlling` tab presses `Stop` during active autonomous mapping, *when* the host completes the clean pause, *then* autonomous motion halts and the UI displays both `Switch to Manual` and `Resume`.
  - *Given* the mapping session is paused in `autonomous` mode, *when* the `Controlling` tab presses `Resume`, *then* `LaptopMappingService` resumes active exploration, `Resume` and `Switch to Manual` hide, and `Stop` is shown again.

#### FR3.2: Clean Transition to Manual Mode (`Switch to Manual`) (`Must-Have`)
- Available only to the `Controlling` tab when in `autonomous` mode and the autonomous mapping session is not actively running (e.g., after pressing `Stop`, or when localizing on a `Known Map` with no active exploration).
- On receiving a `Switch to Manual` request, the host shall verify that the robot is stationary and ensure any active autonomous mapping session is cleanly paused before transitioning the motion gate (`SimulationModeGate` or `PhysicalMotionGate`) to `manual`.
- Entering `manual` mode shall default the speed preset to `Slow` (`50%`, `FR4.4`) and produce zero motion until fresh manual hold input is received.
- **Acceptance Criteria**:
  - *Given* the `Controlling` tab pressed `Stop` and the robot is stationary, *when* the operator clicks `Switch to Manual`, *then* the host ensures the autonomous mapping session is cleanly paused, switches the motion gate to `manual`, selects `Slow` speed preset, and enables the manual D-pad and `STOP` controls.
  - *Given* the robot is still decelerating (non-zero velocity) when `Switch to Manual` is requested, *when* the host evaluates stationarity, *then* the switch is rejected, mode remains `autonomous`, and the plain-language inhibit banner explains why.

#### FR3.3: Stationary Transition to Autonomous Mode (`Switch to Auto`) (`Must-Have`)
- Per Q2, while in `manual` mode, the UI shall display a **`Switch to Auto`** button (enabled only for the `Controlling` tab).
- When pressed, the host checks whether the robot is stationary (zero commanded and measured velocity within stationary threshold, no active hold command).
  - If stationary: transition the motion gate cleanly to `autonomous`. If a mapping session exists in paused state, keep it paused (showing `Switch to Manual` and `Resume`) so the robot never starts moving autonomously without explicit operator action.
  - If not stationary: reject the mode change, keep `manual` mode active, and surface a plain-language inhibit reason (`"Stop the robot before switching to Auto"`).
- **Acceptance Criteria**:
  - *Given* the robot is in `manual` mode and stationary, *when* the `Controlling` tab clicks `Switch to Auto`, *then* the host switches the motion gate to `autonomous`, disables manual drive controls, and does not initiate autonomous motion until `Resume` (or CLI command) is triggered.
  - *Given* the robot is actively moving in `manual` mode, *when* the `Controlling` tab clicks `Switch to Auto`, *then* the host rejects the switch and displays the stationary-required inhibit message.

#### FR3.4: Physical Robot Supervised Manual Mode & C3 `DRIVE_PERMISSION` Lifecycle (`Must-Have`)
- Extend `PhysicalMotionGate` in `ros2_ws/src/amr_hardware_bridge/amr_hardware_bridge/physical_robot_adapter.py` (which currently hardcodes `mode = 'autonomous'` and rejects `manual`) so it supports `manual` mode and stationary `manual <-> autonomous` mode switches under the same safety contract as `SimulationModeGate`.
- Coordinate manual velocity commands with the ESP32-S3 C3 UDP protocol (`architecture.md`: `2000 ms` `DRIVE_PERMISSION` window, `500 ms` renewal, `250 ms` drive packet watchdog):
  - Acquire/renew `DRIVE_PERMISSION` while supervised manual driving is active.
  - Send explicit C3 `STOP` upon hold release, manual `STOP` button, mode switch, control release, or host manual-lease expiry — **before** the `250 ms` firmware watchdog trips `DriveState::inhibited`, so normal manual driving transitions cleanly to `stopped` and can immediately resume on the next hold.
  - If physical hardware reports `inhibited`, `faulted`, or stale telemetry, block manual driving and surface the physical inhibit reason (`FR5.2`).
- **Acceptance Criteria**:
  - *Given* the physical robot adapter is connected and stationary in `autonomous` mode, *when* the host receives an authorized `Switch to Manual` request, *then* `PhysicalMotionGate` transitions to `manual` without breaking C3 authentication or DDS `LOCALHOST` isolation.
  - *Given* the robot is driven manually on the physical adapter and the operator releases the D-pad, *when* release or lease expiry occurs, *then* the host sends an explicit C3 `STOP` before the `250 ms` firmware watchdog window lapses, leaving the controller in `stopped` rather than `inhibited`.

---

### FR4: Deadman Manual Driving Controls & Dual Safety Interlock (`Must-Have`)

The web UI and host gateway shall provide responsive, fail-safe hold-to-move manual driving when and only when the robot is in `manual` mode and the tab holds `Controlling` ownership (`scope-document.md`, Q3, Q4).

#### FR4.1: 4-Way Hold-to-Move D-Pad & Desktop Keyboard Hold Bindings (`Must-Have`)
- Provide four discrete hold-to-move directional controls: **`Forward`**, **`Reverse`**, **`Turn Left`**, and **`Turn Right`**, supporting mouse pointer hold, mobile touch hold (without triggering browser text selection, context menu, or scroll), and desktop keyboard hold (`W`/`ArrowUp`, `S`/`ArrowDown`, `A`/`ArrowLeft`, `D`/`ArrowRight`).
- Pressing `Spacebar` activates manual **`STOP`** (`FR4.2`).
- Deterministic conflict handling: if opposing directions (e.g., `Forward` + `Reverse`, or `Turn Left` + `Turn Right`) or multiple buttons are held simultaneously, command zero velocity rather than arbitrary direction; ignore browser key auto-repeat floods and clear held state immediately on `keyup`, `pointerup`, `pointercancel`, `lostpointercapture`, or `blur`.
- **Acceptance Criteria**:
  - *Given* the tab is `Controlling` in `manual` mode, *when* the operator holds `Forward` (touch, pointer, or `W`/`ArrowUp`), *then* the browser streams positive linear velocity commands at the selected speed preset every `100 ms` until released.
  - *Given* the operator simultaneously holds `W` and `S`, *when* both keys are depressed, *then* the browser emits zero velocity (`linear = 0, angular = 0`) until a single unambiguous direction is held.

#### FR4.2: Manual-Drive `STOP` Action (`Must-Have`)
- Provide a prominent manual-drive **`STOP`** control (`>= 48x48 px` touch target, bound to `Spacebar` on desktop).
- Label this control strictly **`STOP`** (or `Stop Drive`) — **never** `EMERGENCY STOP` or `E-STOP` (`C-06`: software UI stop is not a hardware IEC 60947-5-5 emergency stop).
- Activating `STOP` immediately cancels any active D-pad/keyboard hold, stops hold-heartbeat streaming, and transmits an immediate zero-velocity explicit stop command to the host.
- Disable the manual D-pad and manual-drive `STOP` controls whenever the tab is in `Read-Only Viewing`, robot mode is `autonomous`, or connection is offline.
- **Acceptance Criteria**:
  - *Given* the operator is driving in `manual` mode, *when* they click `STOP` or press `Spacebar`, *then* an explicit zero-velocity stop frame is sent within `<= 50 ms` and held-key motion does not resume until the key/button is released and pressed again.
  - *Given* the robot is in `autonomous` mode or the tab is `Read-Only Viewing`, *when* rendered, *then* manual D-pad and manual-drive `STOP` controls are visibly disabled and keyboard drive keys emit no commands.

#### FR4.3: Dual Browser + Host Deadman Interlock & Monotonic Sequence Enforcement (`Must-Have`)
- **Browser-side deadman**: emit an immediate explicit stop frame (`<= 50 ms`) on input release (`pointerup`/`pointercancel`/`keyup`), `window.blur`, `document.visibilitychange` (tab hidden / phone screen locked), `pagehide`/`beforeunload`, control-lock demotion, or `STOP`.
- **Host-side deadman & trusted interlock**:
  - Reject any manual velocity command if `mode != 'manual'`, if `control_epoch` or `tab_id` does not match the active `Controlling` tab, if `seq` is older than or equal to the last applied command sequence (`corner-checklist.md`: out-of-order/stale packet ignored), or if payload values are `NaN`/infinite/malformed.
  - Track manual drive lease expiration using a monotonic clock; if no fresh valid manual hold frame arrives within `<= 300 ms` (`NFR1`), immediately publish zero velocity (`Twist(0, 0)`) to the motion gate (and explicit C3 `STOP` on physical hardware).
- **Acceptance Criteria**:
  - *Given* the operator is holding `Forward` on a phone and locks the phone screen or switches apps, *when* `visibilitychange` fires (or if the network drops silently), *then* the host zeroes velocity within `<= 350 ms` even if no browser stop packet reaches the server.
  - *Given* a crafted WebSocket manual drive frame arrives from a non-controlling tab or while the robot is in `autonomous` mode, *when* processed by the host gateway, *then* the command is rejected and zero manual velocity reaches the motion gate.

#### FR4.4: Manual Speed Presets (`Should-Have`, Q3 / `PU-06`)
- Provide two discrete manual speed presets bounded by `CommandGate` limits (`0.15 m/s` linear, `0.60 rad/s` angular):
  - **`Slow` (`50%`)**: `0.075 m/s` linear, `0.30 rad/s` angular — selected by default whenever entering `manual` mode.
  - **`Normal` (`100%`)**: `0.15 m/s` linear, `0.60 rad/s` angular.
- The host gateway and `CommandGate` shall always enforce the hard linear (`0.15 m/s`) and angular (`0.60 rad/s`) caps server-side regardless of client speed selection.
- **Acceptance Criteria**:
  - *Given* the operator switches from `autonomous` to `manual`, *when* `manual` mode activates, *then* the `Slow` preset (`0.075 m/s`, `0.30 rad/s`) is active by default.
  - *Given* a client sends a raw manual velocity exceeding `0.15 m/s` or `0.60 rad/s`, *when* processed by the host, *then* the command is clamped to `CommandGate` bounds (or rejected cleanly) and never exceeds physical/simulation speed limits.

---

### FR5: Live Status Header, Connection Health & Inhibit Feedback (`Must-Have` / `Should-Have`)

The web UI shall maintain constant, unambiguous visibility of robot operational state, connection health, and safety inhibit reasons (`scope-document.md`, Q3).

#### FR5.1: Always-Visible Paired Icon + Text Status Header (`Must-Have`)
- Display compact, always-visible status badges in the top header using paired icons + text labels (never color alone):
  1. **Connection Health**: `Connected` / `Reconnecting` / `Disconnected`
  2. **Robot Mode**: `Autonomous` / `Manual`
  3. **Control Ownership**: `Controlling` / `Read-Only Viewing` / `No Active Controller`
  4. **Map State**: `Known Map` / `Discovering Map` / `No Map Loaded`
  5. **Pose Status**: `Localized` / `Pose Unavailable` (plus numeric readout with explicit units `m`, `deg`, `m/s`, `rad/s`, using `"n/a"` when unknown rather than `0`)
- When telemetry stops updating beyond freshness bounds (`> 1.0 s` for pose/status or `> 3.0 s` for active map updates), display a clear stale timestamp badge (`"Last updated Xs ago"`).
- **Acceptance Criteria**:
  - *Given* a connected session in active discovery, *when* telemetry streams normally, *then* all five status badges render with paired icons and text and update identically everywhere they appear on screen (`corner-checklist.md`: same fact in two places).
  - *Given* pose updates pause for `1.5 s` while the WebSocket stays open, *when* the staleness bound passes, *then* the UI visibly flags telemetry as stale with the time since last update.

#### FR5.2: Read-Only Plain-Language Host Inhibit & Fault Banner (`Should-Have`, Q3 / `PU-07`)
- Display a concise, read-only plain-language banner whenever the host denies an operator action or reports a safety inhibit/fault (e.g., robot moving during mode switch or takeover, active mapping session fault, physical C3 link inhibited, or backend disconnected).
- Escape all rendered server strings strictly as plain text (never injecting raw HTML) and wrap long reasons gracefully without breaking layout on `360 px` mobile screens.
- **Acceptance Criteria**:
  - *Given* the host rejects `Switch to Auto` because linear velocity is non-zero, *when* the rejection response arrives, *then* the inhibit banner displays a plain-language explanation telling the operator to stop the robot first.
  - *Given* an inhibit reason disappears (e.g., robot stops or connection recovers), *when* subsequent status confirms clear state, *then* the transient inhibit banner clears automatically without requiring page reload.

#### FR5.3: Automatic Reconnection & Clean State Resynchronization (`Must-Have`)
- On WebSocket disconnect or host gateway restart, the browser shall immediately cancel local hold timers, disable manual/mode controls, display `Reconnecting` / `Disconnected`, and reconnect using capped exponential backoff with jitter (`0.5 s` -> `1 s` -> `2 s` -> `5 s` cap).
- On reconnect, the browser requests a fresh full snapshot (mode, session state, map classification, occupancy grid, pose, control ownership, active inhibits) and begins in `Read-Only Viewing`.
- **Acceptance Criteria**:
  - *Given* the local web gateway restarts while a browser tab is open, *when* the gateway comes back online, *then* the tab reconnects automatically, resynchronizes the live map and mode badges, and stays safely in `Read-Only Viewing` until the operator clicks `Take Control`.

---

### FR6: Local Web Gateway, Unified Primary Simulation Launch & Offline Packaging (`Must-Have`)

The solution shall integrate natively into the repository's ROS 2 launch profiles, local networking rules, and offline release archive pipeline (`code-structure.md`, `team-practices.md`, Q6).

#### FR6.1: Local Offline HTTP/WebSocket Gateway & Configurable Bind Address (`Must-Have`)
- Host a local Python/ASGI (or equivalent permissive-OSS Python) web gateway node/service inside `ros2_ws/src/` serving the pre-built static frontend bundle (`index.html`, JS/CSS/SVG assets) and versioned `/api/v1/...` + `/ws/v1/...` endpoints with zero runtime external network calls.
- Per Q6, default bind address to `0.0.0.0:8080`, expose configurable `--host` and `--port` CLI/ROS launch parameters (allowing `127.0.0.1` laptop-only binding or custom ports), validate invalid host/port arguments or port-in-use conflicts with clear actionable startup errors, and print both `http://localhost:<port>` and detected LAN IPv4 `http://<lan-ip>:<port>` URLs on startup.
- Preserve `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` so ROS 2 DDS topics never leak onto the local Wi-Fi LAN (`C-01`).
- **Acceptance Criteria**:
  - *Given* the gateway launches with default arguments on the Ubuntu 26.04 laptop, *when* started, *then* it binds `0.0.0.0:8080`, prints clickable `localhost` and LAN IPv4 URLs in the console, serves the UI with zero external requests, and keeps ROS 2 DDS on `LOCALHOST`.
  - *Given* port `8080` is already occupied or `--port 99999` is passed, *when* launched, *then* the gateway exits non-zero with a clear diagnostic naming the parameter/port conflict.

#### FR6.2: Unified Primary Simulation Entry Point (`Must-Have`, `ID-09`)
- Provide a unified session-managed simulation launch entry point that brings up Gazebo simulation, SLAM/mapping session management, motion gate, and the local web control UI together as the **primary simulation workflow**, replacing legacy standalone Stage 1 keyboard teleop (`mapping.launch.py` + `teleop_twist_keyboard`) as the documented default run path (`scope-document.md`, `ID-09`).
- Update `.agents/skills/run-amr-project/` and project operator documentation to launch and verify the unified simulation + web UI entry point.
- **Acceptance Criteria**:
  - *Given* a clean checkout on Ubuntu 26.04 LTS, *when* an operator runs the primary simulation launch command, *then* simulation, session-managed mapping, and the local web control UI start together and display the web URL without requiring a separate `teleop_twist_keyboard` terminal.

#### FR6.3: Physical Robot Host Profile Launch Integration (`Must-Have`)
- Integrate the local web control gateway cleanly with the physical robot laptop runtime (`physical_robot_bridge.launch.py` / `laptop_mapping_session.launch.py` in `ros2_ws/src/amr_bringup/launch/`), wiring it to `PhysicalMotionGate` (`FR3.4`) and `LaptopMappingService` (`laptop_status.sock` / ROS topics) while keeping the private ESP32-S3 C3 UDP link (`10.42.0.2:4210`) and shared secret (`amr_c3_key`) strictly internal to the host bridge.
- **Acceptance Criteria**:
  - *Given* the physical host launch profile runs with the web UI enabled, *when* an operator opens the UI on the laptop or phone over LAN, *then* map, pose, mode switching, and supervised manual driving route through `PhysicalMotionGate` while C3 credentials and raw UDP traffic remain completely unexposed to web clients.

#### FR6.4: Offline Release Archive Allowlist & Smoke Verification Parity (`Must-Have`)
- Update `scripts/release_archive.py` allowlists and build/packaging scripts so the new frontend source/build assets and ROS web gateway package are explicitly included, archived cleanly, and verified by offline smoke tests (`team-practices.md`, `code-structure.md`).
- **Acceptance Criteria**:
  - *Given* a release archive generated by `scripts/release_archive.py`, *when* extracted into an offline directory with no internet access, *then* all web gateway modules and compiled frontend static assets are present and pass offline startup smoke verification.

---

### FR7: Responsive Dark-Mode Single-Screen Utility UI & Accessibility (`Must-Have`)

The web UI shall deliver a focused, distraction-free operator experience across desktop and mobile devices (`scope-document.md`, `ID-17`).

#### FR7.1: Responsive Dark-Mode Single-Screen Layout (`Must-Have`)
- Implement a clean dark-mode utility theme with minimal visual framing and zero multi-page navigation or marketing chrome:
  - **Desktop/Laptop (`>= 1024 px`)**: top status header bar, dominant live 2D map viewport (`>= 65%` width), and a right-hand control rail housing ownership (`Take Control` / `Release Control`), context-aware session/mode controls (`Stop` / `Resume` / `Switch to Manual` / `Switch to Auto`), manual speed preset selector (`Slow` / `Normal`), 4-way D-pad, and `STOP` button.
  - **Phone/Tablet (`360 px`–`1023 px`)**: compact top status header, dominant upper 2D map viewport (`>= 55%` height), and bottom thumb-accessible control sheet with zero horizontal page scroll.
- **Acceptance Criteria**:
  - *Given* viewports at `360x740` (mobile portrait), `768x1024` (tablet), and `1440x900` (desktop), *when* rendered, *then* the map canvas, top badges, and control panel all remain visible with zero horizontal overflow or clipped buttons.

#### FR7.2: Practical WCAG 2.1 AA Accessibility Baseline (`Must-Have`)
- Enforce `>= 4.5:1` text contrast and `>= 3:1` UI component contrast on the dark theme.
- Enforce `>= 48x48 px` minimum touch target sizes on all interactive controls (`Forward`, `Reverse`, `Turn Left`, `Turn Right`, `STOP`, `Stop`, `Resume`, `Switch to Manual`, `Switch to Auto`, `Take Control`, `Release Control`, `Slow`/`Normal`, `Re-center on Robot`).
- Support full keyboard operability with visible focus outlines, semantic ARIA labels/roles, ARIA `polite`/`assertive` live regions for mode transitions and inhibit banners, and paired icon + text indicators so status is never conveyed by color alone.
- **Acceptance Criteria**:
  - *Given* a keyboard-only user tabbing through the interface, *when* navigating every control, *then* every interactive control receives a visible focus ring, announces its label and disabled/active state to assistive technology, and meets `>= 48x48 px` hit-target sizing.

---

## Non-Functional Requirements

### NFR1: Deadman Cutoff & Manual Command Safety Timing (`Must-Have`, Q4)
- Browser manual hold-heartbeat interval: `100 ms` (`±15 ms` jitter tolerance while held).
- Browser explicit stop emission latency: `<= 50 ms` from `pointerup`, `pointercancel`, `keyup`, `blur`, `visibilitychange`, control-lock loss, or `STOP` press.
- Host manual command lease timeout: `<= 300 ms` measured via monotonic clock (`time.monotonic()` / ROS steady clock), zeroing velocity immediately at deadline expiry (`>= 300 ms`).
- Physical C3 coordination: emit explicit C3 `STOP` upon release or host lease expiry before the `250 ms` ESP32-S3 drive watchdog trips `inhibited`, while renewing `DRIVE_PERMISSION` cleanly within the `500 ms` renewal cadence during active manual holds.
- End-to-end deadman command cutoff (from input release or network drop to zeroed velocity command at motion gate): `<= 350 ms` on local LAN.

### NFR2: Live Telemetry & 2D Map Refresh Responsiveness (`Must-Have`, Q4)
- Robot pose, mode, control ownership, and session/inhibit status updates: `>= 5 Hz` (`<= 200 ms` end-to-end update interval on local LAN).
- 2D occupancy grid updates: `>= 1 Hz` (`<= 1.0 s` end-to-end refresh latency on local LAN) during active discovery.
- UI main-thread input responsiveness: pointer/touch/keyboard input handlers respond in `<= 50 ms` even during occupancy grid redraws (e.g., offscreen canvas/bitmap rendering and throttled redraws).

### NFR3: Network Isolation, Offline Operation & Local Security (`Must-Have`, `C-01`, `C-03`, `C-04`, `C-07`)
- **100% Offline Runtime**: Zero external HTTP/HTTPS requests, zero external fonts/CDNs/analytics; enforce a strict Content Security Policy (`default-src 'self'`).
- **Network Plane Separation**: Keep ROS 2 DDS bound to `LOCALHOST` (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) and keep the physical ESP32-S3 C3 UDP socket (`4210`) + shared authentication key (`amr_c3_key`) strictly inaccessible from browser clients and redacted from all logs/responses.
- **Input Validation & Bounds**: Enforce strict JSON schema validation, numeric finiteness checks (`math.isfinite`), explicit API versioning (`/api/v1`, `/ws/v1`), and maximum WebSocket/HTTP message payload limits (`<= 64 KiB` client-to-host) so malformed or hostile local packets never crash the gateway or inject unsafe velocities.

### NFR4: Concurrency, State Consistency & Resource Overhead (`Must-Have`, Q5)
- Support at least `5` concurrent `Read-Only Viewing` browser tabs plus `1` `Controlling` tab simultaneously without degrading ROS 2 SLAM or motion control loops.
- Host gateway steady-state overhead on the Ubuntu 26.04 LTS Ryzen 7 8745HS laptop: `<= 10%` of one CPU core and `<= 256 MiB` RSS.
- Serialize all state mutations (`Take Control`, `Release Control`, `Stop`, `Resume`, `Switch to Manual`, `Switch to Auto`, stale-tab `3.0 s` revocation) under a single host lock with monotonic clocks and versioned state epochs so concurrent requests produce deterministic results with zero race conditions or status flapping.

### NFR5: Platform, Browser & Startup Diagnostics Compatibility (`Must-Have`, `C-02`, `C-07`)
- Host runtime targets Ubuntu 26.04 LTS (`x86_64`) matching the existing ROS 2 repository environment (`code-structure.md`), building reproducibly from a clean checkout with pinned frontend toolchain versions (lockfile committed, offline-buildable static bundle).
- Frontend supports current evergreen desktop Chrome/Chromium, Firefox, and mobile Chrome (Android) / Safari (iOS) from `360 px` to `1920+ px` viewports.
- Invalid CLI/launch configuration or missing static build directory fails fast at startup with a plain diagnostic naming the missing path or setting (`corner-checklist.md`).

### NFR6: Whole-Codebase Automated Test Coverage (`>= 90%`) & TDD Discipline (`Must-Have`, `team-practices.md`)
- Enforce fail-first TDD ordering across all newly added and modified production code.
- Maintain **`>= 90%` automated line/statement test coverage across the ENTIRE codebase** — covering:
  - Python packages (`ros2_ws/src/amr_*`, including the new local web gateway, `PhysicalMotionGate` manual mode, `LaptopMappingService` origin/pause/resume extensions, and launch/packaging tests),
  - Frontend JS/TS (`web-control-ui` unit, state-machine, canvas projection, deadman timer, keyboard/touch, and accessibility tests), and
  - C++ components (including `firmware/esp32_robot_controller` host C++ unit tests and any C++ ROS 2 packages).
- Coverage checks shall run reproducibly offline in local dev and CI without cloud dependencies.

### NFR7: Licensing & Budget Compliance (`Must-Have`, `C-08`, `C-09`, `C-11`)
- All newly introduced frontend and backend dependencies must be permissive open-source (MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, or ISC) at `\$0` direct monetary cost.
- Do not deeply fork Vizanti, ROSboard, or require proprietary/cloud services.

### NFR8: Structured Local Observability (`Should-Have`)
- Log all safety-relevant events on the host gateway with ISO 8601 UTC timestamps and monotonic durations: gateway startup + bound URLs, client connect/disconnect, `Take Control` / `Release Control` / takeover / `3.0 s` stale-tab revocation, `Stop` / `Resume` mapping session commands, `Switch to Manual` / `Switch to Auto` outcomes (including rejections and reasons), manual drive-lease expiries, and C3 `DRIVE_PERMISSION`/`STOP` lifecycle events.
- Never write secrets (`amr_c3_key`) or sensitive credentials to logs, URLs, or browser telemetry.

### NFR9: Physical Hardware Commissioning Safety Boundary (`Must-Have`, `team-practices.md`, `C-06`)
- Passing unit tests, frontend tests, integration tests, and Gazebo simulation verification proves software behavior only and shall never be represented as physical robot hardware commissioning sign-off.
- Physical manual-mode verification requires explicit supervised bench and low-speed floor commissioning steps separated from automated CI.

---

## Constraints

| ID | Constraint | Source |
|---|---|---|
| `C-01` | Preserve `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` isolation; never expose ROS 2 DDS discovery over Wi-Fi LAN. | `constraint-register.md`, `architecture.md` |
| `C-02` | Host runtime runs natively on the external Ubuntu 26.04 LTS operator laptop (`AMD Ryzen 7 8745HS, ~22 GiB RAM`). | `constraint-register.md`, `business-overview.md` |
| `C-03` | 100% local and offline runtime execution; zero cloud/AWS dependencies and zero runtime CDN/external asset fetches. | `constraint-register.md`, `team-practices.md` |
| `C-04` | Preserve private ESP32-S3 C3 UDP (`10.42.0.2:4210`) authentication (`amr_c3_key`) and never expose hardware transport directly to browsers. | `constraint-register.md`, `architecture.md` |
| `C-05` | Automatically reflect `Known Map` vs. `Discovering Map` with live robot pose without manual view toggles. | `intent-statement.md`, Q1 |
| `C-06` | Browser `STOP` is a software manual-drive stop only; never label it `EMERGENCY STOP`, and never equate simulation/software tests with physical hardware commissioning. | `constraint-register.md`, `team-practices.md` |
| `C-07` | Accessible from laptop/desktop and phone/tablet browsers over the same local Wi-Fi network without login walls. | `scope-document.md`, Q6 |
| `C-08` | `\$0` direct monetary budget; permissive open-source licenses only (MIT/Apache-2.0/BSD/ISC). | `scope-document.md` |
| `C-09` | Reuse permissive open-source primitives cleanly; no deep fork of Vizanti or ROSboard; JS/TS frontend build toolchain permitted alongside Python. | `scope-document.md`, `decision-log.md` |
| `C-10` | Maintain existing `CommandGate` hard velocity caps (`0.15 m/s` linear, `0.60 rad/s` angular) and `scripts/release_archive.py` offline packaging parity. | `architecture.md`, `team-practices.md` |
| `C-11` | Maintain `>= 90%` automated test coverage across the entire codebase (Python, JS/TS, C++) with TDD ordering. | `team-practices.md` |

---

## Corner-Case Coverage Matrix

Every applicable surface from `corner-checklist.md` was swept across the 5 request components (Map & Pose Renderer, Single-Tab Control Lock, Mode & Session Handoff, Deadman Manual Drive, Local Gateway & Packaging):

| Surface | Corner Condition | Resolution |
|---|---|---|
| **Formats & Numbers** | Invalid/zero grid dimensions (`width <= 0`, `resolution <= 0`), `NaN`/Inf velocities, unknown pose vs. `(0, 0)` | Settled in `FR1.2`, `FR1.3`, `FR4.3`, `FR5.1`, `NFR3` |
| **Time & Clocks** | Clock skew between browser and laptop, exact lease expiry boundaries, out-of-order drive packets | Settled via host monotonic clock (`NFR1`, `NFR4`), sequence ordering (`FR4.3`), and staleness badge (`FR5.1`) |
| **Concurrency & Sessions** | Two tabs clicking `Take Control` simultaneously, displaced tab sending late drive frame, stale/sleeping phone tab, double-clicking `Stop`/`Switch` | Settled via serialized host lock + monotonic `control_epoch` (`FR2.2`, `FR2.3`, `NFR4`), `3.0 s` auto-expiry (`FR2.4`), idempotent mode/session commands (`FR3.1`–`FR3.3`) |
| **Network & Services** | Wi-Fi drop while driving, host gateway restart mid-session, slow map frames starving input, version skew | Settled via `<= 300 ms` host lease + `<= 350 ms` cutoff (`NFR1`), capped backoff reconnect + full resync (`FR5.3`), offscreen/throttled map rendering (`NFR2`), versioned `/api/v1` & `/ws/v1` (`FR6.1`, `NFR3`) |
| **Screens & Input** | Loading vs. empty (`No Map Loaded`) vs. error states, opposing keys (`W+S`), sticky keys on tab blur/screen lock, XSS/long inhibit text, mobile touch scrolling during D-pad hold | Settled in `FR1.1`, `FR4.1`, `FR4.3`, `FR5.2`, `FR7.1`, `FR7.2` |
| **Build, Config & Files** | Missing built static assets, port already in use, invalid `--host`/`--port`, missing files in offline release archive | Settled in `FR6.1`, `FR6.4`, `NFR5` |
| **Identity & Multi-Tenancy** | Per-user login, RBAC, multi-tenant isolation, GDPR retention | Explicitly **Out of Scope** (`EX-03`) for trusted local-LAN single-team deployment |

---

## Assumptions

1. **Trusted Local Wi-Fi Network Boundary** — The operator laptop and operator phones/tablets share a private local Wi-Fi network without hostile internet exposure, justifying zero login wall in v1 (`scope-document.md`). *Validation owner*: Robot Operator / Product Owner.
2. **Existing `LaptopMappingService` IPC Supports Pause/Resume & Origin Extension** — `laptop_mapping_node.py` already manages `pause`, `resume`, `status_snapshot()`, and `OccupancyGrid.origin` internally, so exposing `origin` in `visualization_snapshot()` and routing web `Stop`/`Resume` through the same service requires additive changes rather than replacing SLAM (`architecture.md`, `code-structure.md`). *Validation owner*: Developer during Domain & Contract Design.
3. **Stationary Detection Source Is Available in Both Profiles** — Simulation odometry/command state and physical ESP32-S3 telemetry (`PhysicalRobotAdapter` / `/odom`) provide sufficient velocity feedback to evaluate stationarity deterministically before mode switching or multi-tab takeover. *Validation owner*: Architect during Domain Design.
4. **No Firmware Protocol Redesign Required for Supervised Manual Mode** — Existing ESP32-S3 C3 `DRIVE_PERMISSION`, `DRIVE`, and `STOP` frames (`controller.hpp`) can support supervised manual driving purely from host-side `PhysicalMotionGate` lifecycle management without altering onboard firmware wire formats. *Validation owner*: Architect / Developer during Contract Design (if firmware changes prove necessary, they will be scoped cleanly and covered under `>= 90%` C++ unit tests).
5. **Pre-Built Static Frontend Bundle Served by Host Gateway** — Node/JS/TS tooling runs at build and test time only; runtime execution on the operator laptop serves compiled static files directly from the Python gateway with no Node dev server required in production or offline archives. *Validation owner*: Developer during Units Generation.

---

## Out of Scope

1. **Browser Map Session Creation & Saved-Map CRUD (`EX-01`, narrowed by Q2)** — Creating new maps (`create-map`), selecting saved maps (`select-map`), renaming/deleting saved maps, and starting a brand-new autonomous session remain in `laptop_mapping_operator` CLI. (Only `Stop` and `Resume` on an already-active mapping session are in scope for the web UI per Q2.)
2. **Click-to-Navigate Goals & Interactive Map Editing (`EX-02`)** — No click-on-map autonomous waypoint navigation, keep-out zone drawing, or manual occupancy map editing in v1.
3. **Authentication, User Accounts, Cloud & Remote Internet Access (`EX-03`)** — No login screens, RBAC, TLS/VPN/cloud relay, AWS deployment, or remote internet control in v1.
4. **Rich Diagnostics, Camera Feeds & 3D Visualization (`EX-04`)** — No live video streams, 3D WebGL/URDF views, battery/motor electrical charts, or full ROS topic/parameter editors in v1.
5. **Physical Bumper Hardware Commissioning (`EX-05`)** — Physical hardware commissioning and bumper wiring sign-off remain separate from v1 software delivery (`NFR9`).

---

## Open Questions

1. **Exact Stationary Velocity Threshold Constants (`v_eps`, `w_eps`)**: To be finalized during Domain/Contract Design based on real simulation odometry noise and physical ESP32-S3 encoder quantization (e.g., `|v| <= 0.01 m/s` and `|w| <= 0.05 rad/s` for `>= 250 ms`), ensuring neither false stationary rejections from sensor jitter nor unsafe switches while rolling.
2. **Exact Physical `DRIVE_PERMISSION` Transition Timing Between Manual Holds**: To be finalized during Contract Design — specifically whether `PhysicalMotionGate` holds a renewable `DRIVE_PERMISSION` session across short idle pauses while remaining in `manual` mode (sending zero `DRIVE` or explicit `STOP` immediately on release) versus acquiring a fresh `DRIVE_PERMISSION` on each directional press, minimizing latency while guaranteeing the `250 ms` firmware watchdog never trips `inhibited`.
3. **Frontend Build Stack Selection**: Confirm exact lightweight permissive-OSS frontend libraries (e.g., React/Preact/Svelte/TypeScript + Vite + Vitest, HTML5 2D Canvas) during Domain Design / Technical Stack selection within the `\$0` and `>= 90%` coverage constraints.
