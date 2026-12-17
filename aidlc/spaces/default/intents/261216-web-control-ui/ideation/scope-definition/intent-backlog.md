# Prioritized Intent Backlog (Proto-Units) — Web Control UI

## 1. Purpose & Prioritization Framework

This Intent Backlog decomposes the approved v1 scope in `scope-document.md` into prioritized, end-to-end **proto-Units** that seed Inception requirements, user stories, and unit decomposition. Every backlog item traces directly to:

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- `feasibility-assessment.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/feasibility-assessment.md`)
- `constraint-register.md` and `raid-log.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/constraint-register.md`, `aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/raid-log.md`)
- `scope-definition-questions.md` (`[Q1]`–`[Q5]`, confirmed summary)

### Dual Prioritization Method: MoSCoW + WSJF

1. **MoSCoW Release Categorization** establishes the crisp v1 commitment boundary (`Must Have` = required for v1 acceptance; `Should Have` / `Could Have` = included only if minimal complexity per `[Q3 A]`; `Won't Have` = explicitly excluded from v1).
2. **WSJF (Weighted Shortest Job First)** orders delivery across proto-Units to honor the confirmed **risk-and-foundation-first** sequence (`[Q5 A]`):
   - `Cost of Delay (CoD) = User Value (1-10) + Time/Sequencing Criticality (1-10) + Risk Reduction / Opportunity Enablement (1-10)`
   - `WSJF = Cost of Delay / Relative Job Size (Fibonacci: 1, 2, 3, 5, 8)`

---

## 2. Prioritized Proto-Unit Summary Table

| ID | Proto-Unit Capability | MoSCoW | Wave (`[Q5 A]`) | User Value | Criticality | Risk Reduction | CoD | Job Size | WSJF | Upstream Trace |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **PU-01** | Unified Simulation & Physical Manual-Mode Session Foundation | **Must Have** | Wave 1 | 9 | 10 | 10 | 29 | 3 | **9.67** | `intent-statement.md`; `feasibility-assessment.md` (`F-I01`); `C-01`, `C-04`, `C-07`; `[Q1 C]`, `[Q5 A]` |
| **PU-02** | Offline Local Browser Gateway & Multi-Tab Ownership Lock | **Must Have** | Wave 1 | 8 | 9 | 9 | 26 | 3 | **8.67** | `intent-statement.md`; `C-06`, `C-09`, `C-10`; `[Q4 A]`, `[Q5 A]` |
| **PU-03** | Known vs. Discovering 2D Map, Pose & Status Workspace | **Must Have** | Wave 2 | 10 | 8 | 7 | 25 | 3 | **8.33** | `intent-statement.md`; `C-05`, `C-08`; `[Q2 A]`, `[Q3 A]`, `[Q5 A]` |
| **PU-04** | Stationary Operating Mode Switching & Dual Interlock | **Must Have** | Wave 3 | 9 | 8 | 9 | 26 | 3 | **8.67** | `intent-statement.md`; `feasibility-assessment.md`; `C-03`, `C-04`; `[Q2 A]`, `[Q3 A]` |
| **PU-05** | Deadman Hold-to-Move Driving & Immediate Stop | **Must Have** | Wave 3 | 10 | 8 | 10 | 28 | 5 | **5.60** | `intent-statement.md`; `feasibility-assessment.md`; `C-02`, `C-03`, `C-08`; `[Q3 A]`, `[Q5 A]` |
| **PU-06** | Indoor Manual Speed Preset Selector | **Should Have** | Wave 3 (Optional) | 5 | 2 | 3 | 10 | 2 | **5.00** | `[Q3 A]`; `C-02` |
| **PU-07** | Plain-Language Fault & Motion-Inhibit Status Banner | **Could Have** | Wave 3 (Optional) | 4 | 2 | 3 | 9 | 2 | **4.50** | `[Q3 A]`; `F-R02` |

*Note on `PU-04` vs. `PU-03` sequencing*: Although `PU-04` scores slightly higher on WSJF due to mode-race risk reduction (`F-R02`), `PU-03` is scheduled ahead of `PU-04` in Wave 2 per your explicit `[Q5 A]` delivery order (host foundation -> live map/pose/status view -> mode switching & manual driving).

---

## 3. Dependency & Delivery Wave Map

```mermaid
flowchart LR
  subgraph Wave1["Wave 1: Risk & Host Foundation"]
    PU01["PU-01: Unified Sim + Physical Manual-Mode Foundation"]
    PU02["PU-02: Offline Local Browser Gateway + Tab Control Lock"]
  end
  subgraph Wave2["Wave 2: Live Map & Status Visibility"]
    PU03["PU-03: Known vs. Discovering 2D Map, Pose & Status View"]
  end
  subgraph Wave3["Wave 3: Safe Control & Verification"]
    PU04["PU-04: Stationary Mode Switching + Dual Interlock"]
    PU05["PU-05: Deadman Hold-to-Move Driving + Stop"]
    PU06["PU-06 (Should): Manual Speed Presets"]
    PU07["PU-07 (Could): Fault / Inhibit Banner"]
  end

  PU01 --> PU02
  PU02 --> PU03
  PU01 --> PU04
  PU02 --> PU04
  PU03 --> PU04
  PU04 --> PU05
  PU05 --> PU06
  PU04 --> PU07
```
<!-- Text fallback: Wave 1 starts with PU-01 (Unified Sim + Physical Manual-Mode Foundation) feeding into PU-02 (Offline Local Browser Gateway + Tab Control Lock). Wave 2 builds PU-03 (Known vs. Discovering 2D Map, Pose & Status View) on top of PU-02. Wave 3 builds PU-04 (Stationary Mode Switching + Dual Interlock) from PU-01, PU-02, and PU-03, followed by PU-05 (Deadman Hold-to-Move Driving + Stop). Optional low-complexity items PU-06 (Should-Have Manual Speed Presets) and PU-07 (Could-Have Fault / Inhibit Banner) attach at the end of Wave 3 after core Must-Haves are verified. -->

---

## 4. Proto-Unit Capability Descriptions & Measurable Outcomes

### PU-01 — Unified Simulation & Physical Manual-Mode Session Foundation (`Must Have`, Wave 1)
- **Customer & Operational Need**: Eliminate the split between the legacy standalone keyboard simulation workflow and the session-managed laptop/physical runtime (`F-R05`), and close the physical-profile gap where manual mode is currently rejected (`F-I01`).
- **Scope Boundary**:
  - Make the session-managed simulation plus web UI workflow the primary simulation launch, retiring the separate standalone Stage 1 keyboard-driving simulation workflow (`[Q1 C]`).
  - Enable supervised `manual` mode admission and stationary `manual` / `autonomous` mode switching on the physical robot host profile while preserving private robot link isolation and safety watchdogs (`C-01`, `C-04`, `C-07`, `F-R03`).
- **Dependencies**: None (foundational capability).
- **Measurable Outcome**: Both simulation and physical host profiles expose identical mode state, stationary mode-switch behavior, manual command admission, and known-vs-discovering map state under automated TDD verification (`>=90%` Python branch coverage per `team.md` / `C-11`).

### PU-02 — Offline Local Browser Gateway & Multi-Tab Ownership Lock (`Must Have`, Wave 1)
- **Customer & Operational Need**: Give desktop and mobile browsers on the local network a single self-contained entry point to observe the robot while preventing two open tabs (such as laptop + handheld phone) from fighting over manual driving commands (`[Q4 A]`).
- **Scope Boundary**:
  - Serve the focused single-screen operator UI 100% locally and offline from the Ubuntu target laptop (`C-06`, `C-09`, `C-10`, `C-12`).
  - Allow unlimited local viewing tabs to receive live state updates while enforcing exclusive single-tab control ownership (claim/take control, voluntary release, and automatic release if the controlling tab disconnects) (`[Q4 A]`).
- **Dependencies**: `PU-01`.
- **Measurable Outcome**: Two concurrent browser sessions view live robot state simultaneously with zero internet/CDN requests, and non-controlling tabs cannot issue accepted mode-switch or drive actions.

### PU-03 — Known vs. Discovering 2D Map, Pose & Status Workspace (`Must Have`, Wave 2)
- **Customer & Operational Need**: Replace separate desktop map visualization windows with immediate browser visibility into where the robot is and whether it is localizing on an already-discovered map or actively discovering a new map (`intent-statement.md`, `[Q2 A]`, `[Q3 A]`).
- **Scope Boundary**:
  - Automatically display and badge `Known Map` + live robot pose during saved-map localization, or `Discovering Map` + live robot pose during active discovery/unmapped operation (`C-05`, `[Q2 A]`).
  - Support smooth 2D pan, zoom, and re-center-on-robot across desktop pointer and mobile touch screens (`[Q3 A]`, `C-08`).
  - Present a persistent status bar showing connection health, active operating mode, active map state, and current control-tab ownership (`[Q3 A]`, `[Q4 A]`).
- **Dependencies**: `PU-02`.
- **Measurable Outcome**: Operator opens the browser on desktop or phone and immediately identifies active map state, live robot pose/heading, mode, and connection status, with smooth pan/zoom/re-center interaction.

### PU-04 — Stationary Operating Mode Switching & Dual Interlock (`Must Have`, Wave 3)
- **Customer & Operational Need**: Let the operator switch between `manual` and `autonomous` operation directly from the web screen without opening a terminal mode command, while guaranteeing manual driving is impossible outside `manual` mode (`feasibility-assessment.md`, `[Q2 A]`, `C-03`, `C-04`).
- **Scope Boundary**:
  - Provide mode-switch controls (`manual` / `autonomous`) for the active controlling tab when the robot is stationary (`[Q2 A]`, `C-04`).
  - Reject mode switches while moving with clear operator feedback (`F-R02`), disable browser drive controls whenever mode is not `manual`, and enforce host-side rejection of any non-manual drive requests (`C-03`).
- **Dependencies**: `PU-01`, `PU-02`, `PU-03`.
- **Measurable Outcome**: Stationary mode switches succeed across both simulation and physical host profiles; moving mode-switch attempts and non-manual drive attempts are 100% blocked in both UI and host checks.

### PU-05 — Deadman Hold-to-Move Driving & Immediate Stop (`Must Have`, Wave 3)
- **Customer & Operational Need**: Replace terminal keyboard driving with safe, responsive manual driving from a laptop or handheld phone during simulation and supervised indoor floor walks (`intent-statement.md`, `[Q3 A]`, `C-02`).
- **Scope Boundary**:
  - Provide hold-to-move directional controls (forward, reverse, turn left, turn right) for both keyboard/pointer and mobile touch, plus an always-available explicit **Stop** action (`[Q3 A]`, `C-08`).
  - Enforce automatic sub-second stopping on input release, explicit Stop, browser focus/visibility loss, screen lock, control-ownership loss, or local Wi-Fi drop (`C-02`, `F-R01`).
- **Dependencies**: `PU-04`.
- **Measurable Outcome**: Robot moves smoothly while held in `manual` mode by the controlling tab and halts within a fraction of a second across all release, focus-loss, and network-drop scenarios.

### PU-06 — Indoor Manual Speed Preset Selector (`Should Have`, Optional Wave 3)
- **Customer & Operational Need**: Allow gentler low-speed manual maneuvering in tight indoor spaces when walking beside the robot (`[Q3 A]`).
- **Scope Boundary**: Simple low/standard manual speed ceiling preset within safe motor limits, included in v1 only if it adds minimal complexity after `PU-01`–`PU-05` are solid (`[Q3 A]`).
- **Dependencies**: `PU-05`.
- **Measurable Outcome**: Selecting a lower preset caps commanded manual velocity proportionally without altering deadman stop latency.

### PU-07 — Plain-Language Fault & Motion-Inhibit Status Banner (`Could Have`, Optional Wave 3)
- **Customer & Operational Need**: Give quick clarity when the host inhibits motion or mode switching (`[Q3 A]`).
- **Scope Boundary**: Read-only status message surfacing host inhibit reasons (for example, robot currently moving, link offline, or fault latched), included only if minimal complexity (`[Q3 A]`).
- **Dependencies**: `PU-04`.
- **Measurable Outcome**: When a mode switch or manual command is inhibited, the status bar displays a clear human-readable reason.

---

## 5. Explicitly Deferred / Won't-Have Register (Out of v1 Backlog)

| Deferred ID | Capability | Reason Excluded from v1 | Source |
| --- | --- | --- | --- |
| **EX-01** | Browser session creation, map file selection/CRUD, and autonomous start/pause controls | Kept in existing terminal CLI so v1 stays focused on mode switching, manual driving, and live map/pose viewing | `scope-definition-questions.md` `[Q2 A]` |
| **EX-02** | Legacy standalone Stage 1 keyboard-only simulation maintenance | Replaced as primary simulation entry point by the unified session-managed simulation + web UI workflow | `scope-definition-questions.md` `[Q1 C]` |
| **EX-03** | Click-to-navigate autonomous goals, waypoint editing, and browser map editing | Deferred beyond v1 manual control + map visibility foundation | `intent-statement.md`; `constraint-register.md` `C-14` |
| **EX-04** | User login/accounts, cloud relays, remote internet access, camera video, 3D views, and electrical charts | Explicitly out of scope for offline local single-operator v1 | `intent-statement.md`; `constraint-register.md` `C-09`, `C-14` |

---

## 6. Assumptions & Open Questions

All upstream assumptions (`F-A01` local Wi-Fi latency, `F-A02` target laptop resource headroom, `F-A03` focused single-screen UI maintenance hypothesis, and `F-A04` supervised flat indoor floor operation without physical bumpers) from `feasibility-assessment.md`, `constraint-register.md`, and `raid-log.md` remain tagged as unverified assumptions/hypotheses to be validated during Inception and Construction.

---

## 7. Sources

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- `feasibility-assessment.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/feasibility-assessment.md`)
- `constraint-register.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/constraint-register.md`)
- `raid-log.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/raid-log.md`)
- `scope-definition-questions.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-definition-questions.md`)
- `scope-document.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/scope-document.md`)
