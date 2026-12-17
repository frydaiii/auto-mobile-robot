# Feasibility & Constraints — Clarifying Questions

## Q1. [Robot Operator] Which robot runtime modes must the web UI work with?

This repository includes two robot operation setups: the baseline Stage 1 simulation (`mapping.launch.py`, where manual commands flow through the motion command gate and map data is saved manually) and the newer laptop/physical mapping sessions (`laptop_mapping` and `physical_mapping`, which manage saved maps, active discovery, and manual-versus-autonomous mode transitions on the external laptop). Which runtime environments must the first version of the web control UI support?

A. Both the simulation environment and the external-laptop physical robot workflow from day one, using one consistent operator screen
B. Primarily the laptop/physical mapping workflow (which already tracks saved maps, active discovery, and manual vs. autonomous mode), while remaining testable in simulation
C. Only the Stage 1 manual driving and mapping simulation first, deferring physical-robot floor runs to a later iteration
D. Not yet decided — assess the feasibility and trade-offs of supporting both versus starting with one
X. Other (please specify)

[Answer]:A

## Q2. [Robot Operator] Safety constraint when browser input stops or Wi-Fi drops

During physical floor runs or simulation from a phone, tablet, or laptop browser over local Wi-Fi, the operator may release the driving control, lock their phone screen, switch browser tabs, or experience a brief Wi-Fi drop. What safety constraint must govern manual driving from the web UI?

A. Deadman-style hold-to-move: the robot moves only while the operator actively holds a directional input and must automatically come to a stop within a fraction of a second if input stops, the browser tab loses focus, or the local network connection drops
B. Sticky or toggle cruise commands are acceptable as long as an explicit Stop button is visible on the screen
C. Rely strictly on existing robot-side command-timeout stopping without adding browser-side input-release or focus-loss stop safeguards
D. Not yet defined
X. Other (please specify)

[Answer]:A

## Q3. [Robot Operator] Defining "already-discovered map" vs. "discovering map"

Your goal is to display the saved/already-discovered map with the robot's current location when a map already exists, and otherwise display the live growing map during discovery. What condition should determine which state the operator sees?

A. Based on the active robot/mapping session state: when a saved map is loaded/selected for localization, show that known map with current pose; when no saved map exists or an active discovery/mapping run is underway, show the live discovering map with current pose (clearly labeling which state is active)
B. Automatic file check on startup only: if any saved map file exists on the host laptop, always display that static saved map; only show a live discovering map when zero saved maps exist on disk
C. Let the operator manually toggle between "Known Map" and "Discovering Map" views in the browser whenever they want
D. Not yet defined
X. Other (please specify)

[Answer]:A

## Q4. [Product Owner] Threshold for adopting an open-source dashboard vs. minimal custom page

In Market Research, you preferred adopting/configuring a permissive open-source browser dashboard (such as Vizanti or ROSboard) if minimal custom glue suffices (`Option 2`), with a small focused single-screen web UI reusing open-source primitives as the fallback (`Option 3`). Existing open-source dashboards do not natively disable driving controls outside manual mode or automatically label known-map localization versus live map discovery. Where do you set the feasibility boundary for "minimal custom glue"?

A. Adopt an existing open-source dashboard only if our manual-mode interlock and known-vs-discovering map clarity can be achieved through configuration and a thin robot-side adapter without maintaining deep fork edits to the upstream dashboard UI; otherwise pivot to a small focused single-screen UI
B. Prefer forking and modifying an existing open-source dashboard's frontend code directly, even if we have to maintain custom UI patches across upstream updates
C. Only adopt an off-the-shelf dashboard if zero custom glue or robot-side bridging is needed (if any glue is needed, build a focused single-screen UI instead)
D. Open to the architect's recommendation after comparing maintenance risk and integration effort
X. Other (please specify)

[Answer]:A

## Q5. [Product Owner] Mode-switching boundary and manual-mode interlock strictness

In Intent Capture, you confirmed that manual driving controls must be clearly disabled or blocked when the robot is not in manual mode, while leaving mode-switching out of the excluded list (`Q5` option `D` was not excluded). To assess integration constraints with the robot's existing mode gate, how should the v1 web UI handle operating mode?

A. Display the current operating mode clearly and enforce the manual-mode driving interlock (both disabling browser controls and blocking non-manual drive commands on the host), without adding mode-switching buttons to the web UI in v1
B. Display the current operating mode, enforce the manual-mode driving interlock, and also allow the operator to request switching the robot into or out of manual mode from the web UI when stationary
C. Enforce the manual-mode interlock visually in the browser only (no host-side check needed)
D. Defer mode-switching decisions to Scope Definition, provided Feasibility evaluates both read-only mode display and browser mode-switch requests
X. Other (please specify)

[Answer]:B i want to able to switching mode from web UI

## Q6. [Developer] Host environment, skill profile, and dependency constraints

The web UI server/bridge will run on the external target laptop (`Ubuntu 26.04 x86-64, AMD Ryzen 7 8745HS, ~22 GiB RAM`) alongside the existing Python-heavy robot workspace (which enforces a 90% Python test coverage floor and offline local operation). What technology and dependency constraints apply to building and maintaining the web UI?

A. Keep host-side integration in Python alongside the existing robot packages and keep browser assets dependency-light (no heavy frontend build toolchain or external internet CDN fetches at runtime) so a solo Python/robotics developer can maintain and test it easily
B. Comfortable introducing a full JavaScript/TypeScript single-page-app build pipeline (Node.js bundler, npm package tree) into the repository if needed
C. Must install strictly from standard Ubuntu/system packages with zero additional third-party web files or vendored open-source browser scripts
D. No preference — any language or build toolchain is acceptable
X. Other (please specify)

[Answer]:B

## Q7. [Product Owner] Budget, timeline, and compliance constraints

Feasibility checks for budget caps, delivery deadlines, cloud/account restrictions, and regulatory or safety compliance obligations. Given earlier confirmations (zero cloud accounts, local network only, solo owner), which statement accurately captures your budget, timeline, and compliance constraints?

A. Zero software licensing/cloud budget ($0, permissive open-source only), no fixed external calendar deadline (prioritize clean incremental delivery and existing 90% Python test quality), no formal regulatory regime (such as HIPAA/PCI/SOC2), and indoor physical-run safety governed by local Wi-Fi isolation and supervised operator testing
B. Hard calendar deadline applies (must finish by a specific date, trading off test depth or polish if needed)
C. Formal external regulatory, enterprise security, or safety certification requirements apply
D. Additional organizational blockers or change freezes apply
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- **Q1 (Supported robot runtime environments)**: Support both the simulation environment and the external-laptop physical robot workflow from day one, using one consistent operator screen (`A`).
- **Q2 (Manual-driving safety constraint)**: Deadman-style hold-to-move — the robot moves only while the operator actively holds a directional input and automatically comes to a stop within a fraction of a second if input stops, the browser tab loses focus, or the local network connection drops (`A`).
- **Q3 (Known map vs. discovering map condition)**: Determined by the active robot/mapping session state — when a saved map is loaded/selected for localization, show that known map with current pose; when no saved map exists or an active discovery/mapping run is underway, show the live discovering map with current pose and clearly label which state is active (`A`).
- **Q4 (Threshold for adopting an open-source dashboard vs. focused single-screen UI)**: Adopt an existing open-source dashboard only if the manual-mode interlock and known-vs-discovering map clarity (plus mode switching) can be achieved through configuration and a thin robot-side adapter without maintaining deep fork edits to the upstream dashboard UI; otherwise pivot to a small focused single-screen UI (`A`).
- **Q5 (Operating mode display, interlock, and mode switching)**: Display the current operating mode clearly, enforce the manual-mode driving interlock (both disabling browser controls and blocking non-manual drive commands on the host), and allow the operator to request switching the robot into or out of manual mode from the web UI when stationary (`B — "i want to able to switching mode from web UI"`).
- **Q6 (Host environment and frontend build constraints)**: Comfortable introducing a full JavaScript/TypeScript single-page-app build pipeline (Node.js bundler, npm package tree) into the repository if needed alongside the existing Python robot workspace, while preserving offline local runtime operation (`B`).
- **Q7 (Budget, timeline, and compliance constraints)**: Zero software licensing/cloud budget ($0, permissive open-source only), no fixed external calendar deadline (prioritize clean incremental delivery and existing 90% Python test quality), no formal external regulatory regime, and indoor physical-run safety governed by local Wi-Fi isolation and supervised operator testing (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
