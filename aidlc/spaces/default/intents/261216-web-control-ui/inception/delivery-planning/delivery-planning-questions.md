# Delivery Planning — Bolt Sequencing & Risk Questions

In this stage we sequence **Bolts** (each Bolt is one build pass over one or more Units of Work, ending in something that runs and passes real tests) through our 4-Unit dependency graph (`U1` `u1-robot-runtime-bridges`, `U2` `u2-web-control-gateway`, `U3` `u3-web-control-ui`, `U4` `u4-launch-and-packaging`), align with your affirmed `team.md` practices (no separate **walking skeleton** — a thin bootstrap end-to-end slice — checkpoint, fail-first TDD, and `>= 90%` coverage across Python, JS/TS, and C++), and identify any external blockers before Construction begins.

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Delivery / Product Owner] Bolt sizing, parallelism, and build sequence

How should we bundle and sequence our 4 Units into Bolts (one build pass per Bolt)?

A. **Four single-Unit Bolts run sequentially in risk-first order: Bolt 1 (`U1`) -> Bolt 2 (`U2`) -> Bolt 3 (`U3`) -> Bolt 4 (`U4`) (Recommended)** — Keeps each Bolt small and independently verifiable (`U1` brownfield runtime bridges -> `U2` local web gateway & safety coordinator -> `U3` dark-mode responsive browser UI -> `U4` unified simulation/physical launches, `scripts/release_archive.py`, and offline smoke + `>= 90%` whole-codebase CI checks), matching your unit-major serial Construction flow with no separate walking-skeleton bootstrap checkpoint.
B. **Four single-Unit Bolts with parallel execution on independent roots (`U1` and `U3` concurrently, then `U2`, then `U4`)** — Build `U1` (`u1-robot-runtime-bridges`) and `U3` (`u3-web-control-ui`) at the same time in isolated worktrees against `contract-summary.md`, followed by `U2` and `U4`.
C. **UI-first sequential order: Bolt 1 (`U3`) -> Bolt 2 (`U1`) -> Bolt 3 (`U2`) -> Bolt 4 (`U4`)** — Deliver the browser UI first against mocked WebSocket feeds before building the ROS 2 bridges and gateway.
D. **Two coarser bundled Bolts: Bolt 1 (`U1 + U2` host backend) -> Bolt 2 (`U3 + U4` frontend & packaging)** — Fewer, larger delivery passes.
X. Other (please specify)

[Answer]: A

---

## Q2. [Delivery / Product Owner] Sequencing heuristic & formal scoring model

Should we rank the Bolt sequence using a formal scoring model such as **WSJF** (Weighted Shortest Job First — scoring user value plus risk reduction divided by job size)?

A. **Risk-first heuristic validated with a lightweight WSJF score (Recommended)** — Weight safety/technical risk reduction (`50%`), operator value (`30%`), and size (`20%`) to justify de-risking brownfield ROS/C3 safety boundaries early while shipping cohesive vertical Units cleanly.
B. **Equal-weight WSJF scoring** — Score user value, risk reduction, and job size with equal weights across all 4 Bolts.
C. **Pure dependency ordering without formal numeric scoring** — Order Bolts strictly by technical dependencies with plain prose rationale.
X. Other (please specify)

[Answer]: A

---

## Q3. [Delivery / Robot Operator] External dependencies, approvals, or hardware windows

Are there any external dependencies outside this repository (other teams, cloud approvals, third-party APIs, or physical hardware windows) that could block any Bolt?

A. **Fully self-contained offline build — zero external team or cloud blockers (Recommended)** — Every Bolt builds and passes automated tests 100% locally on the Ubuntu 26.04 LTS laptop; physical ESP32-S3 bench/floor commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`) remains an explicit operator-owned post-software gate outside automated CI (`NFR9`).
B. **Schedule a live physical robot bench check during Construction** — Pause Construction after Bolt 1 or Bolt 4 for supervised physical robot testing before finishing Construction.
C. **Blocked on an external dependency or review window** — Specify the owner, lead time, and affected Bolt under `Other`.
X. Other (please specify)

[Answer]: A

---

## Q4. [Delivery / Robot Operator] Biggest build risk to tackle first

Which technical risk worries you most so we address and verify it earliest in Construction?

A. **Brownfield safety, wire compatibility & whole-codebase `>= 90%` coverage (Recommended)** — Tackle first the concrete risks caught during Inception checks: preserving C7 `CommandRequest` envelopes and `completed` phase on `laptop_status.sock`/`laptop_operator.sock`, preventing `SOCK_SEQPACKET` `EMSGSIZE` via `laptop_map.sock`, keeping string `gate_epoch` + `modeGeneration` fencing on `operator.sock`, avoiding the physical `250 ms` C3 watchdog race (`valid_until = 250 ms` vs. `<= 180 ms` local stop), fixing the `360x740` mobile vertical budget and WCAG `>= 3:1` borders, and enforcing `>= 90%` coverage across Python (`branch = True`), JS/TS, and C++.
B. **Mobile `360x740` touch-hold ergonomics and deadman stop responsiveness** — Prioritize frontend D-pad touch/blur/visibility-loss behavior and mobile single-screen fit first.
C. **Offline release archive bundling (`scripts/release_archive.py` + `unshare --net`)** — Prioritize packaging allowlists and network-isolated tarball verification first.
X. Other (please specify)

[Answer]: A
