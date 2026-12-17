# Rough Mockups & Concept Visualization — Clarifying Questions

## Q1. [Robot Operator] Single-screen layout arrangement across desktop and mobile viewports

Version 1 presents everything in one browser screen across laptop/desktop and phone/tablet devices, without multi-page navigation. How should the status bar, 2D map canvas, and mode/driving controls be arranged across desktop and mobile screens?

A. Map-dominant docked layout: persistent top status bar (connection health, Known vs. Discovering Map badge, active operating mode, control-tab ownership), large 2D map canvas filling the primary workspace, with a side control panel on desktop/tablet landscape and a thumb-reachable bottom control dock on phone portrait
B. Full-bleed map with floating HUD overlays: full-screen 2D map canvas on all devices with compact floating status pills along the top edge and floating mode/driving controls in the bottom corners
C. Fixed 50/50 split layout: equal-sized map and control panels side-by-side on desktop and stacked 50/50 top-and-bottom on mobile
D. Open to the designer's recommendation
X. Other (please specify)

[Answer]: A

## Q2. [Robot Operator] On-screen manual driving control pattern (touch + keyboard)

Manual driving uses hold-to-move deadman behavior (moving only while held, stopping immediately on release or Stop) across mobile touch screens and desktop keyboards/pointers. Which on-screen driving control layout do you prefer?

A. Discrete directional pad (D-pad with distinct Forward, Reverse, Turn Left, and Turn Right hold-to-move buttons plus a large high-contrast Stop button), paired with desktop keyboard hold shortcuts (WASD / Arrow keys to move, Spacebar for immediate Stop)
B. Virtual 2D thumb joystick / drag pad on screen (drag and hold for combined forward/turn motion, snapping back to center on release) plus a large Stop button, paired with WASD / Arrow keys + Spacebar on desktop
C. Discrete D-pad buttons on screen as the low-error primary control, with optional diagonal/combined press support and desktop WASD / Arrow + Spacebar keyboard shortcuts
D. Open to the designer's recommendation
X. Other (please specify)

[Answer]: A

## Q3. [Robot Operator] Map viewport tracking while the robot moves

The 2D map view supports pan, zoom, and re-centering on the robot during both Known Map localization and live Discovering Map runs. How should the map camera behave as the robot moves?

A. Auto-follow robot by default with manual pan override: keep the viewport centered on the robot while moving; as soon as you manually pan or zoom to inspect another area, pause auto-follow and highlight a "Re-center on Robot" button that snaps back and resumes following
B. Manual viewport by default: auto-fit the map once on load, leave the camera stationary while the robot icon moves across the map, and move the viewport only when you pan, zoom, or tap "Re-center on Robot"
C. Lock viewport center onto the robot whenever manual driving is active, and allow free pan/zoom only while stopped or in autonomous mode
D. Open to the designer's recommendation
X. Other (please specify)

[Answer]: A

## Q4. [Robot Operator] Single-tab control ownership ("Take Control") entry flow

Any open browser tab can watch the live map, pose, and operating mode, while only one tab holds active driving and mode-switching control at a time. What user flow should happen when you open a browser tab?

A. Always open in safe Read-Only Viewing mode first — even if no other tab is connected — requiring one deliberate "Take Control" click/tap before mode-switching or manual driving controls unlock (and allowing stationary takeover from another open tab via "Take Control")
B. Auto-grant control if zero other tabs currently hold control, and open additional tabs in "Viewing Only" mode with an explicit "Take Control" button that transfers ownership once the robot is stationary
C. First connected tab keeps control until it explicitly clicks "Release Control" or disconnects (other open tabs can view live map/pose but cannot take over control directly)
D. Open to the designer's recommendation
X. Other (please specify)

[Answer]: A

## Q5. [Product Owner] Visual theme and state-signaling style

This repository has no existing web UI or brand style guide. What visual theme and visual state-distinction style should guide the wireframes and upcoming refined mockups?

A. High-contrast operator utility theme (dark/slate framing around a clear high-contrast 2D occupancy map canvas to reduce indoor glare), using combined text + icon + border cues (never color alone) to distinguish Known Map vs. Discovering Map and Manual Mode (Drive Ready) vs. Autonomous Mode (Drive Locked)
B. Clean light-mode utility theme with minimal framing and clear text/icon status badges
C. Match the device's system light/dark theme automatically while keeping high-contrast text-and-icon status badges
D. No theme preference — optimize purely for instant scannability and low cognitive load
X. Other (please specify)

[Answer]: X Clean dark-mode utility theme with minimal framing and clear text/icon status badges

## Q6. [Product Owner] Accessibility baseline and non-happy-path screen states

Even for a solo operator UI, accessible touch/keyboard ergonomics and explicit degraded-state views help prevent misclicks while walking beside the robot. Which baseline should the wireframes cover?

A. Practical WCAG 2.1 AA operator baseline: minimum 48x48 px touch targets (extra-large Stop target), full keyboard operability with visible focus rings, non-color-only text/icon status indicators, semantic landmarks (`header` / `main` / control region), and explicit wireframed states for Loading/Connecting, Waiting for Active Session/Map, Active Known/Discovering Map, View-Only Tab, and Connection Lost / Motion Inhibited
B. Full WCAG 2.1 AA baseline as in A, plus explicit screen-reader live-region (`aria-live`) announcements for mode changes, connection drops, and control-ownership transfers
C. Essential touch-and-keyboard ergonomics and disconnected/locked states only, without formal WCAG 2.1 AA contrast or landmark targets
D. Open to the designer's recommendation
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- **Q1 (Single-screen layout across desktop & mobile)**: Map-dominant docked layout — persistent top status bar (connection health, Known vs. Discovering Map badge, active operating mode, control-tab ownership), large 2D map canvas filling the main area, with a side control panel on desktop/tablet landscape and a thumb-reachable bottom control dock on phone portrait (`A`).
- **Q2 (On-screen manual driving controls)**: Discrete directional pad (D-pad with distinct Forward, Reverse, Turn Left, and Turn Right hold-to-move buttons plus a large high-contrast Stop button), paired with desktop keyboard hold shortcuts (`WASD` / Arrow keys to move, `Spacebar` for immediate Stop) (`A`).
- **Q3 (Map viewport tracking)**: Auto-follow the robot by default while moving; manual pan or zoom pauses auto-follow and highlights a "Re-center on Robot" button that snaps back and resumes following (`A`).
- **Q4 (Single-tab control ownership entry flow)**: Every newly opened browser tab starts in safe Read-Only Viewing mode first — even when no other tab is connected — requiring one deliberate "Take Control" click/tap before mode switching or manual driving unlocks, and allowing stationary takeover from another open tab (`A`).
- **Q5 (Visual theme & state signaling)**: Clean dark-mode utility theme with minimal framing and clear text/icon status badges (`X — "Clean dark-mode utility theme with minimal framing and clear text/icon status badges"`).
- **Q6 (Accessibility baseline & screen states)**: Practical WCAG 2.1 AA operator baseline — minimum 48x48 px touch targets (extra-large Stop target), full keyboard operability with visible focus rings, non-color-only text/icon status indicators, semantic landmarks (`header` / `main` / control region), and explicit wireframed states for Loading/Connecting, Waiting for Active Session/Map, Active Known/Discovering Map, View-Only Tab, and Connection Lost / Motion Inhibited (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
