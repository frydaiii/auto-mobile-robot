# Market Trends & Sizing Report — Web Control UI

## Upstream Context & Audience Sizing (`TAM / SAM / SOM`)

This report is grounded in `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`) and the confirmed answers in `market-research-questions.md` (`[Q1]`–`[Q5]`).

### Addressable Audience & Commercial Sizing Status
- **Commercial TAM / SAM / SOM**: **Not applicable** (`[Q5]` Option `A`). Confirmed as an internal/personal operator capability for this single robot repository, with no commercial pricing, external customer acquisition, or cloud distribution (`intent-statement.md`, `[Q5]`).
- **Operational Target Audience**: **1 solo builder/operator** accessing the robot locally from laptop/desktop and phone/tablet browsers during floor testing and indoor runs (`intent-statement.md`, `[Q2]`, `[Q5]`).
- **Optimization Objective**: Minimize ongoing maintenance effort and runtime overhead while maximizing operational clarity and manual-control safety (`[Q2 B]`, `[Q3 C]`, `[Q4 A]`, `[Q5 A]`).

---

## Relevant Ecosystem & Technology Signals

Even for a single-operator internal robotics project, shifts in the open-source and commercial robotics tooling ecosystem directly affect which tools are safe to adopt under the owner's non-negotiable constraints (`[Q2 B]`, `[Q3 A–C]`).

### Trend 1: Migration from Host-Bound Desktop Visualizers to Zero-Install Mobile/Web Panels
- **Signal**: Mobile robot builders increasingly replace or supplement desktop-only visualization and terminal keyboard controllers with self-hosted browser UIs so an operator can walk beside a physical robot with a phone or tablet over local Wi-Fi. Open-source projects such as **Vizanti** (`https://github.com/MoffKalast/vizanti`) and **ROSboard** (`https://github.com/dheera/rosboard`) specifically cite smartphone/tablet field usability and eliminating client-side desktop installation as their primary design motivation.
- **Relevance to `intent-statement.md`**: Directly validates the operator's pain point (`[Q1]` Option `A`) and confirms that mature, permissively licensed open-source browser visualizers already target mobile and desktop browsers simultaneously (`[Q2 B]`, `[Q3 C]`).

### Trend 2: Commercialization & Account-Gating of General Robotics Studios ("Open-Core Shift")
- **Signal**: Major general-purpose robotics observability suites have moved toward cloud-tethered commercial models. Notably, **Foxglove** ended open-source development of Foxglove Studio with version 2.0 in early 2024 (`https://foxglove.dev`), introducing proprietary licensing, mandatory account sign-ins for standard builds, and license-file workflows for offline deployments. This triggered open-source forks such as **Lichtblick** (`https://github.com/lichtblick-suite/lichtblick`, MPL-2.0) to preserve self-hosted operation without cloud sign-in.
- **Relevance to `intent-statement.md`**: Reinforces why the owner's explicit constraints in `[Q3 A]` (zero external cloud accounts, paid seats, or internet dependency) and `[Q3 B]` (permissive open-source licensing only) are essential protection against vendor lock-in and sudden workflow breakage during offline floor testing.

### Trend 3: Divergence Between Heavy Multi-Panel Debugging Suites and Focused Operator Consoles
- **Signal**: Browser robotics tools have split into two distinct categories:
  1. *Developer observability studios* (Foxglove, Lichtblick) optimized for large desktop monitors, 3D scenes, bag replay, and multi-panel diagnostics — high memory/CPU footprint and poor phone-screen ergonomics.
  2. *Lightweight self-hosted field UIs* (Vizanti, ROSboard, and focused project-specific operator pages) optimized for low onboard CPU/memory usage, fast load times over local Wi-Fi, and touch-friendly 2D map + pose views (`https://github.com/MoffKalast/vizanti`, `https://github.com/dheera/rosboard`).
- **Relevance to `intent-statement.md`**: Aligns directly with `[Q3 C]` (lightweight runtime and browser footprint suitable for running alongside robot software and viewing smoothly on mobile browsers) and the v1 exclusions in `intent-statement.md` (leaving out 3D scene rendering, camera feeds, and detailed electrical/motor diagnostic charts).

### Trend 4: Project-Specific Operational State & Safety Interlocks Remain Custom Gaps in Generic Tools
- **Signal**: Off-the-shelf open-source web dashboards expose generic telemetry visualizations and raw manual velocity controls (virtual joysticks/keyboards), because every robot defines its own operating modes (manual vs. autonomous/non-manual) and mapping lifecycle states (localizing on an existing saved map vs. actively discovering a new map) differently (`https://github.com/MoffKalast/vizanti`, `https://github.com/dheera/rosboard`).
- **Relevance to `intent-statement.md`**: Explains why pure zero-code adoption of any existing open-source dashboard leaves a gap on `[Q4 A]`. Achieving seamless automatic indication of known-map localization versus live map discovery—and guaranteeing that manual driving inputs are disabled/blocked outside manual mode—requires at least a thin layer of project-specific configuration or glue on top of any adopted open-source tool.

---

## Ecosystem Risk & Opportunity Summary (Technology Radar Framing)

| Tool / Approach Category | Posture for This Initiative | Rationale (`intent-statement.md`, `[Q1]`–`[Q5]`) |
| --- | --- | --- |
| **Permissive OSS lightweight 2D mobile-web dashboards (e.g., Vizanti, ROSboard)** | **Trial / Assess first in Feasibility** | Matches `[Q2 B]` preference to adopt/configure an existing permissive BSD open-source browser tool if custom glue for `[Q4 A]` remains minimal and uncluttered. |
| **Permissive OSS 2D browser rendering/control libraries inside a minimal custom page** | **Assess as bounded fallback** | Low-maintenance fallback if adapting a full existing dashboard requires more invasive pruning/forking than a small purpose-built single-screen page for 1 operator (`[Q5 A]`). |
| **Heavy studio suites (Lichtblick)** | **Hold** | Exceeds lightweight footprint and mobile-browser ergonomics goals (`[Q3 C]`) and adds MPL-2.0 copyleft + multi-panel complexity unnecessary for v1 (`intent-statement.md`). |
| **Proprietary / cloud-account robotics platforms (Foxglove 2.0, cloud fleet SaaS)** | **Reject** | Violates non-negotiable local/offline, zero-account, and permissive open-source constraints (`intent-statement.md`, `[Q3 A]`, `[Q3 B]`). |
