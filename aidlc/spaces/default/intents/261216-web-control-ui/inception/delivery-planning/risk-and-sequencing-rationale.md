# Risk & Sequencing Rationale — `web-control-ui`

## Standalone Context & Sequencing Heuristic

This document explains why our four **Bolts** (each Bolt is one build pass over a Unit of Work, ending in runnable, tested software) are ordered `Bolt 1 (U1) -> Bolt 2 (U2) -> Bolt 3 (U3) -> Bolt 4 (U4)` through the cycle-free dependency graph from `unit-of-work-dependency.md`, using a **risk-first** heuristic cross-checked with weighted **WSJF** (Weighted Shortest Job First — ranking work by operator value plus technical risk reduction divided by job size; `delivery-planning-questions.md` `Q1 A`, `Q2 A`, `Q4 A`). Per `team-practices.md`, we skip a separate **walking skeleton** (a thin bootstrap end-to-end slice requiring its own pre-Bolt checkpoint) and instead de-risk brownfield safety boundaries first.

---

## Risk-First + Lightweight WSJF Scoring

Weights chosen in `Q2 A`: **Risk Reduction (`50%`)**, **Operator Value (`30%`)**, **Job Size (`20%`, lower is better -> higher score)**. Scale `1`–`10` (higher = greater value/risk reduction; size `S=2, M=4, L=6`).

| Bolt | Unit | Operator Value (1–10) | Risk Reduction (1–10) | Weighted Cost of Delay (`0.3*V + 0.5*R`) | Job Size | Risk-Weighted Score | Sequence Rank |
|---|---|---|---|---|---|---|---|
| **Bolt 1** | `U1` (`u1-robot-runtime-bridges`) | 7 | 10 | `7.1` | 6 (`L`) | `1.18` | **1st** (DAG root; unblocks `U2` and resolves highest brownfield C3/SLAM/IPC risk) |
| **Bolt 2** | `U2` (`u2-web-control-gateway`) | 8 | 9 | `6.9` | 6 (`L`) | `1.15` | **2nd** (Locks down trusted host `ControlLease`, deadman cutoff, and live `/ws/v1/session`) |
| **Bolt 3** | `U3` (`u3-web-control-ui`) | 10 | 7 | `6.5` | 6 (`L`) | `1.08` | **3rd** (Delivers full dark-mode operator experience directly against verified live `U2` gateway) |
| **Bolt 4** | `U4` (`u4-launch-and-packaging`) | 6 | 7 | `5.3` | 4 (`M`) | `1.33*` | **4th** (`*`Blocked topologically until `U1`, `U2`, and `U3` all complete) |

### Topological Compliance
The sequence `U1 -> U2 -> U3 -> U4` is a valid topological sort of `unit-of-work-dependency.md` with **zero deviations** from the dependency DAG. Although `U3` (`depends_on: []`) could technically start before `U1`/`U2`, executing `U1 -> U2` first ensures `U3` can immediately be verified end-to-end against a real running `amr_web_gateway` and real `U1` sockets rather than mocks alone, minimizing integration rework.

---

## Consolidated Risk Register & Mitigations

| Risk ID | Risk Description | Likelihood | Impact | Earliest Mitigating Bolt | Specific Mitigation |
|---|---|---|---|---|---|
| `RK-01` | **C7 & `operator.sock` backward-compatibility breakage**: Replacing `{"requestId", "command"}` or string `gate_epoch` breaks `laptop_mapping_operator`, `simulation_operator`, or existing tests (`contract-summary.md` review). | High | Critical | **Bolt 1 (`U1`)** | Extend C7 `CommandAcknowledgement.status` and `operator.sock` `state` additively; preserve string `gate_epoch` + `modeGeneration` drive fencing and `completed` session phase; run full existing `amr_bringup` pytest suite under TDD. |
| `RK-02` | **`SOCK_SEQPACKET` `16 KiB` / `EMSGSIZE` crash on realistic SLAM maps**: Uncompressed occupancy JSON exceeds `PACKET_MAX = 16384` / Linux `SO_SNDBUF`. | High | Critical | **Bolt 1 (`U1`)** | Put lightweight `< 1 KiB` pose/status on `laptop_status.sock`; stream `zlib`-compressed `int8` grids over non-blocking length-prefixed `AF_UNIX` `SOCK_STREAM` (`laptop_map.sock`). |
| `RK-03` | **Physical ESP32-S3 `250 ms` C3 watchdog race**: Sending `valid_until <= 200 ms` trips `DriveState::inhibited` before host expiry C3 `STOP` arrives (`controller.hpp:92,102`). | Medium | Critical | **Bolt 1 (`U1`)** | Keep on-wire C3 `DRIVE.valid_until` at full `250 ms` firmware margin while firing local `U1` drive-lease expiry C3 `STOP` at `<= 180 ms`, transitioning cleanly to `DriveState::stopped` (`Fault::none`) with fresh `authorization_id` on next press. |
| `RK-04` | **Frozen pose or corrupted `Known Map` during manual driving**: Pausing `LaptopMappingService` stops `_step_live_mapping()`, while `ingest_lidar_scan()` mutates paused maps. | High | High | **Bolt 1 (`U1`)** | Separate `/map`-independent `>= 5 Hz` pose readout (`map -> odom -> base_link` / `OdometryPoseTracker`) from `ExplorationPlanner` and forbid map-mutating updates while a `Known Map` is paused. |
| `RK-05` | **Multi-tab split-brain or stuck control lock on mobile sleep / Wi-Fi drop**: Stale browser tab blocks takeover or injects late velocity frames. | Medium | High | **Bolt 2 (`U2`)** | Enforce serialized host lock, monotonic `controlEpoch` + `seq` validation, `<= 180 ms`/`<= 300 ms` drive-lease cutoff, and `3.0 s` stale-tab `ControlLease` auto-expiry tested with injected monotonic clocks. |
| `RK-06` | **Mobile `360x740` overflow, WCAG border contrast failure, or `Spacebar` conflict in `Manual` mode** (`mockups.md` review). | Medium | High | **Bolt 3 (`U3`)** | Build compact `360x740` bottom thumb dock fitting without scroll, lighten interactive borders to `#5B7290`+ (`>= 3:1`), enforce unconditional `Spacebar` `Stop Drive` precedence in `Manual` mode, and verify via automated frontend tests. |
| `RK-07` | **Offline release archive missing `web_control` subpackage or `web_static/` assets (`scripts/release_archive.py`, `build_release_ros`)**. | Medium | High | **Bolt 4 (`U4`)** | Keep `U3` output in `web-control-ui/dist/`, register `amr_bringup.web_control` in `setup.py` (`U2`), stage `dist/` -> `web_static/` + extend `release_archive.py` and `unshare --net` smoke test in `U4`. |
| `RK-08` | **Sub-90% test coverage drift across Python, JS/TS, or C++ (`project.md`)**. | Medium | High | **All Bolts (`U1`–`U4`)** | Enforce fail-first TDD and `>= 90%` coverage gates on every Bolt checkpoint (`ros2_ws/.coveragerc` branch coverage, root `scripts/`, `web-control-ui` coverage, and C++ `CTest` coverage). |
