# Scope Definition — Clarifying Questions

## Q1. [Product Owner] Simulation launch coverage for v1

In Feasibility, you confirmed that the web control UI must work with both the simulation environment and the external-laptop physical robot workflow from day one (`Q1 A`). Today, the repository has two simulation entry points: (1) the session-managed simulation profile (`laptop_mapping` / `simulation_profiles`, which shares the same saved-map store, active-discovery session state, and manual-versus-autonomous mode switcher concept as the physical robot workflow), and (2) the older standalone Stage 1 manual-mapping launch (`mapping.launch.py`, which has no mode switcher or persistent saved-map session manager). Which simulation boundary should v1 include?

A. Target the unified session-managed runtime for both the simulation profile and the physical robot profile so mode switching, manual driving, and known-versus-discovering map state behave identically in both environments (leaving the legacy standalone Stage 1 launch unchanged)
B. Support both the session-managed simulation/physical profiles AND the legacy standalone Stage 1 simulation launch (`mapping.launch.py`) in v1
C. Replace the legacy standalone Stage 1 keyboard workflow entirely with the session-managed simulation + web UI launch as the primary simulation entry point
D. Not yet decided
X. Other (please specify)

[Answer]: C

## Q2. [Product Owner] Session and map-selection controls vs. pure mode switching in v1

In Feasibility (`Q5 B`), you confirmed that you want to switch operating mode (`manual` <-> `autonomous`) directly from the web UI when stationary, while `Q3 A` confirmed that showing a "Known Map" versus a "Discovering Map" depends on whether a saved map is selected/loaded or an active discovery run is underway. In the current laptop/physical workflow, creating/selecting a saved map or starting/pausing/stopping a mapping session is triggered through a separate terminal command tool. How much session control belongs in the v1 web UI?

A. Mode switching + driving + map viewing only: the web UI switches between `manual` and `autonomous` mode, drives the robot in `manual` mode, and automatically displays whichever known or discovering map the active robot session has loaded (session creation, map file selection, and autonomous start/pause remain in the existing terminal CLI for v1)
B. Include lightweight map/session readiness controls in the web UI as well (for example: selecting an existing saved map vs. starting a new discovering map, and pausing/stopping an active autonomous session so the robot is stationary and ready to switch into `manual` mode without needing a separate terminal CLI)
C. Include full map file management in the web UI (renaming, deleting, exporting, and uploading map files)
D. Not yet decided
X. Other (please specify)

[Answer]:A

## Q3. [Robot Operator] Manual driving controls and optional convenience features (Must-Have vs. Nice-to-Have)

For the single-screen browser layout across laptop/desktop and phone/tablet browsers, core manual driving (forward, reverse, turn left/right, immediate deadman stop) and 2D map + pose viewing with pan/zoom are clearly Must-Haves. How should we prioritize secondary operator conveniences such as adjustable manual speed presets (e.g., slow/normal indoor speed slider within safe motor limits), fault/inhibit banner acknowledgement, or centering the map on the robot?

A. Keep v1 lean: Must-Have = touch + keyboard deadman driving, explicit Stop action, stationary mode switch, connection/mode/map-state status bar, and pan/zoom/re-center 2D map + pose view; treat variable speed sliders and fault-recovery controls as Should-Have / Could-Have only if they add minimal complexity
B. Make an adjustable manual speed limit control and fault/inhibit status + acknowledgement Must-Have in v1 alongside core driving, mode switching, and map pan/zoom/re-center
C. Strip v1 to the bare minimum: fixed-speed manual buttons and static auto-fitted map view only (defer pan/zoom, re-center, speed adjustments, and fault details)
D. Not yet decided
X. Other (please specify)

[Answer]:A

## Q4. [Robot Operator] Multiple browser tabs or devices open at the same time

Because you may have the web UI open on your laptop browser while also opening it on your phone or tablet during a floor walk (with zero user login walls in v1), two browser tabs could be connected to the laptop at the same time. What scope rule should govern concurrent browser tabs in v1?

A. Any connected browser tab can view the live map, pose, and mode simultaneously, while manual driving ownership is held by only one active controlling tab at a time (or explicit "Take Control" lock) so two tabs cannot send conflicting deadman commands simultaneously
B. Single-client assumption for v1: allow multiple tabs to view, and simply reject or overwrite overlapping drive inputs at the host without building a multi-tab control-lock UI
C. Strictly allow only one browser connection to the web server at a time (block a second device from viewing until the first closes)
D. Not yet decided
X. Other (please specify)

[Answer]:A

## Q5. [Product Owner] Delivery sequencing preference across capabilities

All Must-Have capabilities (simulation + physical host manual-mode/mode-switch support, local web gateway, browser map/pose view, and deadman manual driving + mode switching) are required for the v1 release, and there is no fixed external calendar deadline. In what order do you prefer capabilities to be built and demonstrated during incremental delivery?

A. Risk-and-foundation first: (1) unify host-side manual-mode & mode-switch support across simulation and physical profiles + local web gateway boundary, (2) single-screen live known/discovering 2D map + pose + status view, (3) deadman manual driving + stationary mode switching + end-to-end simulation & physical-bench verification
B. User-visible UI first: (1) browser UI shell + manual driving in simulation first, (2) known vs. discovering map + pose rendering, (3) extend host manual-mode & mode-switch support to the physical robot profile last
C. Map visibility first: (1) read-only known vs. discovering map + pose browser viewer across simulation and physical profiles, then (2) add stationary mode switching and deadman manual driving
D. No sequencing preference — order purely by clean technical dependencies
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- **Q1 (Simulation launch coverage for v1)**: Replace the legacy standalone Stage 1 keyboard workflow entirely with the session-managed simulation + web UI launch as the primary simulation entry point, unifying simulation and physical robot runs on the session-managed runtime (`C`).
- **Q2 (Session and map-selection controls in v1)**: Limit the v1 web UI to stationary mode switching (`manual` <-> `autonomous`), manual driving, and automatically displaying whichever known or discovering map the active robot session has loaded, while keeping session creation, map file selection, and autonomous start/pause in the existing terminal CLI (`A`).
- **Q3 (Manual driving controls & secondary conveniences)**: Keep v1 lean — Must-Have covers touch + keyboard deadman driving, explicit Stop action, stationary mode switch, connection/mode/map-state status bar, and pan/zoom/re-center 2D map + pose view; treat variable speed sliders and fault-recovery controls as Should-Have / Could-Have only if they add minimal complexity (`A`).
- **Q4 (Multiple concurrent browser tabs or devices)**: Allow any connected browser tab to view the live map, pose, and operating mode simultaneously, while restricting manual driving ownership to one active controlling tab at a time (or explicit "Take Control" lock) so two tabs cannot send conflicting deadman commands (`A`).
- **Q5 (Delivery sequencing preference)**: Build and demonstrate risk-and-foundation first: (1) unify host-side manual-mode and mode-switch support across simulation and physical profiles plus the local web gateway boundary, (2) single-screen live known/discovering 2D map, pose, and status view, and (3) deadman manual driving, stationary mode switching, and end-to-end simulation and physical-bench verification (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
