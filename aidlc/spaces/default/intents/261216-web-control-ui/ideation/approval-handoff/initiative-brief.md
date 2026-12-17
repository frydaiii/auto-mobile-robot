# Initiative Brief — Web Control UI

## 1. Executive One-Page Summary & Go Recommendation

- **Initiative**: Web Control UI (`261216-web-control-ui`)
- **Owner & Decision Authority**: Solo project owner, developer, and robot operator (`stakeholder-map.md`, `intent-statement.md`)
- **Recommendation**: **GO — Proceed to Inception** (confirmed in `approval-handoff-questions.md` `[Q1 A]`, `[Q3 A]`), starting with Stage 2.1 (**Reverse Engineering**) focused on unifying the session-managed simulation and physical motion-gate/map-session boundaries for Wave 1 delivery.
- **Budget & Licensing**: `$0` incremental software/cloud cost; permissive open-source licenses only (`constraint-register.md` `C-12`).

---

## 2. Glossary of Key Terms

| Term | Plain-Language Meaning |
| --- | --- |
| **Operating Mode (`Manual` vs. `Autonomous`)** | The robot's control state: `Manual` permits operator driving from the active browser tab; `Autonomous` (or any non-manual state) locks out all manual driving inputs in both browser and host. |
| **Stationary Mode Switch** | Transitioning between `Manual` and `Autonomous` mode only when the robot has zero motion, preventing control races while moving. |
| **Deadman Hold-to-Move** | Safety driving rule where the robot moves only while a directional button or key is actively held and halts within a fraction of a second on release, explicit **STOP**, focus loss, or Wi-Fi drop. |
| **Known Map vs. Discovering Map** | Automatic display of either an already-discovered saved floor map (`Known Map`) during localization or a live growing floor map (`Discovering Map`) during active discovery, together with live robot position and heading. |
| **Single-Tab Control Ownership** | Browser coordination allowing multiple open tabs/devices to view live map and status concurrently while at most one tab holds mode-switching and manual-driving authority. |
| **Fixed-World Map Orientation** | Keeping the 2D floor map in a steady world orientation while the robot's heading arrow rotates on screen, paired with explicit robot-relative D-pad labels (`Forward`, `Reverse`, `Turn Left`, `Turn Right`). |

---

## 3. Intent, Problem Statement & Stakeholder Alignment

Grounded in `intent-statement.md` and `stakeholder-map.md`:

- **Problem Solved**: Replaces separate host terminal keyboard controllers and desktop map visualization windows with **one local-network browser screen** usable across laptop/desktop browsers and phone/tablet browsers during simulation and supervised physical floor runs.
- **Core Outcomes**:
  1. Smooth, deadman-protected manual driving and stopping from a browser whenever the robot is in `Manual` mode, with dual browser-and-host lockout outside `Manual` mode.
  2. Immediate visual clarity showing the **Known Map** + live robot pose when a map is loaded for localization, or the live growing **Discovering Map** + live robot pose during active map discovery.
- **Stakeholder Governance**: The solo owner (`stakeholder-map.md`) holds full scope, safety, and priority authority; workflow approval gates and repository documentation serve as the complete communication record.

---

## 4. Market Validation & Build-vs-Adopt Direction

Grounded in `competitive-analysis.md`, `market-trends.md`, `build-vs-buy.md`, and `feasibility-assessment.md`:

- **Commercial & Heavy Studio Suites Rejected**: Commercial platforms (such as Foxglove 2.0) violate zero-account, offline, and permissive-license rules, while heavy desktop studio forks (such as Lichtblick) carry unnecessary multi-panel weight and poor mobile ergonomics (`competitive-analysis.md`, `market-trends.md`).
- **Validated Pivot to Focused Single-Screen Web UI (Option 3)**: Off-the-shelf permissive open-source dashboards (Vizanti, ROSboard) validated mobile browser 2D map feasibility, but failed the confirmed minimal-glue threshold (`feasibility-assessment.md` §3.1) because neither supports stationary mode switching, dual manual-mode interlocks, focus-loss deadman cutoffs, single-tab ownership locking, and automatic session-driven Known-vs-Discovering labeling without invasive upstream UI fork maintenance. Building **one focused single-screen web UI reusing permissive open-source primitives** (`C-10`, `[Q1 A]`) minimizes code volume and long-term solo maintenance.

---

## 5. Feasibility, Hard Constraints & Risk Mitigations

Grounded in `feasibility-assessment.md`, `constraint-register.md` (`C-01`–`C-14`), `raid-log.md`, and `approval-handoff-questions.md` (`[Q2 A]`):

- **Runtime & Isolation (`C-01`, `C-06`, `C-07`, `C-09`)**: Hosted 100% locally and offline on the external `Ubuntu 26.04 x86-64` target laptop (`AMD Ryzen 7 8745HS, ~22 GiB RAM`) across both simulation and physical robot workflows, preserving `LOCALHOST` internal isolation and private physical controller link security with zero internet/CDN calls.
- **Physical Manual-Mode Extension (`F-I01`, `F-R03`)**: Because the existing physical robot motion gate currently initializes exclusively in `Autonomous` mode and rejects `Manual` mode, v1 explicitly includes extending the physical host profile to admit supervised `Manual` mode and stationary mode transitions under TDD while preserving the repository's at-least-90% Python branch coverage floor (`team.md`, `C-11`).
- **Acknowledged Critical Risk Mitigations (`[Q2 A]`)**:
  - **Stuck-motion / Wi-Fi drop (`F-R01`, `C-02`)**: Mitigated via browser hold-to-move release/blur/visibility cutoffs paired with authoritative short steady-clock command-lease expiry on the host.
  - **Mode-transition race (`F-R02`, `C-03`, `C-04`)**: Mitigated via stationary-checked mode transitions and host-side rejection of stale or non-manual drive commands.
  - **Unauthenticated LAN access (`F-R04`)**: Mitigated via trusted/dedicated local Wi-Fi during physical runs, single-tab control ownership (`PU-02`), and visible active-controller badges.
  - **Hardware vs. software readiness (`F-I03`, `C-14`, `team.md`)**: Software and simulation verification remain strictly distinct from physical ESP32-S3 hardware commissioning and the absence of installed physical bumpers.

---

## 6. Approved v1 Scope Boundary & 3-Wave Intent Backlog

Grounded in `scope-document.md` and `intent-backlog.md` (`[Q1 A]`):

| Wave | Proto-Units Included | Priority | Capability Summary |
| --- | --- | --- | --- |
| **Wave 1: Risk & Host Foundation** | `PU-01`, `PU-02` | **Must Have** | Replace legacy standalone Stage 1 keyboard simulation launch with unified session-managed simulation + web UI entry; enable supervised physical-profile `Manual` mode & stationary mode switching; serve offline local browser gateway with exclusive single-tab control ownership |
| **Wave 2: Live Map & Status Visibility** | `PU-03` | **Must Have** | Automatic `Known Map` vs. `Discovering Map` 2D view + live robot pose, pan/zoom/re-center with auto-follow, and persistent connection/mode/map-state/control-owner status bar |
| **Wave 3: Safe Control & Verification** | `PU-04`, `PU-05` (+ conditional `PU-06`, `PU-07`) | **Must Have** (`Should` / `Could` optional) | Stationary `Manual` / `Autonomous` mode switch, dual manual-mode interlock, discrete D-pad + keyboard deadman driving + **STOP**, optional low-complexity speed presets (`PU-06`) & inhibit banner (`PU-07`), and end-to-end verification |

**Explicitly Out of v1 (`EX-01`–`EX-04`)**: Browser session creation and map-file CRUD (kept in terminal CLI), maintaining a separate legacy Stage 1 keyboard simulation workflow, click-to-navigate goals/map editing, user accounts/cloud/remote internet access, and camera/3D/electrical diagnostic views.

---

## 7. Concept Visuals & Confirmed UX Handoff Refinements

Grounded in `wireframes.md`, `user-flow.md`, and confirmed handoff refinements in `approval-handoff-questions.md` (`[Q2 A]`, `[Q4 A]`, `[Q5 A]`):

- **Layout & Theme**: Single-screen map-dominant docked layout (top status header, primary 2D map canvas, right control dock on desktop/tablet landscape, bottom thumb dock on phone portrait) using a clean dark-mode utility theme with minimal framing, WCAG 2.1 AA contrast, `>=48x48 px` touch targets, and paired icon + text status badges.
- **Confirmed UX Refinements Entering Inception Requirements & Refined Mockups**:
  1. **Manual-Drive `STOP` & Intermediate Control State (`[Q4 A]`, resolving `R-01`)**: Standardize the stop button label across desktop and mobile to manual-drive **STOP** (never `EMERGENCY STOP`, since v1 zeroes manual-mode velocity over Wi-Fi and leaves autonomous start/pause in the terminal CLI), show **STOP** disabled outside `Manual Mode` or when disconnected, and explicitly include the intermediate `Controlling Tab + Autonomous Mode (Drive Locked)` screen state.
  2. **Control-Claim Stationary Rule (`[Q4 A]`, resolving `R-03`)**: Every newly opened tab enters safe `Read-Only Viewing` mode; when zero tabs hold control, the operator can claim control ownership immediately, whereas multi-tab control takeovers and `Manual` / `Autonomous` mode switches require the robot to be stationary.
  3. **Fixed-World Map Orientation & Robot-Centric D-Pad (`[Q5 A]`, resolving `R-02`)**: Keep the 2D map in a fixed world orientation (rotating the robot's heading arrow so the room layout never spins) while `Auto-Follow` tracks position, and label all four D-pad buttons unambiguously as robot-relative actions (`Forward`, `Reverse`, `Turn Left`, `Turn Right` with rotation icons), paired with desktop `WASD` / Arrow hold keys and `Spacebar` **STOP**.
  4. **Ergonomic Polish Carry-Forward (`[Q2 A]`, carrying `R-04` & `R-05`)**: Refined Mockups (Stage 2.5) will specify keyboard shortcut precedence over focused toolbar buttons (`R-04`), consistent non-navigation control-region landmarks (`R-04`), and compact phone-portrait placement for optional speed presets and inhibit notices (`R-05`).

---

## 8. Team Plan, Preserved Assumptions & Inception Handoff Mandate

- **Team & Way of Working**: Solo builder/operator (`stakeholder-map.md`, `team.md`); Stage 1.5 (**Team Formation**) was skipped by design as inapplicable to a solo project. Work proceeds via trunk-based development on `main`, strict TDD ordering (failing test first), and the existing `>=90%` Python branch coverage floor.
- **Preserved Unverified Assumptions (`[assumption]` / `[hypothesis]`)**:
  - `F-A01` (`[assumption]`): Local indoor Wi-Fi sustains sub-second deadman stop margin and responsive 2D map updates alongside physical telemetry (to verify in Inception NFRs & Construction tests).
  - `F-A02` (`[assumption]`): Target Ubuntu 26.04 laptop has ample CPU/RAM headroom for local web serving alongside ROS 2 / Gazebo / SLAM (to verify in Build & Test and Performance Validation).
  - `F-A03` (`[hypothesis]`): Focused single-screen UI carries a smaller maintenance footprint than patching an upstream dashboard (to verify in Domain Design & Construction).
  - `F-A04` (`[assumption]`): Physical manual driving runs occur on flat indoor floors under direct human supervision on trusted local Wi-Fi once hardware commissioning completes.
- **Inception Entry Mandate (`[Q3 A]`)**: Begin **Inception** at Stage 2.1 (**Reverse Engineering**), prioritizing accurate mapping of the existing session-managed simulation and physical motion-gate/map-session contracts so Wave 1 (`PU-01`, `PU-02`) unifies both profiles cleanly.

---

## 9. Sources

- `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- `stakeholder-map.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/stakeholder-map.md`)
- `competitive-analysis.md`, `market-trends.md`, `build-vs-buy.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/market-research/`)
- `feasibility-assessment.md`, `constraint-register.md`, `raid-log.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/feasibility/`)
- `scope-document.md`, `intent-backlog.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/scope-definition/`)
- `wireframes.md`, `user-flow.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/rough-mockups/`)
- `approval-handoff-questions.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/approval-handoff/approval-handoff-questions.md`)
