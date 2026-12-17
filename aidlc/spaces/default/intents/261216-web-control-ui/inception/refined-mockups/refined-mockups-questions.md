# Refined Mockups — UX & Visual Design Questions

Already settled from Ideation & Requirements (not re-asked): clean dark-mode single-screen utility layout, docked right rail on desktop (`>= 1024 px`) and bottom thumb dock on mobile (`360 px`–`1023 px`), safe `Read-Only Viewing` default entry, discrete 4-way hold-to-move D-pad + keyboard (`WASD`/Arrows + `Spacebar` `STOP`, never labeled `EMERGENCY STOP`), active-mapping `Stop Mapping` / `Resume` and stationary `Switch to Manual` / `Switch to Auto` flow, `Slow` (50%) / `Normal` (100%) speed presets, plain-language inhibit banner, Auto-Follow + manual pan/zoom + `Re-center on Robot`, and WCAG 2.1 AA (`>= 48x48 px` touch targets, paired icon + text badges).

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [UX / Robot Operator] Placement of `Stop Mapping` / `Resume` and `Switch to Manual` / `Switch to Auto` controls

Where should the context-aware mapping session (`Stop Mapping`, `Resume`) and operating mode (`Switch to Manual`, `Switch to Auto`) actions sit relative to Control Ownership (`Take Control` / `Release Control`) and the manual-drive D-Pad + `STOP` bar?

A. **Dedicated Session & Mode section inside the control dock, directly below Control Ownership and above Speed & D-Pad (Recommended)** — Groups workflow controls cleanly in scan order (`Take/Release Control` -> `Stop Mapping` / `Resume` / `Switch to Manual` / `Switch to Auto` -> `Slow/Normal` -> 4-way D-Pad -> manual-drive `STOP`), keeping `Stop Mapping` physically separated from manual-drive `STOP` on both desktop right rail and mobile bottom dock.
B. **Floating overlay controls in the top-right corner of the 2D map canvas** — Places `Stop Mapping` / `Resume` and mode-switch buttons floating over the map canvas while keeping only ownership, speed, D-Pad, and `STOP` in the control dock.
C. **Compact action buttons embedded in the top status header bar** — Places `Stop Mapping` / `Resume` and mode-switch buttons directly inside the persistent top header next to the Mode badge.
X. Other (please specify)

[Answer]: A

---

## Q2. [UX / Robot Operator] Placement of numeric pose telemetry (`x, y, heading, velocity`) and map camera controls

How should numeric pose/velocity coordinates, staleness age (`Last updated Xs ago`), and map camera controls (`Zoom +`, `Zoom -`, `Re-center on Robot`) be arranged around the 2D occupancy canvas?

A. **Compact bottom-left pose/velocity HUD chip + bottom-right floating `Zoom +` / `Zoom -` / `Re-center on Robot` cluster on the map viewport (Recommended)** — Keeps the center of the 2D map clear while giving instant glanceability for `(x, y, yaw, v, w)` with units and staleness age alongside thumb-reachable camera controls (`>= 48x48 px`).
B. **Numeric pose coordinates inside the control dock + only camera controls on the map** — Keeps the map canvas completely free of coordinate text and stacks numeric telemetry inside the right/bottom control dock.
C. **Hide numeric coordinates behind a collapsible details toggle** — Displays only the directional robot marker and `Localized` / `Pose Unavailable` badge unless the operator expands a telemetry details toggle.
X. Other (please specify)

[Answer]: A

---

## Q3. [UX / Robot Operator] Dark-mode occupancy map & semantic status color palette

Which dark-mode visual token palette best fits indoor robot supervision across laptop and phone screens while meeting WCAG 2.1 AA contrast (`>= 4.5:1` text, `>= 3:1` UI/graphics)?

A. **Slate-dark utility palette with crisp semantic accents (Recommended)** — Deep slate chrome (`#0B1017` app background, `#131A24` panels, `#E6EDF3` primary text), clear occupancy map tones (unknown `#161D27`, free floor `#273447`, obstacles/walls `#F0F6FC`, robot marker `#38BDF8` with crisp white heading chevron), and paired icon+text semantic accents (`Connected`/`Autonomous` emerald `#34D399`, `Manual`/`Discovering` amber `#FBBF24`, `STOP`/fault/offline coral-red `#F87171`, `Known Map`/`Controlling` sky-blue `#38BDF8`).
B. **Pure OLED black (`#000000`) high-contrast monochrome palette with red-only safety accent** — True black surfaces with stark white walls, charcoal free space, and color accent reserved strictly for `STOP` and faults.
C. **Classic RViz-inspired light-gray map inside a dark chrome frame** — Light-gray free floor (`#C8CDD3`), dark-gray unknown (`#3C424A`), and pure black walls (`#000000`) framed by a dark-mode header and control dock.
X. Other (please specify)

[Answer]: A
