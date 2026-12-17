# Feasibility RAID Log — Web Control UI

## Basis & Ownership

This RAID log (Risks, Assumptions, Issues, Dependencies) is grounded in `intent-statement.md`, `competitive-analysis.md`, `market-trends.md`, `build-vs-buy.md`, `feasibility-questions.md` (`[Q1]`–`[Q7]`), and `feasibility-assessment.md`. The solo project owner (`intent-statement.md`) is the sole decision-maker, builder, and operator. Severity ratings reflect impact on operational safety and approved outcomes rather than measured statistical probabilities.

---

## 1. Risks

| ID | Risk & Operational Consequence | Severity | Mitigation / Required Downstream Evidence | Status |
| --- | --- | --- | --- | --- |
| **F-R01** | **Stuck manual motion on mobile/desktop browser event loss or Wi-Fi drop**: phone screen lock, browser tab blur, touch-cancel quirk, or local Wi-Fi packet loss leaves the last non-zero drive command active | **High** | Enforce dual deadman protection (`[Q2 A]`): browser immediately stops sending and transmits an explicit stop on pointer/touch/key release, `blur`, or `visibilitychange`, AND host enforces a short steady-clock command lease that zeroes velocity automatically when renewals stop | Open — carry into Requirements & Functional Design |
| **F-R02** | **Mode-switch or manual-drive race with autonomous session motion**: operator clicks mode switch while robot is moving, or delayed browser packets arrive right after switching out of `manual` mode | **High** | Require stationary confirmation before completing mode transitions (`[Q5 B]`), increment/bind mode generation or epoch on every transition, and reject stale or non-manual browser commands on the host (`C-03`, `C-04`) | Open — carry into Domain & Functional Design |
| **F-R03** | **Physical-profile safety regression when enabling manual mode**: extending the physical robot workflow (currently autonomous-only) to permit manual browser driving inadvertently bypasses physical controller link watchdogs, drive-permission leases, or fault latches | **High** | Keep physical controller link authentication, heartbeat checks, and short drive-window expiry intact; verify manual-mode admission and mode transitions under TDD with >=90% Python branch coverage (`team.md`) | Open — carry into Reverse Engineering & Domain Design |
| **F-R04** | **Unauthenticated LAN access during physical floor runs (`hypothesis`)**: because v1 excludes user accounts/login (`intent-statement.md`), another device connected to a shared Wi-Fi network could load the web UI URL and request mode changes or drive commands | **Medium** | Operate physical floor runs on a trusted/dedicated local Wi-Fi network (`[Q7 A]`), bind the web server to configured local interfaces only, and surface active connection/control state clearly to the supervised operator | Open — carry into NFR Requirements |
| **F-R05** | **Simulation runtime fragmentation**: repository contains both a basic Stage 1 manual-mapping simulation launch (no mode switcher or map store) and a session-managed simulation profile (with manual/autonomous gate + map store), risking inconsistent UI behavior | **Medium** | Explicitly clarify in Scope Definition (`1.4`) and Reverse Engineering (`2.1`) how the single operator screen (`[Q1 A]`) attaches across simulation and physical sessions without duplicating control paths | Open — resolve in Scope Definition & Reverse Engineering |
| **F-R06** | **Occupancy-grid payload load on mobile browsers**: frequent full-grid transfers of growing maps over local Wi-Fi cause UI lag on phone browsers or extra CPU load alongside SLAM on the laptop | **Low-Medium** | Bound map snapshot refresh rates and transfer compact occupancy representations while keeping pose updates responsive (`V-03`) | Open — carry into NFR Design |
| **F-R07** | **Frontend toolchain drift in a Python-first repository**: introducing a Node.js/TypeScript build pipeline (`[Q6 B]`) could add offline build friction or bloated dependency trees for a solo maintainer | **Low** | Keep the frontend dependency tree minimal, permissive-OSS only (`C-12`), and runnable/servable 100% offline with reproducible build/test steps integrated into CI (`team.md`) | Open — carry into Units & CI Pipeline |

---

## 2. Assumptions (Explicitly Flagged per Ideation Guardrails)

| ID | Explicit Assumption / Hypothesis | Why Unverified Today | Validation Plan |
| --- | --- | --- | --- |
| **F-A01** | **`assumption` — Local Wi-Fi latency & throughput**: local Wi-Fi between the operator's phone/tablet/laptop browser and the Ubuntu 26.04 target laptop sustains round-trip control latency compatible with sub-second deadman stopping and smooth 2D map updates during indoor floor walks | Network jitter under combined physical ESP32-S3 Wi-Fi telemetry + browser Wi-Fi traffic has not yet been measured end-to-end | Define concrete latency/timeout NFRs in Inception and measure in simulation and bench/floor tests |
| **F-A02** | **`assumption` — Target laptop headroom**: the confirmed Ubuntu 26.04 laptop (`AMD Ryzen 7 8745HS, ~22 GiB RAM`) can run the local web UI host gateway alongside ROS 2 Lyrical, Gazebo Jetty / SLAM, and mapping services without starving robot control loops | Combined workload with web gateway active has not yet been benchmarked | Verify during Build and Test (`3.6`) and Performance Validation (`4.5`) |
| **F-A03** | **`hypothesis` — Smaller maintenance footprint of Option 3 over Option 2**: a focused single-screen web UI reusing permissive open-source primitives will require less code and lower ongoing maintenance than patching Vizanti or ROSboard to support mode switching, strict manual interlocks, focus-loss deadman stops, and session-driven map state labels | Evaluated structurally from upstream tool capabilities (`competitive-analysis.md`, `build-vs-buy.md`) rather than building parallel prototypes | Confirm clean component boundaries in Domain Design (`2.5`) and Rough/Refined Mockups (`1.6`, `2.4`) |
| **F-A04** | **`assumption` — Physical robot supervised environment**: all physical manual driving via the web UI occurs under direct visual supervision on a flat indoor floor (`README.md`, `[Q7 A]`), compensating for the confirmed absence of installed physical bumper switches | Physical robot hardware qualification is still in progress (`README.md`) | Keep supervised-operation prerequisite explicit in commissioning documentation (`team.md`) |

---

## 3. Issues (Known Current Gaps Found During Feasibility)

| ID | Current Issue / Repository Gap | Evidence Basis | Impact & Required Action |
| --- | --- | --- | --- |
| **F-I01** | **Physical robot motion gate currently disallows `manual` mode**: the existing physical motion gate initializes in `autonomous` mode and rejects mode-switch requests to `manual`, whereas `[Q1 A]` and `[Q5 B]` require manual driving and mode switching on both simulation and physical workflows | Read-only feasibility inspection of existing physical profile runtime boundaries | Must include host-side physical-profile manual-mode admission and stationary mode switching in Scope Definition (`1.4`) and Requirements (`2.2`) |
| **F-I02** | **Off-the-shelf open-source dashboards fail the `[Q4 A]` minimal-glue threshold**: neither Vizanti nor ROSboard supports stationary mode switching, strict manual-mode UI/host interlocks, focus-loss deadman stops, and automatic session-based known-vs-discovering map labeling without invasive upstream UI fork edits | `competitive-analysis.md`, `build-vs-buy.md`, Feasibility `[Q4 A]`, `[Q5 B]` | Pivot from `build-vs-buy.md` Option 2 to Option 3 (focused single-screen web UI reusing permissive OSS primitives) |
| **F-I03** | **Physical hardware qualification and physical bumpers remain pending**: physical ESP32-S3 wireless integration, motor/power characterization, and physical bumper hardware (currently absent) are not yet qualified | `README.md`; `team.md` | Software and simulation verification can complete fully, while physical floor readiness remains gated on hardware commissioning (`team.md`) |

---

## 4. Dependencies

| ID | Dependency | Required Before | Current Status |
| --- | --- | --- | --- |
| **F-D01** | **Scope Definition alignment on mode switching + physical manual-mode support**: formalize `[Q1 A]`, `[Q4 A]` (Option 3 pivot), and `[Q5 B]` (browser mode switching) in the approved v1 scope and intent backlog | Inception Requirements Analysis (`2.2`) | Ready for Stage 1.4 (`scope-definition`) |
| **F-D02** | **Reverse-engineering scan of existing simulation & physical runtime contracts**: map exact local IPC, motion-gate, and map-session boundaries so host integration preserves existing invariants and 90% Python test coverage | Domain Design (`2.5`) & Contract Design (`2.6`) | Scheduled in Stage 2.1 (`reverse-engineering`) |
| **F-D03** | **Local Node.js / frontend build tooling availability on the Ubuntu 26.04 development machine** (if a bundled JS/TS single-page UI is selected in Inception per `[Q6 B]`) | Construction Code Generation (`3.5`) & Build and Test (`3.6`) | To be verified during Practices Discovery / NFR & Infrastructure Design |
| **F-D04** | **Assembled & bench-verified ESP32-S3 + MKE-M18 + LD14 hardware and dedicated private Wi-Fi link** | Physical robot floor demonstration (not required for simulation or host software verification) | Ongoing hardware workstream (`README.md`) |
