# Feasibility Assessment — Web Control UI

## 1. Overall Verdict

**Feasible for software and simulation delivery, with two critical integration findings that shape Scope Definition:**

1. **Pivot from Option 2 (off-the-shelf dashboard adoption) to Option 3 (focused single-screen web UI reusing permissive open-source primitives)**: Evaluating the confirmed requirements in `intent-statement.md`, `competitive-analysis.md`, `market-trends.md`, `build-vs-buy.md`, and `feasibility-questions.md` (`[Q1]`–`[Q7]`) against the existing repository shows that off-the-shelf browser dashboards (such as Vizanti or ROSboard) **fail the confirmed `[Q4 A]` "minimal custom glue" threshold**. Specifically, generic dashboards assume direct generic message streams, do not enforce deadman stop on browser focus loss (`[Q2 A]`), do not natively disable driving widgets when the robot leaves manual mode (`[Q5 B]`), do not provide stationary-gated mode-switch controls (`[Q5 B]`), and cannot automatically label or switch between an active saved-map localization session and an active map-discovery session (`[Q3 A]`) without deep upstream frontend fork modifications. Because `[Q6 B]` confirms that a standard local frontend build toolchain is acceptable alongside the Python workspace, a small, purpose-built single-screen web UI reusing permissive open-source primitives carries **lower integration and solo-maintenance risk** than maintaining an invasive dashboard fork.
2. **Physical-robot manual mode gap identified (`F-I01`)**: In `[Q1 A]` and `[Q5 B]`, you confirmed that the web control UI must work with **both** the simulation environment and the external-laptop physical robot workflow from day one, including switching into and out of manual mode when stationary. While the simulation workflow already supports stationary-checked transitions between manual and autonomous operation, **the current physical robot motion gate restricts operation exclusively to autonomous mode and rejects manual-mode requests**, and physical-profile communications deliberately isolate internal messaging to the host laptop (`LOCALHOST`). Supporting manual browser driving and mode switching on the physical robot workflow is **feasible**, provided Scope Definition explicitly includes extending the physical workflow's mode/admission boundary to permit supervised manual mode on the laptop while keeping the dedicated physical robot wireless link isolated from browser clients.

---

## 2. Upstream Inputs & Confirmed Feasibility Boundaries

This assessment synthesizes:
- Approved intent statement: `intent-statement.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/intent-capture/intent-statement.md`)
- Market research and build-vs-adopt analysis: `competitive-analysis.md`, `market-trends.md`, and `build-vs-buy.md` (`aidlc/spaces/default/intents/261216-web-control-ui/ideation/market-research/`)
- Confirmed feasibility answers: `feasibility-questions.md` (`[Q1]`–`[Q7]`, summary confirmed as `Looks correct`)
- Repository baseline documentation (`README.md`) and existing robot runtime boundaries (read-only feasibility inspection; no implementation choices locked in Ideation)

| Dimension | Confirmed Feasibility Boundary | Source |
| --- | --- | --- |
| **Runtime environments** | Must support both the simulation environment and the external-laptop physical robot workflow from day one through one consistent operator screen | `intent-statement.md`; Feasibility `[Q1 A]` |
| **Manual driving safety** | Deadman-style hold-to-move: robot moves only while directional input is actively held and stops within a fraction of a second on input release, browser tab focus loss, or local Wi-Fi drop | `intent-statement.md`; Feasibility `[Q2 A]` |
| **Known vs. discovering map** | Driven by active robot/mapping session state: display the loaded/selected saved map + current pose during localization; display the live growing map + current pose when no saved map exists or an active discovery run is underway, clearly labeling which state is active | `intent-statement.md`; Feasibility `[Q3 A]` |
| **Build-vs-adopt threshold** | Adopt an existing open-source dashboard only if manual-mode interlock, mode switching, and known/discovering map clarity require only configuration + a thin host adapter without deep upstream UI fork edits; otherwise pivot to a focused single-screen UI | `build-vs-buy.md`; Feasibility `[Q4 A]` |
| **Operating mode & switching** | Clearly display current operating mode, enforce manual-mode driving interlock in both the browser UI and the host runtime, and allow requesting mode switches into/out of manual mode when stationary | `intent-statement.md`; Feasibility `[Q5 B]` |
| **Host & frontend toolchain** | Host runs on external target laptop (`Ubuntu 26.04 x86-64, Ryzen 7 8745HS, ~22 GiB RAM`); comfortable introducing a local JavaScript/TypeScript frontend build pipeline if needed while keeping 100% offline local runtime operation and the existing 90% Python test coverage floor | `team.md`; `market-trends.md`; Feasibility `[Q6 B]` |
| **Budget, timeline, compliance** | $0 licensing/cloud budget (permissive open-source only), no fixed calendar deadline, no formal regulatory regime (HIPAA/PCI/SOC2 N/A), zero AWS/cloud services, supervised flat indoor floor safety | `intent-statement.md`; `build-vs-buy.md`; Feasibility `[Q7 A]` |

---

## 3. Technical Viability Analysis

### 3.1 Evaluation of the Build-vs-Adopt Hypothesis (`build-vs-buy.md` Option 2 vs. Option 3)

In `build-vs-buy.md`, **Option 2** (adopting a permissive BSD open-source dashboard such as Vizanti or ROSboard plus minimal glue) was carried forward as a hypothesis to test against a strict minimal-glue threshold (`[Q4 A]`). Evaluating Option 2 against the repository and `[Q1]`–`[Q5]` reveals three structural mismatches:

1. **Runtime boundary mismatch on the physical profile**: Existing open-source dashboards (`competitive-analysis.md`, `market-trends.md`) expect direct access to generic live messaging streams. In this repository's laptop and physical mapping workflows, session state, saved-vs-live map snapshots, and mode-gated drive admission are mediated through host-local operator control boundaries, while the physical robot profile explicitly restricts internal robot discovery to `LOCALHOST` so untrusted LAN traffic cannot interfere with the physical link. Bridging everything back out to a generic multi-panel dashboard and re-constraining it adds complexity rather than saving effort.
2. **Inability to satisfy `[Q2 A]`, `[Q3 A]`, and `[Q5 B]` without invasive UI forking**: Neither Vizanti nor ROSboard natively implements a mode-aware control surface that (a) visually disables manual driving controls whenever the robot is outside manual mode, (b) exposes a stationary-checked manual/autonomous mode switch with clear transition/fault feedback, (c) guarantees browser-side focus-loss/visibility-change deadman cutoffs paired with short-TTL host command expiry, and (d) automatically presents and labels "Known Map" versus "Discovering Map" from session state without manual stream picking. Retrofitting all four behaviors into Vizanti or ROSboard would require modifying their core frontend widgets and state management — crossing the `[Q4 A]` deep-fork threshold.
3. **Frontend toolchain constraint removed (`[Q6 B]`)**: Because the owner is comfortable maintaining a clean, self-contained frontend build setup if needed (`[Q6 B]`) and v1 intentionally excludes 3D scenes, camera feeds, waypoint editors, and multi-panel diagnostics (`intent-statement.md`), a focused single-screen web UI (reusing permissive open-source browser canvas/touch primitives where helpful) is small, directly testable, free of unused dashboard clutter, and aligned with **Option 3** in `build-vs-buy.md`.

**Feasibility conclusion**: **Pivot cleanly to `build-vs-buy.md` Option 3** (a focused single-screen operator web UI backed by a thin host-side gateway on the external laptop).

### 3.2 Dual-Environment Integration (Simulation & Physical Robot Workflow — `[Q1 A]`)

- **Simulation environment viability**: **High**. The repository already includes simulation capabilities for manual driving with short command-expiry timeouts (`README.md`) as well as stationary-verified transitions between `manual` and `autonomous` modes and session-managed map storage/live occupancy snapshots. Note that the repository currently has two simulation launch entry points (a standalone manual-mapping launch without a mode switcher or persistent map store, and a session-managed simulation profile that supports both manual/autonomous mode switching and saved-vs-discovering maps). Unifying or adapting how the web UI attaches to simulation is feasible on the confirmed Ubuntu laptop, subject to clear scope definition in Stage 1.4.
- **Physical robot workflow viability**: **Conditionally feasible — requires planned host-side extension**. Inspection of the existing physical robot host runtime shows two critical facts:
  1. The physical profile already runs on the external laptop (`README.md`) and reuses the same high-level mapping session service as the session-managed simulation profile, giving a consistent source for saved-map versus active-discovery map snapshots and robot pose (`[Q3 A]`).
  2. However, **the physical motion gate currently initializes exclusively in `autonomous` mode and rejects requests to switch to `manual` mode**, and physical hardware qualification (ESP32-S3 wireless sensor/command link, motors, power, and absence of physical bumpers per `README.md`) remains an ongoing hardware workstream.
  - **Assessment**: Supporting `[Q1 A]` and `[Q5 B]` in software for both simulation and physical profiles is technically feasible, but **cannot be treated as a UI-only task** — it requires extending the physical host motion-gate/session path to support supervised `manual` mode admission and stationary mode transitions while preserving all existing physical link authentication and watchdog stop protections. Physical floor validation remains gated on the hardware readiness dependencies documented in `README.md`.

### 3.3 Safety, Deadman Interlock, and Local Wi-Fi Latency (`[Q2 A]`, `[Q5 B]`)

- **Viability**: **High, provided host-enforced timeouts remain authoritative**.
- Browser events over local Wi-Fi (phone/tablet touch release, laptop key release, tab blur/visibility change, screen lock) can suffer variable wireless jitter or dropped packets (`assumption`: typical indoor local Wi-Fi latency is 5–50 ms under normal conditions, with occasional spikes >250 ms).
- Relying on a browser "stop" message alone is unsafe if Wi-Fi drops mid-command. However, the existing robot architecture already uses **short time-bounded drive leases / command timeouts** (250–500 ms steady-clock expiry in existing motion gates, plus independent controller-side drive window expiry on the physical link). Pairing **browser-side hold-to-move deadman heartbeats + immediate zero-velocity send on release/focus-loss** with **host-side short command-lease expiry and non-manual mode rejection** satisfies `[Q2 A]` and `[Q5 B]` even if the phone disconnects abruptly.

### 3.4 Known-Map vs. Discovering-Map Visibility (`[Q3 A]`)

- **Viability**: **High**.
- Typical indoor 2D occupancy grids at 0.05 m resolution (e.g., 6 x 6 m to 20 x 20 m indoor spaces, ~120x120 to 400x400 cells) represent roughly 15 KB to 160 KB of raw cell data before compression — well within the rendering capacity of standard mobile and desktop 2D browser canvases and local Wi-Fi bandwidth on the Ryzen 7 laptop (`assumption`: map snapshot updates of ~1–5 Hz and pose updates of ~5–15 Hz are sufficient for smooth indoor manual operation without taxing onboard/laptop CPU; exact rates belong to Inception NFR/Requirements stages).
- Where a session-managed map store is active, the host runtime already distinguishes whether a saved map has been selected/loaded versus whether a new or uncommited map is being actively discovered, and tracks pose validity. Where standalone Stage 1 simulation is used without a session store, Scope Definition (`1.4`) should confirm whether the web UI targets the unified session-managed runtime for both simulation and physical profiles or bridges standalone Stage 1 launches as well.

---

## 4. Platform / Cloud Landscape & Compliance Assessment

### Cloud & Platform Landscape (AWS Platform Perspective)
- **Cloud / AWS Services in Use**: **None (Zero cloud footprint)**. Per `intent-statement.md`, `market-trends.md`, `build-vs-buy.md`, and `[Q7 A]`, cloud hosting, external accounts, internet connectivity, and managed cloud services are strictly excluded.
- **Runtime Hosting Topology**: All web serving and robot bridging run **100% locally on the external Ubuntu 26.04 target laptop** over a local network / dedicated offline Wi-Fi network accessible to the operator's laptop/desktop and phone/tablet browsers. All browser assets (scripts, styles, icons, fonts) must be bundled locally with zero runtime CDN requests.

### Regulatory, Licensing & Safety Scanning (Compliance Perspective)
- **External Regulatory Regimes**: **None applicable** (`[Q7 A]`). No personal data, payment data, healthcare data, or multi-tenant cloud data is processed (PCI-DSS, HIPAA, SOC2, GDPR commercial data residency do not apply).
- **Software Licensing Compliance**: Strict constraint to use **permissive open-source licenses only** (e.g., MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC) with zero proprietary SDKs, paid seats, or cloud-account gates (`competitive-analysis.md`, `build-vs-buy.md`, `[Q7 A]`).
- **Physical Operational Safety & Local Network Isolation**:
  - Physical robot operation remains restricted to **supervised, flat indoor floor runs** (`README.md`, `team.md`, `[Q7 A]`).
  - As documented in `README.md` and `team.md`, **no physical bumper switches are currently installed on the physical robot**, and software/simulation validation does **not** qualify physical collision safety.
  - Because v1 intentionally omits user login/accounts (`intent-statement.md`), any device reachable on the same local network as the web UI port could open the operator page (`hypothesis`/risk `F-R04`); physical runs must therefore use a trusted/dedicated local Wi-Fi network, and host-side mode and deadman checks must remain fail-closed.

---

## 5. Delivery, Cost, and Organizational Feasibility

- **Cost Feasibility**: **$0 incremental software cost** (`[Q7 A]`), matching the project's low-cost philosophy and existing target laptop hardware (`README.md`).
- **Team & Skill Feasibility**: Solo builder/developer (`intent-statement.md`, `team.md`) comfortable with both the existing Python robot stack and a JavaScript/TypeScript frontend build pipeline (`[Q6 B]`). Pivoting to a small focused single-screen UI (Option 3) keeps total code volume small and preserves the affirmed **TDD methodology** and **90% Python branch coverage floor** (`team.md`).
- **Schedule Feasibility**: No fixed external calendar deadline (`[Q7 A]`), allowing clean incremental delivery across simulation and physical-profile host support without cutting test quality or safety interlocks.

---

## 6. Conditions Carried Forward to Scope Definition

1. **Adopt `build-vs-buy.md` Option 3 (focused single-screen web UI with local host gateway)** rather than forcing an invasive fork of an off-the-shelf multi-panel dashboard (`[Q4 A]`).
2. **Include stationary-checked operating mode switching (`manual` <-> non-manual) in the v1 web UI scope** alongside mode display and the dual browser + host manual-mode driving interlock, per `[Q5 B]`.
3. **Explicitly scope host-side manual-mode support for the physical robot profile** (or clearly define the unified simulation + physical host session boundary) so `[Q1 A]` and `[Q5 B]` work consistently across simulation and physical runs without weakening physical link isolation.
4. **Keep software readiness and physical hardware qualification distinct** (`team.md`, `README.md`): simulation and host-adapter tests verify software behavior, while physical floor driving remains subject to hardware assembly/link commissioning and supervised operation.

Companion details are recorded in `constraint-register.md` and `raid-log.md`.
