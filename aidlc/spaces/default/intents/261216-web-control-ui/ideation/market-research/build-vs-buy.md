# Build vs. Adopt Assessment — Web Control UI

## Upstream Context & Decision Framing

This assessment evaluates how best to deliver the outcomes defined in `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`) given the owner's confirmed direction in `market-research-questions.md` (`[Q1]`–`[Q5]`):

- **Owner's Preferred Posture (`[Q2]` Option `B`)**: *Adopt or configure an existing open-source browser robotics dashboard if one meets the confirmed v1 needs with minimal custom glue.*
- **Non-Negotiable External Tool Constraints (`[Q3]` Options `A, B, C`)**:
  1. 100% local/offline operation with zero external cloud accounts, paid seats, or internet dependency (`[Q3 A]`, `intent-statement.md`).
  2. Permissive open-source licensing only, with no proprietary lock-in or commercial-tier gates (`[Q3 B]`).
  3. Lightweight runtime and browser footprint that runs alongside robot software and works smoothly on phone, tablet, and laptop/desktop browsers (`[Q3 C]`, `intent-statement.md`).
- **Mandatory Project-Specific Differentiator (`[Q4]` Option `A`)**: Seamless, automatic distinction between localizing on an already-discovered map versus viewing a live discovering map, paired with a strict manual-mode-only driving interlock (`intent-statement.md`).
- **Maintenance Horizon (`[Q5]` Option `A`)**: Solo operator/maintainer for this single robot repository — minimize long-term maintenance burden.

---

## 1. Candidate Options Evaluated

Because commercial SaaS / proprietary platforms are disqualified by `intent-statement.md` and `[Q3 A–B]`, the real decision is across three open-source delivery options:

1. **Option 1 — Pure Off-the-Shelf Open-Source Dashboard (Zero Custom Glue)**
   - Install an existing permissive open-source web dashboard (such as Vizanti or ROSboard) completely unmodified.
2. **Option 2 — Adopt & Configure an Open-Source Browser Dashboard + Minimal Project Glue (Preferred Candidate per `[Q2 B]`)**
   - Adopt a permissive BSD-licensed, mobile-friendly open-source browser robotics dashboard (primarily evaluating **Vizanti** `https://github.com/MoffKalast/vizanti` or **ROSboard** `https://github.com/dheera/rosboard`) configured to show only the v1 2D map, robot pose, and manual driving controls, paired with a thin project-owned integration layer that enforces the manual-mode safety interlock and automatically presents the known-map versus discovering-map state.
3. **Option 3 — Focused Single-Screen Custom Web UI Reusing Open-Source Primitives (Fallback)**
   - Build a small, single-screen browser page dedicated strictly to the two `intent-statement.md` capabilities (manual-mode-interlocked driving + automatic known/discovering 2D map and pose view), reusing permissive open-source browser primitives rather than building a full dashboard suite.

---

## 2. Weighted Build-vs-Adopt Evaluation Matrix

Scored from `-2` (strongly favors adopting existing open-source dashboard) to `+2` (strongly favors custom build), evaluated against `intent-statement.md` and `[Q2]`–`[Q5]`:

| Evaluation Factor | Pure Off-the-Shelf OSS (Option 1) | Adopt OSS Dashboard + Minimal Glue (Option 2 — `[Q2 B]`) | Focused Custom Single-Screen UI (Option 3) | Score (`-2` Adopt to `+2` Build) |
| --- | --- | --- | --- | --- |
| **Alignment with owner posture (`[Q2 B]`)** | High, if requirements were generic | **Exact match** to confirmed preference ("adopt/configure if minimal custom glue suffices") | Fallback only if existing dashboards require excessive fork glue | `-1` (Favors Option 2) |
| **Time to initial working browser view** | Fastest (minutes to hours) | Fast (reuses existing 2D occupancy map canvas, zoom/pan, and touch joystick) | Moderate (must assemble 2D map rendering + touch/keyboard input screen) | `-1` (Favors Option 2) |
| **Strict manual-mode driving interlock (`intent-statement.md`, `[Q4 A]`)** | **Fails** — generic teleop widgets allow publishing velocity commands regardless of robot mode | **Achievable with glue** — must verify that UI control state and robot-side gating cleanly disable/block driving outside manual mode | **Native fit** — UI and backend contract designed directly around manual-mode state | `+1` (Requires glue in Option 2) |
| **Automatic known-map vs. discovering-map visibility (`intent-statement.md`, `[Q4 A]`)** | **Fails** — user must manually select/interpret raw streams | **Achievable with glue** — configure/bridge active map + state indicator into one view without manual topic picking | **Native fit** — single map surface explicitly driven by known vs. discovering state | `+1` (Requires glue in Option 2) |
| **v1 scope discipline & zero clutter (`intent-statement.md`)** | **Weak** — exposes out-of-scope waypoint, node, parameter, or diagnostic panels | **Adequate** — requires hiding/disabling out-of-scope widgets (e.g., Vizanti mission/waypoint tools) via configuration | **Strong** — contains zero out-of-scope controls by construction | `+1` (Manageable if config-driven) |
| **Licensing & offline local operation (`[Q3 A]`, `[Q3 B]`)** | **Strong** for Vizanti / ROSboard (BSD, 100% local/offline) | **Strong** (BSD 3-Clause / BSD permits local modification and bundling without accounts) | **Strong** (100% project-owned + permissive libraries) | `0` (Tie — both satisfy `[Q3 A–B]`) |
| **Runtime & mobile browser footprint (`[Q3 C]`)** | **Strong** (Vizanti & ROSboard are built for phone/tablet + onboard hosting) | **Strong** (lightweight Python/static web footprint, mobile touch support included) | **Strong** (minimal static assets) | `-1` (Favors reusing proven mobile touch/pinch-zoom map UX) |
| **Long-term solo maintenance burden (`[Q5 A]`)** | Lowest *if* it met requirements (it does not) | **Low if configuration/adapter-only**; **High if deep fork edits are required** | **Low-to-Moderate** (small surface area, but owner maintains all UI code) | `0` (Hinges on fork invasiveness) |

---

## 3. Recommendation & Feasibility Gate Criteria

### Recommended Direction: **Option 2 (Adopt & Configure Permissive Open-Source Dashboard + Minimal Project Glue), Subject to Feasibility Verification**

In direct alignment with `[Q2]` Option `B`:
1. **Eliminate Commercial / Cloud-Gated Tools Immediately**: Disqualify **Foxglove 2.0** (proprietary license, account/sign-in requirements) and deprioritize **Lichtblick** (heavy desktop studio footprint, MPL-2.0 copyleft, weak phone ergonomics) under `[Q3 A–C]`.
2. **Eliminate Unmodified Zero-Glue Adoption (Option 1)**: Unmodified off-the-shelf installation cannot satisfy the two core requirements in `intent-statement.md` and `[Q4 A]` — enforcing that manual driving controls are disabled/blocked outside manual mode and automatically distinguishing an already-discovered map from a live discovering map.
3. **Carry Option 2 Forward as Primary Candidate into Stage 1.3 (Feasibility & Constraints)**:
   - Evaluate **Vizanti** (BSD-3-Clause; already includes mobile touch joystick + keyboard driving + 2D occupancy map + robot pose offline) as the leading open-source adoption candidate, alongside **ROSboard** (BSD; ultra-lightweight mobile 2D map viewer, though lacking built-in mode-aware driving controls).
   - **Concrete "Minimal Glue" Feasibility Threshold (Hypothesis to Validate in Stage 1.3)**:
     - *Hypothesis*: An existing permissive open-source browser dashboard (such as Vizanti) can meet `intent-statement.md` and `[Q4 A]` via configuration plus a thin project-owned state/interlock adapter—**without** maintaining an invasive, brittle fork of the upstream dashboard's core codebase.
     - *Decision Rule for Feasibility*: If Stage 1.3 confirms that hiding excluded v1 panels (waypoints, diagnostics, node controls) and enforcing the manual-mode interlock + automatic known/discovering map view requires only lightweight configuration and a small robot-side bridge, **commit to Option 2**. If Stage 1.3 finds that upstream dashboard constraints prevent cleanly disabling driving controls when not in manual mode without heavily rewriting the upstream UI, **pivot cleanly to Option 3** (focused single-screen UI reusing permissive open-source components) so solo maintenance (`[Q5 A]`) stays low.
