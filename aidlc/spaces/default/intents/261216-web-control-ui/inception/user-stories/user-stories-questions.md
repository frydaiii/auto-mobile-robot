# User Stories — Story Plan & Clarifying Questions

## Proposed Story Plan

- **Source Inputs**: `requirements.md` (`FR1`–`FR7`, `NFR1`–`NFR9`), `business-overview.md`, `component-inventory.md`, `team-practices.md`.
- **Persona Development Approach**: Define concise, realistic operator and developer personas grounded in the local-LAN single-team deployment (desktop/mobile active robot operator, concurrent read-only observer, and robotics developer/maintainer) with explicit goals, pain points, device contexts, and priority ranking.
- **Story Format & Standards**:
  - Standard user story format: `"As a [persona], I want [goal], so that [benefit]."`
  - Stable IDs: `US{group}.{seq}` for each story and `AC{group}.{seq}.{criterion}` (3–5 Given/When/Then acceptance criteria per story, covering both happy paths and failure/edge cases).
  - INVEST compliance notes and explicit dependencies for every story.
- **Prioritization**: MoSCoW (`Must Have` / `Should Have` / `Could Have` / `Won't Have`) aligned with `requirements.md` priorities to feed Delivery Planning's MVP boundary and risk-ordered waves (`Wave 1` host/gateway foundation -> `Wave 2` live map & status -> `Wave 3` mode switch & deadman manual driving).
- **Traceability**: Map every upstream requirement ID (`FR1.1`–`FR7.2`, `NFR1`–`NFR9`) into `traceability.json` with zero unresolved `GAP` rows (`OK` -> `USx.y`, or `Deferred` -> named downstream stage where purely architectural/non-functional).

---

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Product Owner] Persona set for User Stories

Which persona set best represents the people who will use and operate `web-control-ui`?

A. **Three focused personas (Recommended)** — (1) **Primary Robot Operator** (controls the robot from laptop or phone/tablet over local Wi-Fi: monitors map, stops/resumes active mapping, switches modes, drives manually), (2) **Concurrent Floor Observer** (opens a second phone/tablet/laptop tab in read-only mode to monitor map progress and robot pose without taking control), and (3) **Robotics Developer / Maintainer** (launches unified simulation or physical profiles, verifies offline release archives, and maintains `>= 90%` multi-language test suites).
B. **Two operator personas only** — Split by device into **Desktop Operator** (laptop) and **Mobile Operator** (phone/tablet), keeping launch and packaging needs under Desktop Operator.
C. **Single unified Robot Operator persona** — Model active control, read-only viewing, and local launch/packaging under one persona.
D. **Four personas (add Physical Commissioning Engineer)** — Include the three personas in Option A plus a fourth persona dedicated to physical bench and floor commissioning.
X. Other (please specify)

[Answer]: A

---

## Q2. [Product Owner] Story breakdown approach and granularity

How should we organize the user stories so they map cleanly to **Refined Mockups**, **Units Generation**, and TDD implementation?

A. **Workflow-oriented vertical slices across 5 story groups (Recommended)** — ~15 small INVEST stories (3–5 Given/When/Then ACs each) following the operator's end-to-end journey:
   - `Group 1`: Local Launch, LAN Gateway & Auto-Reconnect (`FR6`, `FR5.3`)
   - `Group 2`: Live 2D Map, Pose & Status Awareness (`FR1`, `FR5.1`)
   - `Group 3`: Multi-Tab Viewing & Exclusive Control Ownership (`FR2`)
   - `Group 4`: Active Mapping Stop/Resume, Stationary Mode Switching & Inhibit Banner (`FR3`, `FR5.2`)
   - `Group 5`: Deadman Manual Driving, Speed Presets & Responsive Accessibility (`FR4`, `FR7`)
B. **Strict 1:1 feature-area breakdown (7 groups matching `FR1`–`FR7`)** — One group per top-level requirement (~18–22 finer-grained stories).
C. **Persona-grouped breakdown** — Three top-level sections organized strictly by persona rather than workflow.
D. **Coarse epic-level breakdown (6–8 larger stories)** — Fewer, broader stories combining multiple sub-requirements per story.
X. Other (please specify)

[Answer]: A

---

## Q3. [Product Owner] Incorporating operational refinements noted during Requirements Analysis into story acceptance criteria

During Requirements Analysis, the product lead noted several real-codebase operational details worth clarifying before design: keeping live robot pose updating at `>= 5 Hz` during `manual` driving even while autonomous mapping is paused, distinguishing the autonomous session pause button (`Stop Mapping`) from the manual-drive stop button (`STOP` / `Stop Drive`), hiding `Resume` when no paused resumable session exists, citing exact repository files (`amr_bringup`, `physical_mapping.launch.py`, `laptop_mapping.launch.py`, `robot.psk`), and clarifying startup mode on unified simulation/physical launch. How should User Stories handle these?

A. **Incorporate all operator-facing refinements directly into story acceptance criteria and note hardware C3 timing for Design (Recommended)** — Ensure stories explicitly specify live pose continuity during `manual` driving, distinct `Stop Mapping` vs. manual `STOP` accessible labels, hiding `Resume` when idle/faulted, real repository launch/file paths, clear startup mode behavior, and pass the physical ESP32-S3 `250 ms` watchdog vs. drive-lease detail to Domain/Contract Design.
B. **Mirror `requirements.md` wording verbatim without adding refinements** — Leave button label distinction, manual-mode pose continuity, and startup mode details for Domain Design and Refined Mockups.
C. **Also add a dedicated story requiring manual driving to expand a `Discovering Map` live** — Include all refinements from Option A plus an explicit user story requiring SLAM occupancy map expansion while manually driving a `Discovering Map`.
X. Other (please specify)

[Answer]: A

---

## Consolidated Summary Confirmation

- **Persona set (Q1)**: Three focused personas — **Primary Robot Operator** (laptop & mobile active control), **Concurrent Floor Observer** (read-only monitoring across extra tabs/devices), and **Robotics Developer / Maintainer** (unified simulation/physical launch, offline release packaging, and `>= 90%` multi-language verification).
- **Story breakdown & granularity (Q2)**: Workflow-oriented vertical slices across 5 story groups (~15 INVEST stories with 3–5 Given/When/Then `AC{g}.{s}.{c}` criteria each): Group 1 Launch/Gateway/Reconnect (`FR6`, `FR5.3`), Group 2 Live 2D Map/Pose/Status (`FR1`, `FR5.1`), Group 3 Multi-Tab Viewing & Control Ownership (`FR2`), Group 4 Active Mapping Stop/Resume, Stationary Mode Switching & Inhibit Banner (`FR3`, `FR5.2`), Group 5 Deadman Manual Driving, Speed Presets & Responsive Accessibility (`FR4`, `FR7`).
- **Operational refinements in story ACs (Q3)**: Incorporate operator-facing refinements directly into story acceptance criteria — live robot pose continuity (`>= 5 Hz`) during `manual` driving while autonomous mapping is paused, distinct `Stop Mapping` vs. manual-drive `STOP` (`Stop Drive`) accessible labels, hiding `Resume` when no paused resumable session exists, exact repository paths (`amr_bringup`, `physical_mapping.launch.py`, `laptop_mapping.launch.py`, `robot.psk`), and clear startup mode behavior — while passing the physical ESP32-S3 `250 ms` watchdog vs. drive-lease detail to Domain/Contract Design.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
