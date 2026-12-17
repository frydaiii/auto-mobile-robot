# Low-Fidelity Wireframes & Information Architecture — Web Control UI

## 1. Design Grounding & Upstream Alignment

These rough concept wireframes translate the approved product vision and scope boundaries into a concrete single-screen operator experience across desktop/laptop and phone/tablet viewports. They are grounded in:

- **Intent Statement**: `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`) — single browser screen replacing separate terminal keyboard commands and desktop visualization windows across simulation and physical floor runs.
- **Scope Definition**: `scope-document.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-document.md`) — Must-Have v1 capabilities (unified simulation and physical session entry, Known vs. Discovering 2D map and pose view, stationary mode switching, deadman manual driving, and multi-tab viewing with single-tab control ownership), conditional secondary items, and strict v1 exclusions.
- **Intent Backlog**: `intent-backlog.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/intent-backlog.md`) — prioritized proto-Units `PU-01` through `PU-07` and deferred exclusions `EX-01` through `EX-04`.
- **Confirmed UX & Layout Decisions**: `rough-mockups-questions.md` (`[Q1]`–`[Q6]`, consolidated summary confirmed as `Looks correct`).

---

## 2. Glossary of UI & Operator Terms

| Term | Plain-Language Meaning |
| --- | --- |
| **Docked Map-Dominant Layout** | A single-screen layout (`[Q1 A]`) where a compact status header stays pinned at the top, the 2D map fills the main workspace, and controls sit in a right-hand dock on desktop/tablet landscape or a thumb-reachable bottom dock on phone portrait. |
| **Read-Only Viewing Entry** | The safe initial state (`[Q4 A]`) when any browser tab opens: live map, pose, and status are visible immediately, while mode switching and driving stay locked until the operator deliberately selects **Take Control**. |
| **D-Pad Deadman Controls** | Four discrete hold-to-move direction buttons (`Forward`, `Reverse`, `Turn Left`, `Turn Right`) plus a large **Stop** button (`[Q2 A]`): releasing a button, tapping Stop, pressing `Spacebar`, or losing tab focus halts motion immediately. |
| **Auto-Follow with Pan Override** | Map camera behavior (`[Q3 A]`) that keeps the moving robot centered by default, pauses auto-centering when the operator pans or zooms manually, and highlights **Re-center on Robot** to snap back and resume tracking. |
| **Non-Color-Only Status Badge** | A clean dark-mode badge (`[Q5 X]`, `[Q6 A]`) that pairs an explicit text label and distinct icon/border shape with contrast-compliant styling so status is clear even under indoor glare or color-vision differences. |

---

## 3. Information Architecture & Visual Hierarchy

Because v1 intentionally eliminates multi-page navigation, login screens, map-file managers, and multi-panel dashboard builders (`intent-statement.md`, `scope-document.md`, `EX-01`–`EX-04`), the information architecture consists of **one flat application view** divided into three persistent regions ordered by operator scan priority:

1. **Region 1 — Persistent Status Bar (`header` landmark, highest scan priority)**
   - **Connection Health Badge**: `Online` / `Connecting` / `Connection Lost` (icon + text).
   - **Map State Badge (`PU-03`)**: `Known Map (Localizing)` vs. `Discovering Map (Live Mapping)` vs. `No Active Map` (distinct icon + text + border treatment).
   - **Operating Mode Badge (`PU-04`)**: `Manual Mode (Drive Ready)` vs. `Autonomous Mode (Drive Locked)` (icon + text).
   - **Control Ownership Badge (`PU-02`, `[Q4 A]`)**: `Viewing Only` vs. `Controlling Tab` vs. `Controlled by Another Tab`.
   - **Conditional Inhibit Notice (`PU-07`, `Could Have`)**: Compact plain-language reason banner shown only when host motion or mode switching is inhibited (for example, robot moving during mode-switch attempt or host safety fault latched).
2. **Region 2 — Primary 2D Map & Pose Workspace (`main` landmark, dominant visual area)**
   - High-contrast 2D occupancy canvas displaying free floor, obstacles/walls, unknown space (during discovery), and the robot's current position and heading indicator (`PU-03`).
   - Lightweight floating map viewport toolbar: `Zoom In`, `Zoom Out`, and `Re-center on Robot` (showing `Following Robot` when centered vs. highlighted `Re-center on Robot` when manual pan/zoom paused auto-follow per `[Q3 A]`).
3. **Region 3 — Docked Operator Control Panel (`nav` / control region landmark; right dock on desktop/tablet landscape, bottom dock on mobile portrait)**
   - **Control Ownership Action (`PU-02`, `[Q4 A]`)**: Prominent `Take Control` action when in Read-Only Viewing state (enabled when stationary), or `Release Control` when this tab holds ownership.
   - **Stationary Mode Switch (`PU-04`)**: Clear `Switch to Manual` / `Switch to Autonomous` action (enabled only when this tab holds control and the robot is stationary).
   - **Deadman Driving Pad & Stop (`PU-05`, `[Q2 A]`)**: Discrete 4-direction hold-to-move D-pad (`Forward`, `Turn Left`, `Reverse`, `Turn Right`) with desktop keyboard hold legend (`W/A/S/D` or Arrow keys + `Spacebar` Stop), paired with an extra-large, always-prominent **STOP** target.
   - **Conditional Speed Preset Slot (`PU-06`, `Should Have`)**: Compact `Slow / Standard` manual speed ceiling selector included only if low-complexity criteria in `scope-document.md` are met.

### Visual Theme & Ergonomic Rules (`[Q5 X]`, `[Q6 A]`)
- **Theme**: Clean dark-mode utility theme with minimal framing (`[Q5 X]`) so the 2D map and critical status badges stand out cleanly without heavy borders or visual clutter.
- **Contrast & Non-Color Signaling**: WCAG 2.1 AA contrast ratios (at least `4.5:1` for text, at least `3:1` for interactive controls and graphical indicators) with paired icon + text labels on every status pill (`[Q5 X]`, `[Q6 A]`).
- **Touch & Keyboard Targets**: Minimum `48x48 px` touch targets with `8 px` spacing on all buttons, enlarged full-width or extra-tall target for **STOP**, and visible keyboard focus outlines across every control (`[Q6 A]`).

---

## 4. Low-Fidelity Concept Wireframes Across Required Screen States

### 4.1 Screen State 1 — Safe Default Entry: Read-Only Viewing (Desktop / Laptop Landscape)

Every newly opened browser tab starts in Read-Only Viewing mode (`[Q4 A]`), displaying the active session's Known Map or Discovering Map while keeping mode switching and driving disabled until the operator clicks **Take Control**.

```
+----------------------------------------------------------------+
| HOST ONLINE | KNOWN MAP | MODE AUTONOMOUS | VIEWING ONLY       |
+------------------------------------------+---------------------+
|  2D MAP CANVAS   AUTO FOLLOW ON          | CONTROL OWNERSHIP   |
|  +----------------------------+          | STATE VIEWING ONLY  |
|  |  KNOWN FLOOR PLAN          |          | +-----------------+ |
|  |             ^              |          | |  TAKE CONTROL   | |
|  |            /R\  ROBOT POSE |          | +-----------------+ |
|  |                            |          | MODE LOCKED         |
|  +----------------------------+          | DRIVE PAD DISABLED  |
|  ZOOM +   ZOOM -   FOLLOWING             | KEYBOARD INACTIVE   |
+------------------------------------------+---------------------+
```

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console title, visually compact in header), `h2` (2D Map Workspace), and `h2` (Operator Controls); primary landmarks are `header` (status bar) and `main` (map canvas plus docked control region); keyboard entry point lands first on a skip-to-controls link and then focuses **Take Control** (`Enter` or `Space` to claim control when stationary).

---

### 4.2 Screen State 2A — Active Manual Control on Desktop / Tablet Landscape (`Controlling Tab` + `Manual Mode`)

Once the operator claims control (`[Q4 A]`) and switches to `Manual Mode` while stationary (`PU-04`), the discrete D-pad, keyboard hold shortcuts, and oversized **STOP** button become active (`[Q2 A]`). Here the operator has panned the map manually, highlighting **RECENTER** (`[Q3 A]`).

```
+----------------------------------------------------------------+
| HOST ONLINE | DISCOVERING MAP | MODE MANUAL | CONTROLLING TAB  |
+------------------------------------------+---------------------+
|  2D LIVE MAP     FOLLOW PAUSED           | +-----------------+ |
|  +----------------------------+          | |  RELEASE CTRL   | |
|  |  UNMAPPED    ^             |          | +-----------------+ |
|  |  FRONTIER   /R\            |          | | SWITCH TO AUTO  | |
|  |  GROWING                   |          | +-----------------+ |
|  +----------------------------+          |       +----+        |
|  ZOOM +   ZOOM -   RECENTER NOW          |       | ^  |        |
|                                          |  +----+----+----+   |
|  HOLD WASD OR ARROWS TO DRIVE            |  | <  | v  | >  |   |
|  RELEASE OR SPACEBAR TO STOP             |  +----+----+----+   |
|  OPTIONAL SPEED  SLOW / NORMAL           | +-----------------+ |
|                                          | |      STOP       | |
|                                          | +-----------------+ |
+------------------------------------------+---------------------+
```

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console), `h2` (Live Discovering Map), and `h2` (Manual Drive Controls); primary landmarks are `header` (status badges) and `main` (map workspace and active control dock); keyboard entry point prioritizes the **STOP** action (`Spacebar` global shortcut while controlling) followed by D-pad/mode controls with visible focus rings and `W/A/S/D` or Arrow hold bindings.

---

### 4.3 Screen State 2B — Active Manual Control on Phone Portrait (Thumb-Reachable Bottom Dock)

On mobile portrait screens during supervised indoor floor walks (`intent-statement.md`, `[Q1 A]`), the map stays dominant in the upper viewport while the discrete D-pad and full-width **STOP** bar dock at the bottom within comfortable thumb reach.

```
+------------------------------------+
| ONLINE | DISCOVERING | MODE MANUAL |
| CONTROL HELD BY THIS PHONE TAB     |
+------------------------------------+
|  2D LIVE DISCOVERING MAP           |
|  +------------------------------+  |
|  |  GROWING FRONTIER   ^        |  |
|  |                    /R\       |  |
|  |  ZOOM +  ZOOM -   FOLLOWING  |  |
|  +------------------------------+  |
+------------------------------------+
|  +--------------+ +--------------+ |
|  | SWITCH AUTO  | | RELEASE CTRL | |
|  +--------------+ +--------------+ |
|             +--------+             |
|             |  FWD ^ |             |
|    +--------+--------+--------+    |
|    | < LEFT |  REV v | RIGHT >|    |
|    +--------+--------+--------+    |
|  +------------------------------+  |
|  |       EMERGENCY STOP         |  |
|  +------------------------------+  |
+------------------------------------+
```

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console), `h2` (Map View), and `h2` (Thumb Drive Dock); primary landmarks are `header` (compact two-row mobile status bar) and `main` (map canvas and bottom control dock); keyboard/switch entry point focuses **EMERGENCY STOP** first, with all touch targets sized at or above `48x48 px` (`64 px` height on **EMERGENCY STOP**).

---

### 4.4 Screen State 3 — Loading / Connecting State

Shown briefly on initial load while connecting to the local laptop gateway over local Wi-Fi (`[Q6 A]`), keeping controls fail-closed until live state arrives.

```
+----------------------------------------------------------------+
| CONNECTING TO HOST | MAP PENDING | MODE UNKNOWN | LOCKED       |
+------------------------------------------+---------------------+
|  2D MAP WORKSPACE                        | OPERATOR CONTROLS   |
|  +----------------------------+          |                     |
|  |                            |          | WAITING FOR LIVE    |
|  |   CONNECTING TO LOCAL      |          | ROBOT SESSION       |
|  |   ROBOT HOST GATEWAY       |          |                     |
|  |                            |          | ALL CONTROLS        |
|  +----------------------------+          | LOCKED FAIL SAFE    |
+------------------------------------------+---------------------+
```

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console) and `h2` (Connecting to Robot Host); primary landmarks are `header` and `main`; keyboard entry point lands on the connection status summary with no active motion controls focusable until host state is verified.

---

### 4.5 Screen State 4 — Empty State: Connected to Host, Waiting for Active Mapping Session

Because v1 keeps session creation and saved-map file selection in the existing terminal CLI (`scope-document.md`, `EX-01`), an operator who opens the browser before starting a simulation or physical mapping session sees a clear, actionable empty state rather than a blank canvas (`[Q6 A]`).

```
+----------------------------------------------------------------+
| HOST ONLINE | NO ACTIVE MAP | MODE STANDBY | VIEWING ONLY      |
+------------------------------------------+---------------------+
|  2D MAP WORKSPACE                        | OPERATOR CONTROLS   |
|  +----------------------------+          |                     |
|  |  NO ACTIVE ROBOT SESSION   |          | CONTROLS UNAVAILABLE|
|  |                            |          | UNTIL A SESSION IS  |
|  |  START SIMULATION OR       |          | RUNNING ON HOST     |
|  |  PHYSICAL SESSION ON HOST  |          |                     |
|  |  TO VIEW MAP AND DRIVE     |          |                     |
|  +----------------------------+          |                     |
+------------------------------------------+---------------------+
```

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console) and `h2` (No Active Robot Session); primary landmarks are `header` and `main`; keyboard entry point lands on the empty-state guidance region explaining how to start a session on the host laptop.

---

### 4.6 Screen State 5 — Error & Partial / Inhibited States (`Connection Lost`, `Controlled by Another Tab`, `Motion Inhibited`)

Covers wireless drops during floor walks (`C-02`, `F-R01`), multi-device viewing when another device holds control (`[Q4 A]`), and stationary-switch rejection or host inhibits (`PU-04`, `PU-07`, `[Q6 A]`).

```
+----------------------------------------------------------------+
| CONNECTION LOST | LAST KNOWN MAP | DRIVE CUTOFF | RECONNECTING |
+----------------------------------------------------------------+
| ALERT  WIFI LINK LOST  DEADMAN STOP TRIGGERED  AUTO RETRYING   |
+------------------------------------------+---------------------+
|  2D MAP CANVAS   STALE DATA              | +-----------------+ |
|  +----------------------------+          | |      STOP       | |
|  |  DIMMED LAST MAP SNAPSHOT  |          | +-----------------+ |
|  |             ^              |          | DRIVE PAD LOCKED    |
|  |            /R\  LAST POSE  |          | MODE SWITCH LOCKED  |
|  +----------------------------+          | RECLAIM CTRL AFTER  |
|  LAST UPDATED 3 SECONDS AGO              | LINK RECOVERS       |
+------------------------------------------+---------------------+
```

**Partial / Multi-Tab & Inhibit Sub-States (`[Q4 A]`, `PU-04`, `PU-07`)**:
- **Another Tab Holds Control (`Controlled by Another Tab`)**: Live map and pose continue updating at full speed; status badge reads `Viewing Only — Controlled by Another Tab`. **Take Control** is enabled only when the robot is stationary (disabled with plain label `Wait Until Robot Stops to Take Control` while moving).
- **Mode Switch Rejected While Moving (`PU-04` / Optional `PU-07` Inhibit Banner)**: If the robot is still moving when a mode switch is requested, the switch is blocked and an inline banner states `Stop the robot completely before switching modes`.
- **Reconnect Safety Reset**: After any Wi-Fi drop or tab focus loss (`C-02`), active motion halts immediately and the tab returns to a safe non-driving state so motion never resumes unexpectedly upon reconnection.

**Accessibility note**: Heading hierarchy uses `h1` (Operator Console), `h2` (Connection or Inhibit Alert), and `h2` (Last Known Map Snapshot); primary landmarks are `header` (status and alert banner) and `main` (stale-badged map and locked control dock); keyboard entry point focuses the **STOP** / alert recovery control with explicit text timestamps (`Last updated X seconds ago`) rather than color dimming alone.

---

## 5. Responsive Breakpoint & Ergonomic Rules

| Viewport Tier | Width Range | Layout & Control Adaptation (`[Q1 A]`, `[Q2 A]`, `[Q6 A]`) |
| --- | --- | --- |
| **Phone Portrait** | `320 px` – `767 px` | Compact two-line top status header; upper 55–60% 2D map canvas with bottom-corner zoom/re-center buttons; lower 40–45% thumb dock with stationary mode/ownership buttons, discrete 4-way D-pad (`>=48x48 px` each), and full-width bottom **STOP** bar. |
| **Phone Landscape / Compact Tablet** | `768 px` – `1023 px` | Single-row top status header; left 65% 2D map canvas; right 35% docked control column keeping D-pad and **STOP** reachable by right thumb without covering map content. |
| **Desktop / Laptop** | `1024 px`+ | Single-row top status header; left 70–75% 2D map canvas; right 25–30% docked control panel displaying ownership status, stationary mode switch, D-pad with visible `WASD` / Arrow + `Spacebar` shortcut hints, and oversized **STOP** button. |

---

## 6. Assumptions & Open Questions

Upstream assumptions from `scope-document.md` and `intent-backlog.md` remain explicitly marked as unverified until Inception and Construction:

- **`[assumption]` Mobile Wi-Fi latency & touch-release responsiveness (`F-A01`)**: Assumed local Wi-Fi latency supports responsive visual feedback and sub-second deadman stopping from mobile browsers; exact heartbeat and stale-data thresholds will be set in Inception Requirements and NFR stages.
- **`[assumption]` Mobile canvas rendering smoothness (`F-A02`, `V-03`)**: Assumed 2D map pan/zoom and auto-follow (`[Q3 A]`) remain smooth on standard phone browsers during active discovery without taxing the Ubuntu host laptop.
- **`[hypothesis]` Single-screen dark-mode utility simplicity (`F-A03`)**: Hypothesized that this minimal-framing single-screen layout (`[Q1 A]`, `[Q5 X]`) satisfies all v1 manual driving and map-awareness needs with lower maintenance than adapting a multi-panel robotics dashboard; component interaction specs will be detailed in Refined Mockups (Stage 2.5).

---

## 7. Sources

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- `scope-document.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-document.md`)
- `intent-backlog.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/intent-backlog.md`)
- `feasibility-assessment.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/feasibility-assessment.md`)
- `constraint-register.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/constraint-register.md`)
- `rough-mockups-questions.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/rough-mockups/rough-mockups-questions.md` — confirmed `[Q1 A]`, `[Q2 A]`, `[Q3 A]`, `[Q4 A]`, `[Q5 X]`, `[Q6 A]`)
