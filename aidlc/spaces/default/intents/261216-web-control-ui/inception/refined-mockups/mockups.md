# Refined Mockups & Responsive Screen Architecture — `web-control-ui`

## 1. Upstream Grounding & Evolution from Rough Mockups

These mid-to-high fidelity mockups evolve Ideation's `wireframes.md` and `user-flow.md` to satisfy every approved requirement and user story across:
- `requirements.md` (`FR1`–`FR7`, `NFR1`–`NFR9`),
- `stories.md` (`US1.1`–`US5.3`) and `personas.md` (`P1`–`P3`),
- `team-practices.md` (100% offline/no-CDN runtime, `>= 90%` multi-language automated test coverage),
- `component-inventory.md` (`User Interface: None` — greenfield UI layer integrated with `amr_bringup` local gateway), and
- `refined-mockups-questions.md` (`[Q1 A]`, `[Q2 A]`, `[Q3 A]`).

### Key Refinements Applied Since Ideation
1. **Context-Aware Active Mapping Controls (`US4.1`, `US4.2`, `[Q1 A]`)**: Replaced Ideation's static `Switch to Manual` button with the dedicated **Session & Mode** card inside the control dock: while autonomous mapping is `running`/`recovering`, `Switch to Manual` is hidden and **`Stop Mapping`** is shown; pressing `Stop Mapping` pauses cleanly and reveals both **`Switch to Manual`** and **`Resume`** (hiding `Resume` whenever no paused resumable session exists); in `manual` mode, **`Switch to Auto`** checks stationarity before returning safely to paused autonomous state.
2. **Strict Software Stop Labeling (`US5.1`, `FR4.2`, `C-06`)**: Corrected Ideation State 2B's mobile `EMERGENCY STOP` label to **`STOP`** (`aria-label="Stop Drive"`), physically separated from `Stop Mapping` to eliminate operator and screen-reader confusion.
3. **Committed Secondary Features (`US4.3`, `US5.2`)**: Promoted the **`Slow` (50%) / `Normal` (100%)** manual speed preset toggle (defaulting to `Slow` on manual entry) and the read-only **plain-language host inhibit banner** from conditional Ideation slots into permanent dark-mode UI regions.
4. **Map HUD & Slate-Dark Tokens (`[Q2 A]`, `[Q3 A]`)**: Added the bottom-left pose/velocity/freshness HUD chip (`x`, `y`, `yaw`, `v`, `w` with units and `"Last updated Xs ago"` staleness badge), bottom-right floating `Zoom +` / `Zoom -` / `Re-center on Robot` cluster, and WCAG 2.1 AA slate-dark visual tokens (`design-system-mapping.md`).

> **Interactive Offline Preview**: Open [mockups-preview.html](file:///home/manh/Desktop/Code/auto-mobile-robot/aidlc/spaces/default/intents/261216-web-control-ui/inception/refined-mockups/mockups-preview.html) in any browser to click through all 8 screen states interactively without scripts or internet access.

---

## 2. Information Architecture & Spatial Layout Grid

```
+=============================================================================+
| HEADER (56px desktop / compact 2-row mobile, sticky top)          [UX2.5.1] |
| [o Connected] [Map: Known / Discovering] [Mode: Auto / Manual]              |
| [Control: Read-Only / Controlling] [Pose: Localized / Unavailable]          |
+=============================================================================+
| OPTIONAL INHIBIT / FAULT BANNER (role="alert", auto-clears)       [UX4.3.1] |
+=====================================================+=======================+
| MAIN 2D MAP WORKSPACE (>=65% desktop, >=55% mobile) | CONTROL DOCK          |
| [UX2.1.1, UX2.2.1, UX2.3.1]                         | (340px right rail /   |
|                                                     |  bottom thumb sheet)  |
|   Fixed-world occupancy canvas                      |                       |
|   - Unknown:  #161D27                               | 1. Control Ownership  |
|   - Free:     #273447                               |    [Take/Release]     |
|   - Walls:    #F0F6FC                               |    [UX3.1.1, UX3.2.1] |
|   - Robot:    #38BDF8 + white chevron               |                       |
|                                                     | 2. Session & Mode     |
|                                                     |    [Stop Mapping] OR  |
|                                                     |    [Switch Manual +   |
|                                                     |     Resume] OR        |
|                                                     |    [Switch to Auto]   |
|                                                     |    [UX4.1.1, UX4.2.1] |
|                                                     |                       |
| +-------------------------+   +------------------+  | 3. Speed Preset       |
| | POSE & VELOCITY HUD     |   | [ + ] [ - ]      |  |    [Slow 50% | Norm]  |
| | x: 1.24m y: -0.38m      |   | [Re-center]      |  |    [UX5.2.1]          |
| | yaw: 88 deg  0.00 m/s   |   +------------------+  |                       |
| | Updated <1s ago         |         [UX2.4.1]       | 4. Manual Drive Pad   |
| +-------------------------+                         |    4-way D-Pad        |
|          [UX2.5.1]                                  |    [STOP] (Stop Drive)|
|                                                     |    [UX5.1.1]          |
+=====================================================+=======================+
```

---

## 3. High-Fidelity Screen States

### State 1 — Safe Entry: Read-Only Viewing on Known Map (Desktop `1440x900`)
- **Stories**: `US2.1`, `US2.2`, `US2.3`, `US2.5`, `US3.1` (`UX2.1.1`, `UX2.5.1`, `UX3.1.1`)
- **Visual & Interactive State**:
  - Top header shows `Connected`, `Known Map`, `Autonomous`, `Read-Only · No Active Controller`, and `Localized`.
  - Map canvas renders the saved floor plan centered on the cyan robot chevron in Auto-Follow mode (`Following Robot` subtle pill on `Re-center` button).
  - Control Dock shows primary sky-blue **`Take Control`** button (`48px` height); Session & Mode, Speed Presets, D-Pad, and **`STOP`** are visibly disabled (`opacity: 0.45`, `aria-disabled="true"`).

### State 2 — Controlling Tab During Active Autonomous Mapping (`Stop Mapping` Active)
- **Stories**: `US2.1`, `US2.2`, `US4.1` (`UX2.1.1`, `UX4.1.1`)
- **Visual & Interactive State**:
  - Top header shows `Connected`, `Discovering Map` (amber badge + radar icon), `Autonomous`, `Controlling`, and `Localized`.
  - Session & Mode card hides `Switch to Manual` and `Resume`, showing a single full-width amber-outlined **`Stop Mapping`** button (`aria-label="Stop Mapping"`, `>= 48px` height) with helper text `"Pause exploration before switching to manual"`.
  - While `LaptopMappingService` transitions through `saving`, `Stop Mapping` shows inline `Pausing...` disabled state until the checkpoint commits.
  - Manual D-Pad and `STOP` remain disabled because robot mode is `Autonomous`.

### State 3 — Controlling Tab After Pressing `Stop Mapping` (`Paused` Autonomous State)
- **Stories**: `US4.1`, `US4.2` (`UX4.1.1`, `UX4.2.1`)
- **Visual & Interactive State**:
  - Autonomous mapping is cleanly paused and robot velocity is `0.00 m/s`.
  - Session & Mode card reveals two equal-prominence `>= 48px` buttons side-by-side (or stacked on narrow mobile):
    - **`Switch to Manual`** (amber primary action — switches motion gate to `manual` with `Slow` preset selected), and
    - **`Resume`** (emerald secondary action — continues paused mapping session).
  - When no resumable paused session exists (`AutoIdle`, newly loaded `stopped`/`ready` map, or `faulted`), `Resume` is omitted so only `Switch to Manual` is shown.

### State 4 — Controlling Tab in `Manual` Mode with Pan Override & Live Driving (Desktop `1440x900`)
- **Stories**: `US2.3`, `US2.4`, `US4.2`, `US5.1`, `US5.2` (`UX2.3.1`, `UX2.4.1`, `UX4.2.1`, `UX5.1.1`, `UX5.2.1`)
- **Visual & Interactive State**:
  - Top header highlights `Manual` (amber pill + steering icon) and `Controlling` (sky-blue pill).
  - Live robot pose continues updating on the 2D canvas at `>= 5 Hz` even though autonomous mapping is paused (`US2.3`).
  - Operator manually dragged the map -> bottom-right **`Re-center on Robot`** button switches to high-contrast sky-blue active outline (`Auto-Follow Paused`).
  - Control Dock displays:
    1. `Release Control` (subtle secondary button),
    2. **`Switch to Auto`** (stationary check on press),
    3. Speed preset segmented toggle: **`Slow (50% · 0.075 m/s)`** [selected by default on entering manual] | **`Normal (100% · 0.15 m/s)`**,
    4. 4-way hold-to-move D-Pad (`Forward ▲`, `Turn Left ◀`, `Reverse ▼`, `Turn Right ▶`, each `>= 56x56 px` with `8 px` gaps and `WASD / Arrows` hint),
    5. Full-width coral-red **`STOP`** bar (`56 px` desktop / `64 px` mobile height, `aria-label="Stop Drive"`, hint `Spacebar`).

### State 5 — Mobile Portrait Active Manual Control (`360x740`, Bottom Thumb Dock)
- **Stories**: `US5.1`, `US5.2`, `US5.3` (`UX0.0.1`, `UX5.3.1`)
- **Visual & Interactive State**:
  - Compact two-row top status header with zero horizontal scroll (`360 px` safe).
  - Upper 56% viewport: 2D occupancy canvas with compact bottom-left pose HUD chip and bottom-right `Zoom +` / `Zoom -` / `Re-center` (`48x48 px` targets).
  - Lower 44% thumb sheet: compact single row (`Switch to Auto` | `Release`), `Slow` / `Normal` toggle, centered thumb-ergonomic 4-way D-Pad (`touch-action: none; user-select: none`), and full-width `64 px` **`STOP`** button pinned at bottom safe area.

### State 6 — Loading / Connecting State
- **Stories**: `US1.5`, `US2.1` (`UX1.5.1`, `UX2.1.1`)
- **Visual & Interactive State**:
  - Top header shows `Connecting...` and `Map Pending`; map canvas shows subtle dark skeleton grid with plain text `"Connecting to local robot gateway..."`; all controls disabled fail-closed.

### State 7 — Empty State (`No Map Loaded`)
- **Stories**: `US1.2`, `US2.1` (`UX2.1.1`)
- **Visual & Interactive State**:
  - Gateway is `Connected`, mode is `Autonomous` (stationary), map badge reads `No Map Loaded`.
  - Map canvas shows a clear empty-state panel distinct from Loading and Error: `"No Map Loaded — Start a new map or load a saved map from laptop_mapping_operator CLI to view live occupancy data."`
  - Operator may still claim control and switch to `Manual` if permitted by the host profile, while pose shows `Pose Unavailable` (`n/a`) until localization is valid.

### State 8 — Error, Inhibit, Displaced Tab & Offline / Stale Data States
- **Stories**: `US1.5`, `US2.3`, `US2.5`, `US3.2`, `US4.3` (`UX1.5.1`, `UX2.3.1`, `UX3.2.1`, `UX4.3.1`)
- **Visual & Interactive State**:
  - **Inhibit Banner (`role="alert"`)**: Plain-language escaped text banner directly under the header (e.g., `"Robot is moving — stop before switching to Auto"`, `"Cannot take control while the robot is moving"`, or `"Control transferred to another browser tab"`). Wraps cleanly on `360 px` screens and auto-clears when resolved.
  - **Offline / Connection Lost**: Header switches to coral-red `Reconnecting` / `Disconnected` badge; map dims slightly with explicit freshness badge `"Last updated 4s ago"`; all driving and mode buttons immediately disable; browser reconnects with capped backoff (`0.5 s` -> `5 s`) and returns in `Read-Only Viewing`.
  - **Pose Unavailable**: Header badge reads `Pose Unavailable`, HUD displays `x: n/a · y: n/a · yaw: n/a`, and the map never snaps the robot marker to `(0, 0)`.

---

## 4. Responsive Breakpoint Specification

| Breakpoint | Width Range | Layout Structure | Minimum Touch Target | Map Area Share |
|---|---|---|---|---|
| **Mobile Portrait** | `360 px` – `767 px` | Vertical stack: compact 2-row header, top 2D map viewport, bottom thumb-accessible control sheet | `48x48 px` (`64 px` height `STOP`) | `>= 55%` height |
| **Compact Tablet / Mobile Landscape** | `768 px` – `1023 px` | Single-row wrapping header, left 62% 2D map viewport, right 38% (`300 px`–`340 px`) docked control rail | `48x48 px` (`56 px` height `STOP`) | `>= 60%` width |
| **Desktop / Laptop** | `>= 1024 px` | Single-row `56 px` header, left fluid 2D map viewport (`>= 65%`), right `340 px`–`360 px` docked control rail | `48x48 px` (`56 px` height `STOP`) | `>= 65%` width |
