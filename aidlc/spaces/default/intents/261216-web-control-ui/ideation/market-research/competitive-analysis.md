# Competitive Analysis & Differentiation Brief — Web Control UI

## Upstream Context & Framing

This analysis builds directly on the approved `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`) and the confirmed answers in `market-research-questions.md` (`[Q1]`–`[Q5]`).

As established in `intent-statement.md` and `[Q5]`, this initiative is **strictly an internal/personal operator capability** for a single robot repository with an addressable audience of one solo builder/operator (`[Q5]` Option `A`). Consequently, "competitors" in this evaluation are **alternative existing robotics operator interfaces and open-source/commercial browser dashboards** that could either replace or serve as the foundation for the web control UI (`[Q2]` Option `B`).

---

## 1. Landscape of Existing Alternatives

### Direct & Indirect Alternatives Evaluated

1. **Current Baseline — Separate Desktop Visualization + Terminal Keyboard Tools** (`[Q1]` Option `A`, `intent-statement.md`)
   - *Category*: Indirect substitute (incumbent workflow).
   - *Overview*: Standard desktop map visualization paired with a separate terminal window for keyboard driving commands on the host computer.
   - *Source*: Confirmed operator baseline in `intent-statement.md` and `market-research-questions.md` `[Q1]`.

2. **Vizanti** (Open-Source Mobile-Friendly Robotics Web Visualizer)
   - *Category*: Direct open-source browser alternative / primary adoption candidate.
   - *Overview*: Self-hosted, browser-based 2D visualization and teleoperation dashboard designed for laptops, smartphones, and tablets over local Wi-Fi without internet access. Licensed under the permissive **BSD 3-Clause** license.
   - *Source*: Vizanti project repository and documentation (`https://github.com/MoffKalast/vizanti`, Open Robotics community announcements).

3. **ROSboard** (Open-Source Lightweight Browser Topic Dashboard)
   - *Category*: Direct open-source browser alternative / lightweight adoption candidate.
   - *Overview*: Lightweight self-hosted browser dashboard created for viewing live 2D occupancy maps, robot poses, and telemetry from mobile phones, tablets, and desktop browsers with minimal idle resource overhead. Licensed under the permissive **BSD** license.
   - *Source*: ROSboard project repository (`https://github.com/dheera/rosboard`).

4. **Lichtblick** (Open-Source Studio Dashboard Fork)
   - *Category*: Adjacent open-source multi-panel observability suite.
   - *Overview*: Community/enterprise open-source fork of the legacy Foxglove Studio codebase, self-hostable without cloud sign-in walls. Licensed under **Mozilla Public License 2.0 (MPL-2.0)** (weak copyleft).
   - *Source*: Lichtblick project repository (`https://github.com/lichtblick-suite/lichtblick`).

5. **Foxglove 2.0** (Commercial Robotics Observability Platform)
   - *Category*: Commercial / proprietary robotics dashboard.
   - *Overview*: General-purpose browser and desktop robotics studio that transitioned in version 2.0 (early 2024) from open source to a proprietary commercial model integrated with cloud accounts and license keys.
   - *Source*: Foxglove 2.0 licensing and product documentation (`https://foxglove.dev`).

---

## 2. Feature & Constraint Comparison Matrix

Ratings (`Strong` / `Adequate` / `Weak` / `Absent` / `Disqualified`) evaluate each option against the confirmed outcomes in `intent-statement.md` and non-negotiable constraints in `market-research-questions.md` (`[Q3]`, `[Q4]`).

| Capability / Constraint | Target Web Control UI (`intent-statement.md`) | Desktop + Terminal Baseline (`[Q1]`) | Vizanti (BSD-3) | ROSboard (BSD) | Lichtblick (MPL-2.0) | Foxglove 2.0 (Proprietary) |
| --- | --- | --- | --- | --- | --- | --- |
| **Single browser screen (no separate terminal + desktop windows)** (`intent-statement.md`, `[Q1]`) | **Strong** | Absent | Strong | Adequate | Adequate | Adequate |
| **Smooth phone/tablet & laptop/desktop browser ergonomics** (`intent-statement.md`, `[Q2]`, `[Q3 C]`) | **Strong** | Absent | Strong (touch + keyboard oriented) | Strong (mobile-first viewer) | Weak (desktop multi-panel layout) | Weak (desktop multi-panel layout) |
| **100% local/offline operation; zero cloud accounts or paid seats** (`intent-statement.md`, `[Q3 A]`) | **Strong** | Strong | Strong | Strong | Strong | **Disqualified** (account/license gated) |
| **Permissive open-source license, no proprietary lock-in** (`[Q3 B]`) | **Strong** | Strong | Strong (BSD-3-Clause) | Strong (BSD) | Adequate (MPL-2.0 file-level copyleft) | **Disqualified** (Proprietary) |
| **Lightweight runtime & browser footprint alongside robot software** (`[Q3 C]`) | **Strong** | Adequate | Strong | Strong | Weak (heavy studio bundle) | Weak (heavy studio bundle) |
| **Browser manual driving & stopping** (`intent-statement.md`) | **Strong** | Weak (terminal-only) | Strong (built-in virtual joystick/keyboard) | Weak (viewer-focused; requires custom control widget) | Weak (requires custom teleop panel/setup) | Weak (requires teleop panel + account) |
| **Strict manual-mode-only driving interlock (disabled outside manual mode)** (`intent-statement.md`, `[Q4 A]`) | **Strong** | Absent | **Absent natively** (requires custom glue) | **Absent natively** (requires custom glue) | **Absent natively** | **Absent natively** |
| **Automatic known-map localization vs. live discovering-map clarity** (`intent-statement.md`, `[Q4 A]`) | **Strong** | Weak (manual topic/window inspection) | **Weak natively** (renders maps, but manual topic selection rather than automatic state view) | **Weak natively** (manual topic selection) | **Weak natively** | **Weak natively** |
| **Focused v1 boundary (avoids clutter from excluded waypoints, 3D, camera, cloud)** (`intent-statement.md`) | **Strong** | Adequate | Adequate (ships extra mission/node tools that need hiding or pruning) | Adequate (generic topic list UI) | Weak (complex multi-panel workspace) | Weak (complex multi-panel workspace) |

---

## 3. Positioning Map

The two dimensions that matter most to the solo robot operator (`intent-statement.md`, `[Q1]`–`[Q4]`) are:
- **Horizontal axis**: *Mobile & Local Floor-Run Ergonomics* (Host-bound / Heavy Desktop Studio `-->` Lightweight Phone, Tablet & Laptop Browser).
- **Vertical axis**: *Workflow Specificity & Safety Interlock Fit* (Generic Unaware Topic Viewer `-->` Mode-Interlocked Manual Control + Automatic Known/Discovering Map Clarity).

```
                    HIGH WORKFLOW SPECIFICITY & SAFETY INTERLOCK FIT
                                           ^
                                           |
                                           |      +-----------------------------------+
                                           |      | Target v1 Web Control UI          |
                                           |      | (Adopted OSS base + minimal glue  |
                                           |      |  OR focused single-screen UI)     |
                                           |      +-----------------------------------+
                                           |
   HOST-BOUND /                            |                        Vizanti (BSD-3)
   HEAVY DESKTOP  <------------------------+------------------------------------------> LIGHTWEIGHT
   STUDIO                                  |                        ROSboard (BSD)      DESKTOP + MOBILE
                                           |                                            BROWSER
        Lichtblick (MPL-2.0)               |
        Foxglove 2.0 (Disqualified:        |
          cloud account & proprietary)     |
        Desktop + Terminal Baseline [Q1]   |
                                           v
                    GENERIC / MODE-UNAWARE VISUALIZATION & TELEOP
```

**Positioning takeaway**: Permissive open-source tools like **Vizanti** and **ROSboard** already solve the horizontal move (lightweight local web serving that works smoothly on phones, tablets, and laptops without cloud accounts), but stop short on the vertical axis because generic dashboards do not natively understand this robot's manual-mode interlock or automatically distinguish an already-discovered map from an active map-discovery session (`[Q4]` Option `A`).

---

## 4. SWOT Analysis (Adopting/Configuring an Existing Open-Source Dashboard per `[Q2 B]`)

| | Helpful | Harmful |
| --- | --- | --- |
| **Internal (This Robot Repository & Solo Owner)** | **Strengths**: Clear, narrow v1 scope in `intent-statement.md`; sole decision-maker (`[Q5 A]`) can trim or adapt open-source UI code without multi-team bureaucracy; existing simulation and mapping foundation already established. | **Weaknesses**: Solo maintainer bandwidth (`[Q5 A]`) means maintaining a large forked dashboard or complex multi-panel configuration could create unnecessary upkeep if customization goes beyond minimal glue. |
| **External (Open-Source Browser Robotics Ecosystem)** | **Opportunities**: Permissive BSD-licensed browser tools (especially Vizanti and ROSboard) already provide touch/keyboard controls and 2D occupancy-grid + pose rendering offline (`[Q3 A]`, `[Q3 B]`, `[Q3 C]`). | **Threats**: Flagship commercial tools (such as Foxglove 2.0) closed their licenses and added account walls; generic open-source dashboards send raw driving commands without enforcing a robot-specific manual-mode interlock unless adapted (`[Q4 A]`). |

### Actionable SWOT Strategies
- **Strengths + Opportunities**: Evaluate adapting a permissive BSD-licensed, mobile-ready open-source dashboard (starting with **Vizanti** or **ROSboard**) by hiding out-of-scope panels and adding only the minimal glue needed for manual-mode interlocking and automatic known-vs-discovering map state display (`[Q2 B]`, `[Q4 A]`).
- **Weaknesses + Threats**: Set a strict "minimal glue" guardrail for the next stage (**Feasibility & Constraints**): if retrofitting the manual-mode safety interlock and automatic map-state switching into an existing dashboard requires invasive fork maintenance, fall back to reusing lightweight open-source 2D canvas/control primitives in a small single-screen page rather than maintaining a sprawling fork.

---

## 5. Differentiation Strategy Brief

Because commercial market share is out of scope (`[Q5]` Option `A`), "differentiation" defines **what this project's web control UI must do differently from an unmodified off-the-shelf tool** to succeed against `intent-statement.md`:

1. **Table-Stakes (Reuse/Adopt Rather Than Reinvent Where Practical)** (`[Q2 B]`, `[Q3]`):
   - Local browser access from laptop/desktop and phone/tablet over the local network with zero cloud accounts, zero internet dependency, permissive open-source licensing, 2D occupancy map + current robot pose display, and touch/keyboard manual driving input.
2. **Project-Specific Differentiators (Must Be Guaranteed by Project Configuration or Minimal Glue)** (`intent-statement.md`, `[Q4 A]`):
   - **Strict Manual-Mode Safety Interlock**: Manual driving controls are visibly disabled and blocked whenever the robot is not in manual mode so browser inputs can never conflict with non-manual operation (`intent-statement.md`, `[Q4 A]`).
   - **Automatic Known-Map vs. Discovering-Map Presentation**: Instead of forcing the operator to manually hunt through raw data streams, the single screen automatically displays the already-discovered map with current pose when a map exists, and displays the live growing map with current pose during active discovery, making the active mapping state immediately obvious (`intent-statement.md`, `[Q4 A]`).
   - **Zero-Clutter v1 Boundary**: Excludes autonomous click-to-navigate goals, waypoint/map editing, cloud/login prompts, and camera/3D/electrical diagnostic clutter (`intent-statement.md`).
