# Initiative Approval & Handoff — Clarifying Questions

## Q1. [Product Owner] Unified Ideation alignment (Intent, Option 3 Pivot, and v1 Scope Boundary)

Across Ideation, the initiative evolved from your initial goal (one local browser screen for manual driving in manual mode plus Known vs. Discovering Map visibility) through Market Research and Feasibility (pivoting from deep-forking Vizanti/ROSboard to a focused single-screen web UI reusing permissive open-source primitives, and extending supervised manual-mode support to the physical robot host profile) into the 3-wave v1 Intent Backlog (`PU-01`–`PU-07`) and clean dark-mode docked wireframes. Does this combined direction reflect your vision to hand off into Inception?

A. Yes — commit to the focused single-screen web UI direction, unified simulation + physical session foundation, clean dark-mode docked UX, and 3-wave v1 backlog as the approved baseline for Inception
B. Yes, with minor adjustments to scope or wave priorities before entering Inception (please specify in Other)
C. Hold — revisit build-vs-adopt or v1 scope boundaries before starting Inception
D. Not yet decided
X. Other (please specify)

[Answer]: A

## Q2. [Product Owner] Critical risk, safety boundary, and UX-review carry-forward acknowledgment

Four core risk mitigations carry into Inception: (1) dual browser-and-host sub-second deadman stopping over local Wi-Fi, (2) stationary-gated mode transitions so manual commands never race autonomous motion, (3) extending the physical host profile to permit supervised `manual` mode without weakening private robot-link isolation or the 90% Python branch coverage floor, and (4) keeping software completion distinct from physical hardware commissioning and the absence of physical bumpers. In addition, Rough Mockups surfaced two minor ergonomic notes (`R-04` keyboard shortcut vs. focused-button precedence and `R-05` compact mobile portrait placement for optional speed/inhibit elements). How should these be carried into Inception?

A. Acknowledge all four core risk mitigations and the software-vs-hardware commissioning boundary as mandatory Inception constraints, and carry `R-04` and `R-05` forward to Refined Mockups (Stage 2.5)
B. Acknowledge the four core risk mitigations only (leave `R-04` and `R-05` out of the Inception handoff notes)
C. Add extra risk mitigations or stricter safety constraints before entering Inception (please specify in Other)
D. Not ready to acknowledge risks yet
X. Other (please specify)

[Answer]: A

## Q3. [Product Owner] Go / No-Go commitment and Reverse Engineering focus for Inception

With `$0` incremental software cost, solo owner commitment, Ubuntu 26.04 target laptop hosting, and Team Formation skipped as inapplicable for solo work, approving this stage closes Ideation and begins **Inception** at **Reverse Engineering** (Stage 2.1). What is your Go / No-Go decision and priority focus for Inception entry?

A. GO for Inception — direct Reverse Engineering and Requirements Analysis to pay special attention to unifying the session-managed simulation and physical motion-gate/map-session boundaries so Wave 1 (`PU-01`, `PU-02`) builds cleanly on existing code
B. GO for Inception — run a general repository baseline pass with no special Wave 1 focus
C. Conditional GO — proceed to Inception subject to conditions specified in Other
D. NO-GO / Pause this initiative at the end of Ideation
X. Other (please specify)

[Answer]: A

## Q4. [Robot Operator] Stop-button labeling and intermediate control-state handoff (Rough Mockups R-01 & R-03)

Two open Rough Mockups review items affect how Inception Requirements and Refined Mockups specify control states: (`R-01`) standardizing the button label to manual-drive **STOP** across desktop and mobile (avoiding the label `EMERGENCY STOP` since v1 only zeroes manual-mode velocity over Wi-Fi and leaves autonomous start/pause in the terminal CLI, while showing `STOP` disabled when disconnected or outside `Manual Mode`) plus explicitly showing the intermediate `Controlling Tab + Autonomous Mode (Drive Locked)` state; and (`R-03`) whether clicking **Take Control** requires the robot to be stationary even when zero tabs hold control, or only when taking over from another active controlling tab. Which rule should carry into Inception?

A. Standardize on manual-drive "STOP" (disabled outside Manual Mode or when disconnected), explicitly include the "Controlling Tab + Autonomous Mode (Drive Locked)" state, and allow claiming control when zero tabs hold control while requiring the robot to be stationary for mode switches and multi-tab takeovers
B. Standardize on manual-drive "STOP", include the "Controlling Tab + Autonomous Mode (Drive Locked)" state, and require the robot to be completely stationary before ANY "Take Control" click succeeds
C. Carry `R-01` and `R-03` forward undecided for Refined Mockups (Stage 2.5) to resolve later
D. Open to recommendation during Inception Requirements Analysis
X. Other (please specify)

[Answer]: A

## Q5. [Robot Operator] 2D map orientation and robot-centric D-pad labeling handoff (Rough Mockups R-02)

Rough Mockups review item `R-02` highlighted that when `Auto-Follow` keeps the 2D map centered on the robot, the operator needs clear visual harmony between map orientation and the four discrete D-pad actions (`Forward`, `Reverse`, `Turn Left`, `Turn Right`) whenever the robot faces sideways or downward on the map. Which direction should the Initiative Brief hand off to Inception?

A. Keep the 2D map in a fixed world orientation (rotating the robot's heading arrow on the map so the room never spins) and label all four D-pad controls explicitly as robot-relative motion ("Forward", "Reverse", "Turn Left", "Turn Right" with rotation icons)
B. Rotate the 2D map to "heading-up" while driving manually so "Forward" always points toward the top of the screen, with an option to toggle fixed world orientation
C. Commit now to explicit robot-centric D-pad labels ("Forward", "Reverse", "Turn Left", "Turn Right" with rotation icons) and defer fixed-world vs. heading-up map rotation to Refined Mockups (Stage 2.5)
D. Open to recommendation during Inception
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- **Q1 (Unified Ideation alignment)**: Commit to the focused single-screen web UI direction (Option 3 pivot), unified simulation + physical session foundation, clean dark-mode docked UX, and 3-wave v1 backlog (`PU-01`–`PU-07`) as the approved baseline for Inception (`A`).
- **Q2 (Risk, safety boundary & UX-review carry-forward acknowledgment)**: Acknowledge all four core risk mitigations (dual sub-second deadman stopping, stationary mode transitions, physical manual-mode admission preserving link isolation and 90% Python branch coverage, and separation of software readiness from physical hardware/bumper commissioning) as mandatory Inception constraints, and carry minor UX notes `R-04` and `R-05` into Refined Mockups (`A`).
- **Q3 (Go / No-Go commitment & Inception focus)**: GO for Inception — direct Reverse Engineering and Requirements Analysis to pay special attention to unifying the session-managed simulation and physical motion-gate/map-session boundaries so Wave 1 (`PU-01`, `PU-02`) builds cleanly on existing code (`A`).
- **Q4 (Stop-button labeling & intermediate control-state handoff — R-01 & R-03)**: Standardize on manual-drive "STOP" (disabled outside `Manual Mode` or when disconnected rather than labeled `EMERGENCY STOP`), explicitly include the intermediate `Controlling Tab + Autonomous Mode (Drive Locked)` screen state, and allow claiming control when zero tabs hold control while requiring the robot to be stationary for mode switches and multi-tab takeovers (`A`).
- **Q5 (2D map orientation & robot-centric D-pad labeling — R-02)**: Keep the 2D map in a fixed world orientation (rotating the robot's heading arrow so the room never spins) and label all four D-pad controls explicitly as robot-relative motion (`Forward`, `Reverse`, `Turn Left`, `Turn Right` with rotation icons) (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
