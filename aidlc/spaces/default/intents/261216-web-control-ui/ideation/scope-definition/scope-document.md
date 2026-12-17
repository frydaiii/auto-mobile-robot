# Scope Definition Document — Web Control UI

## 1. Executive Summary & Upstream Grounding

This document defines the version 1 (v1) product boundary, minimum viable scope, explicit exclusions, value stream, and delivery sequence for the **Web Control UI** initiative. It builds directly on:

- **Intent Statement**: `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- **Feasibility Assessment**: `feasibility-assessment.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/feasibility-assessment.md`)
- **Constraint Register & RAID Log**: `constraint-register.md` and `raid-log.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/constraint-register.md`, `aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/raid-log.md`)
- **Confirmed Scope Answers**: `scope-definition-questions.md` (`[Q1]`–`[Q5]`, consolidated summary confirmed as `Looks correct`)

### Core Scope Direction

Version 1 delivers **one focused, local-network browser screen** (per `feasibility-assessment.md` Option 3 pivot and `constraint-register.md` `C-10`) usable from both laptop/desktop browsers and phone/tablet browsers. It replaces the legacy standalone keyboard-driving simulation workflow with a unified session-managed simulation and web UI entry point (`[Q1 C]`), extends supervised manual-mode and stationary mode-switch support to the physical robot host profile (`feasibility-assessment.md` `F-I01`, `C-01`, `C-04`), automatically displays the active session's **Known Map** or **Discovering Map** with live robot pose (`[Q2 A]`, `C-05`), and allows safe hold-to-move manual driving owned by one active controlling browser tab at a time (`[Q3 A]`, `[Q4 A]`, `C-02`, `C-03`).

---

## 2. Glossary of Terms

To keep scope boundaries unambiguous for all readers without assuming robotics internals:

| Term | Plain-Language Definition |
| --- | --- |
| **Operating mode (`manual` vs. `autonomous`)** | The robot's active control state. In `manual` mode, the human operator drives the robot; outside `manual` mode (such as `autonomous` operation), human driving inputs are blocked. |
| **Stationary mode switch** | Changing between `manual` and `autonomous` mode only while the robot is completely stopped, preventing abrupt control handoffs while moving. |
| **Deadman hold-to-move control** | A safety control pattern where the robot moves only while the operator actively holds a direction control and stops automatically within a fraction of a second when the operator lets go, switches tabs, locks their screen, or loses Wi-Fi. |
| **Known Map** | An already-discovered map loaded into the active robot session so the operator can see where the robot is located within a familiar space. |
| **Discovering Map** | A live map that grows on screen in real time while the robot explores an unmapped space or runs active map discovery. |
| **Session-managed runtime** | The unified host workflow used by both laptop simulation and physical robot runs to manage operating mode, map state, and safety gates consistently. |
| **Single-tab control ownership lock** | A browser safety rule allowing multiple open tabs or devices to watch the robot live while ensuring only one designated tab can drive or switch modes at any moment. |
| **Supervised physical floor run** | Operating the physical robot indoors on a flat floor within direct line of sight of the human operator. |

---

## 3. Version 1 Scope Boundary (In Scope vs. Out of Scope)

### 3.1 Minimum Viable Scope — Must-Have Capabilities (In Scope for v1)

Every item below is non-negotiable for v1 release acceptance:

1. **Unified Simulation & Physical Session Coverage (`[Q1 C]`, `C-01`, `C-06`, `C-07`, `F-I01`, `F-R05`)**
   - Replace the legacy standalone Stage 1 keyboard-driving simulation workflow as the primary simulation entry point with the session-managed simulation and web UI launch (`[Q1 C]`).
   - Support both simulation runs and external-laptop physical robot workflows from day one through the same browser screen (`intent-statement.md`, `C-01`).
   - Extend the physical robot host workflow (which currently permits only `autonomous` mode per `feasibility-assessment.md` `F-I01`) to allow supervised `manual` mode admission and stationary mode transitions while keeping physical robot wireless link isolation intact (`C-04`, `C-07`).
2. **Automatic Known vs. Discovering 2D Map, Pose & Status View (`[Q2 A]`, `[Q3 A]`, `C-05`, `C-08`, `C-09`)**
   - Automatically display the active session's **Known Map** plus live robot position and heading when a saved map is loaded for localization, or display the live growing **Discovering Map** plus live robot position and heading when no saved map exists or an active discovery run is underway (`intent-statement.md`, `C-05`, `[Q2 A]`).
   - Clearly label whether the operator is viewing a **Known Map** or a **Discovering Map**, alongside host connection state, current operating mode, and control-tab ownership in a persistent status bar (`[Q3 A]`, `[Q4 A]`, `C-05`).
   - Provide responsive 2D map pan, zoom, and re-center-on-robot interactions for both desktop pointers and phone/tablet touch screens (`[Q3 A]`, `C-08`).
   - Operate 100% locally and offline from the Ubuntu target laptop over the local network with zero cloud dependencies, zero login walls, and zero external internet requests (`C-06`, `C-09`).
3. **Stationary Operating Mode Switching (`[Q2 A]`, `[Q3 A]`, `C-03`, `C-04`)**
   - Allow the active controlling browser tab to request switching between `manual` and `autonomous` mode when the robot is stationary (`feasibility-assessment.md`, `C-04`, `[Q2 A]`).
   - Block or reject mode-switch requests while the robot is in motion and show clear visual confirmation or rejection feedback (`F-R02`, `C-04`).
4. **Deadman Manual Driving & Dual Mode Interlock (`[Q3 A]`, `C-02`, `C-03`, `C-08`)**
   - Provide hold-to-move directional driving controls (forward, reverse, turn left, turn right) usable via laptop keyboard/pointer and mobile touch, paired with a prominent explicit **Stop** action (`[Q3 A]`, `C-02`, `C-08`).
   - Bring the robot to a stop within a fraction of a second whenever directional input is released, the browser tab loses focus or visibility, the device screen locks, or local Wi-Fi disconnects (`C-02`, `F-R01`).
   - Enforce the non-manual driving interlock in both places: clearly disable driving controls in the browser UI **and** reject manual drive commands on the host whenever the robot is not in `manual` mode (`intent-statement.md`, `C-03`).
5. **Concurrent Multi-Tab Viewing with Single-Tab Control Ownership (`[Q4 A]`)**
   - Allow any number of local browser tabs or devices (for example, a laptop browser on a desk and a phone browser in hand during a floor walk) to view live map updates, robot pose, and operating mode simultaneously (`[Q4 A]`).
   - Restrict active manual driving and mode-switching authority to **one controlling browser tab at a time** (with an explicit control claim/release workflow and automatic release on disconnect) so two open tabs cannot transmit conflicting commands (`[Q4 A]`).

### 3.2 Secondary Scope — Should-Have & Could-Have Conveniences (`[Q3 A]`)

Included in v1 **only** where they add minimal complexity and do not delay or complicate Must-Have safety and test targets:

- **Should-Have — Indoor Manual Speed Preset Selector (`[Q3 A]`)**: Simple manual speed ceiling presets (for example, slow/precision vs. standard indoor manual speed within safe host motor limits) so the operator can maneuver gently in tight indoor spaces.
- **Could-Have — Plain-Language Fault / Inhibit Status Banner (`[Q3 A]`)**: Read-only display in the status bar explaining why motion or mode switching is currently inhibited by the host (for example, robot not stationary, host link disconnected, or safety fault latched).

### 3.3 Explicit Exclusions — Won't-Have in v1 (Out of Scope)

To prevent scope creep and protect solo-maintainer simplicity (`C-13`, `C-14`), the following are explicitly excluded from v1:

- **Browser-based session lifecycle and map file management (`[Q2 A]`)**: Creating new mapping sessions, choosing which saved map file to load, starting/pausing autonomous runs, and renaming, deleting, exporting, or uploading map files remain in the existing terminal command tool for v1.
- **Maintaining a separate legacy Stage 1 keyboard-only simulation workflow (`[Q1 C]`)**: The session-managed simulation plus web UI workflow replaces the legacy standalone keyboard simulation launch as the primary simulation entry point rather than maintaining two parallel manual-control workflows.
- **Autonomous goal-setting and map editing (`intent-statement.md`, `C-14`)**: Click-to-navigate map goals, waypoint lists, virtual keep-out zones, and browser map drawing or erasing.
- **User accounts, cloud services, and remote internet access (`intent-statement.md`, `C-09`, `C-14`)**: Login screens, multi-user permissions, cloud relays, AWS services, and access from outside the local network.
- **Heavy media streams and hardware diagnostics (`intent-statement.md`, `C-14`)**: Camera video streams, 3D scene visualization, and motor/electrical diagnostic charts.
- **Physical robot hardware assembly and physical bumpers (`team.md`, `C-14`, `F-I03`)**: Physical hardware commissioning and physical bumper installation remain separate hardware workstreams; software and simulation completion does not certify physical collision safety.

---

## 4. Value Stream Map

The diagram below traces how the v1 scope turns operator triggers into the measurable outcomes defined in `intent-statement.md`:

```mermaid
flowchart LR
  Trigger["Operator starts simulation or physical laptop session"] --> OpenUI["Opens local web UI on laptop or phone browser"]
  OpenUI --> Observe["Views live status bar + Known Map or Discovering Map + robot pose"]
  Observe --> Claim["Claims single-tab control ownership when ready to intervene"]
  Claim --> SwitchMode["Requests stationary switch to manual mode"]
  SwitchMode --> Drive["Holds touch or keyboard control to drive; releases or taps Stop to halt"]
  Observe --> Outcome1["Outcome 1: Immediate clarity on localization vs. active map discovery"]
  Drive --> Outcome2["Outcome 2: Safe single-screen manual control without separate terminal or desktop tools"]
  SwitchMode --> Outcome3["Outcome 3: Zero manual-input conflict outside manual mode or across tabs"]
```
<!-- Text fallback: Value stream flows left to right: (1) Operator starts a simulation or physical laptop session, (2) opens the local web UI on a laptop or phone browser, (3) immediately views the status bar plus either the Known Map or live Discovering Map with robot pose (delivering Outcome 1: clarity on localization vs. active discovery), (4) claims single-tab control ownership when ready to intervene, (5) requests a stationary switch into manual mode (delivering Outcome 3: zero manual-input conflict outside manual mode or across tabs), and (6) holds touch or keyboard controls to drive and releases or taps Stop to halt within a fraction of a second (delivering Outcome 2: safe single-screen manual control replacing separate terminal and desktop windows). -->

---

## 5. Delivery Sequencing & Measurable Acceptance Criteria

### 5.1 Risk-and-Foundation-First Delivery Sequence (`[Q5 A]`)

There is no fixed external calendar deadline (`constraint-register.md` `C-13`). Per `[Q5 A]`, capabilities are sequenced to retire the highest integration and safety risks first while maintaining affirmed test-first (TDD) discipline and the at-least-90% Python branch coverage floor (`team.md`, `C-11`):

1. **Wave 1 — Host Runtime Unification & Local Web Gateway Foundation**: Replace the legacy standalone Stage 1 keyboard simulation launch with the unified session-managed simulation launch (`[Q1 C]`), extend physical-profile host support for supervised `manual` mode and stationary mode switching (`F-I01`), and establish the offline local browser gateway with single-tab control ownership tracking (`[Q4 A]`).
2. **Wave 2 — Single-Screen Known/Discovering Map, Pose & Status Viewer**: Deliver automatic session-driven Known Map vs. Discovering Map rendering with live robot pose, pan/zoom/re-center gestures on desktop and mobile browsers, and the persistent connection/mode/map-state/control-owner status bar (`[Q2 A]`, `[Q3 A]`).
3. **Wave 3 — Safe Manual Control, Stationary Mode Switching & End-to-End Verification**: Deliver browser stationary mode-switch controls, keyboard/pointer and touch deadman hold-to-move driving, explicit Stop, dual browser-and-host manual-mode interlocks, optional low-complexity polish (`Should-Have` speed presets / `Could-Have` inhibit banner), and end-to-end simulation plus physical-profile software verification (`[Q3 A]`, `[Q5 A]`).

### 5.2 Measurable Scope Acceptance Targets

| Scope Area | Measurable v1 Acceptance Criterion | Upstream Trace |
| --- | --- | --- |
| **Unified single-screen operation** | Operator launches simulation (via the unified primary simulation launch) or the physical laptop profile and views map, pose, mode, and driving controls in one offline local browser screen on desktop and mobile devices without opening separate keyboard-driving terminals or desktop visualization windows | `intent-statement.md`; `C-01`, `C-08`, `C-09`; `[Q1 C]` |
| **Known vs. Discovering map clarity** | Browser automatically displays and labels `Known Map` + pose when localizing on a loaded saved map, and `Discovering Map` + pose when discovering a map, matching active host session state with 100% accuracy and interactive pan/zoom/re-center | `intent-statement.md`; `C-05`; `[Q2 A]`, `[Q3 A]` |
| **Stationary mode switching & dual interlock** | Operator can switch `manual` and `autonomous` modes from the controlling browser tab only while stationary; outside `manual` mode, browser driving controls are disabled and 100% of manual drive commands are rejected by the host | `intent-statement.md`; `C-03`, `C-04`; `[Q2 A]` |
| **Deadman hold-to-move safety** | Robot moves under browser control only while input is actively held and commands zero velocity within a fraction of a second upon input release, explicit Stop, tab blur/visibility loss, control-lock release, or Wi-Fi disconnect | `feasibility-assessment.md`; `C-02`; `[Q3 A]` |
| **Multi-tab viewing & exclusive control** | Two or more simultaneously connected browser tabs view live map, pose, and status updates concurrently, while at most one tab holds active driving/mode-switching ownership at any time | `[Q4 A]` |
| **Engineering quality floor** | All host-side Python additions and modifications follow TDD ordering and satisfy the repository's existing at-least-90% Python coverage floor (with branch measurement) using permissive open-source licenses only ($0 software cost) | `team.md`; `C-11`, `C-12` |

---

## 6. Assumptions & Open Questions

Per Ideation guardrails, upstream assumptions and hypotheses retain their unverified status until validated in Inception and Construction:

- **`[assumption]` Local Wi-Fi latency & deadman margin (`F-A01`, `V-02`)**: Assumed that local indoor Wi-Fi between mobile/desktop browsers and the Ubuntu 26.04 target laptop sustains sub-second deadman stopping and smooth 2D map viewing alongside physical robot telemetry; concrete latency and lease-expiry thresholds will be specified and tested in Inception and Construction.
- **`[assumption]` Target laptop resource headroom (`F-A02`, `V-03`)**: Assumed that the Ubuntu 26.04 laptop (`AMD Ryzen 7 8745HS, ~22 GiB RAM`) comfortably hosts the local web gateway alongside simulation/SLAM/mapping workloads without starving control loops; to be verified during Build and Test and Performance Validation.
- **`[hypothesis]` Lower maintenance cost of focused single-screen UI (`F-A03`)**: Hypothesized that building a focused single-screen UI reusing permissive open-source primitives requires less code and maintenance than deep-forking Vizanti or ROSboard; component boundaries will be confirmed during Mockups and Domain Design.
- **`[assumption]` Trusted local Wi-Fi & supervised flat-floor physical runs (`F-A04`, `F-R04`, `V-04`)**: Because v1 excludes user login walls (`intent-statement.md`) and the physical robot lacks physical bumper switches (`team.md`, `C-14`), physical runs assume a trusted/dedicated local Wi-Fi network and direct line-of-sight human supervision once hardware commissioning (`V-04`) is complete.

No unresolved scope ambiguities remain for Stage 1.4.

---

## 7. Sources

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`) — problem statement, solo operator persona, measurable outcomes, and initial v1 exclusions.
- `feasibility-assessment.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/feasibility-assessment.md`) — Option 3 single-screen UI pivot, physical-profile manual-mode gap (`F-I01`), deadman safety model, and offline laptop topology.
- `constraint-register.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/constraint-register.md`) — confirmed constraints `C-01` through `C-14` and unverified conditions `V-01` through `V-04`.
- `raid-log.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/raid-log.md`) — risks `F-R01`–`F-R07`, assumptions `F-A01`–`F-A04`, issues `F-I01`–`F-I03`, and dependencies `F-D01`–`F-D04`.
- `scope-definition-questions.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-definition-questions.md`) — confirmed answers `[Q1 C]`, `[Q2 A]`, `[Q3 A]`, `[Q4 A]`, `[Q5 A]` and confirmed consolidated summary.
- `team.md` (`aidlc/spaces/default/memory/team.md`) — affirmed trunk-based workflow, TDD testing posture, 90% Python branch coverage floor, and separation of software readiness from physical hardware commissioning.
