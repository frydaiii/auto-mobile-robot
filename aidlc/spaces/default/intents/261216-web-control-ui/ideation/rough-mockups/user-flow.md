# Operator User Flows — Web Control UI

## 1. Purpose & Upstream Grounding

This document defines the primary and exception user flows for the single-screen **Web Control UI** across laptop/desktop and phone/tablet browsers. It complements `wireframes.md` and traces directly to:

- **Intent Statement**: `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- **Scope Definition**: `scope-document.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-document.md`)
- **Intent Backlog**: `intent-backlog.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/intent-backlog.md` — proto-Units `PU-01` through `PU-07` and exclusions `EX-01` through `EX-04`)
- **Confirmed UX Answers**: `rough-mockups-questions.md` (`[Q1]`–`[Q6]`, consolidated summary confirmed as `Looks correct`)

---

## 2. Core End-to-End Operator Flow Diagram

Per `rough-mockups.md` and `stage-protocol.md` ASCII and Mermaid diagram standards, the end-to-end operator journey is shown below in both basic ASCII and Mermaid flowchart form:

```
+--------------------------------------------+
| OPERATOR OPENS LOCAL WEB URL ON BROWSER    |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| CONNECTS TO LOCAL LAPTOP HOST GATEWAY      |
| TAB OPENS IN SAFE READ ONLY VIEWING STATE  |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| DISPLAYS KNOWN MAP OR LIVE DISCOVERING MAP |
| AUTO FOLLOWS ROBOT POSE BY DEFAULT         |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| OPERATOR SELECTS TAKE CONTROL WHEN STOPPED |
| THIS TAB BECOMES SOLE CONTROLLING TAB      |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| IF MODE IS AUTONOMOUS AND ROBOT STOPPED    |
| OPERATOR SELECTS SWITCH TO MANUAL MODE     |
+--------------------------------------------+
                      |
                      v
+--------------------------------------------+
| HOLDS D PAD OR WASD / ARROWS TO DRIVE      |
| RELEASES INPUT OR HITS STOP TO HALT        |
+--------------------------------------------+
```

```mermaid
flowchart TD
  Open["Operator opens local web URL on desktop or phone browser"] --> Connect{"Host session active?"}
  Connect -- "No active session yet" --> EmptyState["Show Waiting for Active Session guidance (Read-Only, controls locked)"]
  Connect -- "Active session connected" --> ViewOnly["Enter safe Read-Only Viewing state: show Known Map or Discovering Map + live pose (auto-follow ON)"]
  ViewOnly --> PanCheck{"Operator pans or zooms map?"}
  PanCheck -- "Yes" --> PauseFollow["Pause auto-follow and highlight Re-center on Robot button"]
  PauseFollow --> Recenter["Tap Re-center on Robot -> snap to pose and resume auto-follow"]
  PanCheck -- "No" --> WantControl{"Operator wants to drive or switch mode?"}
  Recenter --> WantControl
  WantControl -- "No (monitoring only)" --> ViewOnly
  WantControl -- "Clicks/taps Take Control" --> StationaryCheck1{"Is robot stationary?"}
  StationaryCheck1 -- "No (moving)" --> BlockTakeover["Keep Viewing Only and show Wait Until Robot Stops notice"]
  StationaryCheck1 -- "Yes" --> GrantControl["Assign exclusive Control Ownership to this tab (other open tabs become Viewing Only)"]
  GrantControl --> ModeCheck{"Active mode == Manual?"}
  ModeCheck -- "No (Autonomous)" --> SwitchManual["Operator clicks/taps Switch to Manual while stationary"]
  SwitchManual --> StationaryCheck2{"Is robot stationary?"}
  StationaryCheck2 -- "No" --> BlockSwitch["Reject mode switch and show Stop Robot Before Switching notice"]
  StationaryCheck2 -- "Yes" --> DriveReady["Manual Mode active: unlock D-pad + WASD/Arrow hold shortcuts + large STOP"]
  ModeCheck -- "Yes" --> DriveReady
  DriveReady --> HoldDrive["Operator holds D-pad button or WASD/Arrow key -> robot moves while held"]
  HoldDrive --> Cutoff["Input released, STOP/Spacebar pressed, tab loses focus, or Wi-Fi drops -> robot stops in < 1s"]
```
<!-- Text fallback: Operator opens the local web URL on a desktop or mobile browser. If no host session is running yet, the screen displays the Waiting for Active Session empty state with controls locked. When an active session is connected, every tab opens in safe Read-Only Viewing state showing either the Known Map or live Discovering Map with auto-follow centered on the robot (manual pan/zoom pauses auto-follow until Re-center on Robot is selected). To intervene, the operator selects Take Control; once stationary, exclusive control transfers to this tab while other tabs remain Viewing Only. If in Autonomous mode, the operator selects Switch to Manual while stationary. Once Manual Mode is active, holding a D-pad direction or WASD/Arrow key drives the robot, and releasing input, pressing STOP/Spacebar, losing tab focus, or losing Wi-Fi halts the robot within a fraction of a second. -->

---

## 3. Detailed User Flow Specifications

### Flow 1 — Open Browser & Observe Known Map vs. Discovering Map (`PU-02`, `PU-03`, `[Q1 A]`, `[Q3 A]`, `[Q4 A]`)
- **Persona**: Solo builder / robot operator (`intent-statement.md`).
- **Trigger**: Operator launches the unified simulation or physical laptop session (`[Q1 C]` in `scope-document.md`) and opens the local web URL on a laptop, tablet, or phone browser.
- **Steps**:
  1. `Loading / Connecting view` -> browser connects locally over LAN/Wi-Fi with zero login screen (`C-09`) -> transitions to `Read-Only Viewing` screen (`[Q4 A]`).
  2. `Status Bar & Map Workspace` -> system inspects active host session state (`C-05`) -> badges and renders either **Known Map (Localizing)** with the saved floor plan and live robot pose, or **Discovering Map (Live Mapping)** with the growing occupancy grid and live robot pose.
  3. `Auto-Follow Viewport` -> robot moves (under autonomous session or another controlling tab) -> map viewport smoothly tracks the robot at center by default (`[Q3 A]`).
  4. `Manual Pan / Zoom Override` -> operator drags or pinches/scrolls to inspect another room -> auto-follow pauses immediately and the **Re-center on Robot** button highlights (`[Q3 A]`).
  5. `Resume Follow` -> operator taps/clicks **Re-center on Robot** -> viewport snaps back to the robot's live pose and resumes auto-following.
- **Success Outcome**: Operator immediately distinguishes Known Map localization from live Discovering Map progress on desktop or mobile without opening desktop visualization windows.
- **Error & Edge Paths**:
  - *Host reachable, no session started yet* -> displays `No Active Robot Session` empty state (`wireframes.md` State 4) explaining that sessions are started via the host terminal CLI in v1 (`EX-01`).
  - *Host unreachable or Wi-Fi drops* -> displays `Connection Lost` banner (`wireframes.md` State 5) with dimmed last-known map, explicit `Last updated X seconds ago` label, and automatic reconnection polling.

---

### Flow 2 — Claim & Transfer Single-Tab Control Ownership (`PU-02`, `[Q4 A]`)
- **Persona**: Solo robot operator switching between a desk laptop browser and a handheld phone browser during a floor run.
- **Trigger**: Operator wants to unlock mode switching or manual driving on the device currently in hand.
- **Steps**:
  1. `Read-Only Viewing tab` -> operator sees `Viewing Only` badge (or `Controlled by Another Tab` if their laptop tab already claimed control) and mode/drive controls disabled -> selects **Take Control**.
  2. `Stationary Verification` -> host verifies robot is stationary -> grants exclusive control ownership to this tab and immediately transitions any previous controlling tab back to `Viewing Only`.
  3. `Voluntary Release` -> when finished intervening, operator selects **Release Control** (or closes/locks the device) -> tab returns to `Viewing Only` and any active motion halts first.
- **Success Outcome**: Multiple tabs/devices monitor the live map simultaneously while zero conflicting drive or mode commands can originate from two tabs at once.
- **Error & Edge Paths**:
  - *Robot is currently moving when second tab taps Take Control* -> takeover is refused; status feedback states `Wait until the robot stops before taking control`.
  - *Controlling tab disconnects or closes* -> host halts any manual motion immediately and releases the ownership lock so another stationary tab can claim control.

---

### Flow 3 — Stationary Operating Mode Switch (`Autonomous` <-> `Manual`, `PU-04`)
- **Persona**: Solo robot operator holding active tab control.
- **Trigger**: Operator wants to switch from `Autonomous` mode into `Manual` mode to drive, or back to `Autonomous` mode after manual positioning.
- **Steps**:
  1. `Controlling Tab (Autonomous Mode)` -> status bar shows `Autonomous Mode (Drive Locked)` and D-pad / keyboard driving are visually disabled (`C-03`) -> operator selects **Switch to Manual**.
  2. `Host Stationary Check` -> host confirms zero motion across simulation or physical profile (`PU-01`, `C-04`) -> transitions session mode to `Manual Mode`.
  3. `Drive Controls Unlocked` -> status badge updates to `Manual Mode (Drive Ready)` and the D-pad plus `WASD` / Arrow hold bindings become active.
  4. `Return to Autonomous` -> operator releases drive input so robot is stationary -> selects **Switch to Autonomous** -> host locks manual driving admission and UI disables D-pad immediately.
- **Success Outcome**: Clean mode handoff directly from the browser across both simulation and physical workflows without terminal mode commands.
- **Error & Edge Paths**:
  - *Mode switch requested while robot is moving* -> host rejects transition (`F-R02`); UI keeps prior mode badge and surfaces plain-language feedback (`Stop the robot completely before switching modes`).

---

### Flow 4 — Deadman Hold-to-Move Manual Driving & Immediate Stop (`PU-05`, `[Q2 A]`, `[Q6 A]`)
- **Persona**: Solo robot operator driving in simulation at a laptop or walking beside the physical robot with a phone.
- **Trigger**: Controlling tab is in `Manual Mode (Drive Ready)`.
- **Steps**:
  1. `Hold Directional Input` -> operator presses and holds one of the four discrete D-pad buttons (`Forward`, `Reverse`, `Turn Left`, `Turn Right`) by touch/pointer, or holds `W/A/S/D` or an Arrow key on desktop (`[Q2 A]`) -> active direction highlights and robot moves smoothly while held (respecting optional `PU-06` Slow/Standard speed preset if present).
  2. `Normal Deadman Release` -> operator lifts finger, releases mouse button, or releases key -> browser immediately stops renewal and transmits explicit zero velocity -> robot halts within a fraction of a second (`C-02`).
  3. `Explicit Emergency Stop` -> operator taps the oversized **STOP** button or presses `Spacebar` at any moment -> immediate zero-velocity stop command overrides any held directional input (`[Q2 A]`).
- **Success Outcome**: Predictable, low-error indoor manual driving from either mobile touch or desktop keyboard without sticky cruise risk.
- **Error & Edge Paths**:
  - *Browser tab loses focus, user switches apps, or phone screen locks mid-hold (`C-02`, `F-R01`)* -> browser immediately cuts active hold state and sends zero velocity, backed by host short command-lease expiry halting the robot automatically.
  - *Local Wi-Fi drops mid-drive (`C-02`, `F-R01`)* -> host lease expires within a fraction of a second and zeroes robot velocity; browser displays `Connection Lost` (`wireframes.md` State 5) and resets controls to safe non-driving state so motion cannot resume automatically when Wi-Fi recovers.
  - *Drive input attempted outside `Manual Mode` (`C-03`)* -> UI buttons/keys are inert AND host rejects any out-of-mode drive packet.

---

## 4. Flow-to-Scope Consistency & Measurable UX Targets

| UX Criterion | Target | Trace |
| --- | --- | --- |
| **Steps to view live Known/Discovering map** | `0` clicks after opening URL (immediate safe Read-Only view) | `intent-statement.md`; `[Q4 A]` |
| **Steps to enter manual driving from fresh tab** | `1` tap (`Take Control`) if already in `Manual Mode`, or `2` taps (`Take Control` -> `Switch to Manual`) when stationary in `Autonomous Mode` | `scope-document.md`; `[Q4 A]` |
| **Steps to trigger immediate Stop** | `0` extra steps — releasing held input OR `1` tap/key (`STOP` / `Spacebar`) from anywhere in controlling state | `scope-document.md` `C-02`; `[Q2 A]` |
| **Touch & accessibility ergonomics** | `>=48x48 px` touch targets (`>=64 px` height mobile **STOP**), WCAG 2.1 AA contrast, visible keyboard focus, non-color-only text + icon badges | `rough-mockups-questions.md` `[Q5 X]`, `[Q6 A]` |
| **Scope discipline check** | Zero out-of-scope flows introduced (no browser map-file CRUD, no click-to-navigate goals, no login screens, no camera/3D views) | `scope-document.md`; `intent-backlog.md` (`EX-01`–`EX-04`) |

---

## 5. Assumptions & Open Questions

Preserved upstream unverified assumptions (`F-A01` local Wi-Fi latency supporting sub-second stop feedback, `F-A02` mobile/laptop rendering headroom during active discovery, `F-A03` single-screen maintenance hypothesis, and `F-A04` supervised flat-floor physical operation without physical bumpers) carry forward unchanged into Inception and Construction validation.

---

## 6. Sources

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- `scope-document.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-document.md`)
- `intent-backlog.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/intent-backlog.md`)
- `rough-mockups-questions.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/rough-mockups/rough-mockups-questions.md`)
- `wireframes.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/rough-mockups/wireframes.md`)
