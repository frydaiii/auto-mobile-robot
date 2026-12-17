# Team Allocation — `web-control-ui`

## Standalone Context & Terminology

This document maps each **Bolt** (one build pass over a Unit of Work, ending in runnable, verified software) to its planned **mob** (the assigned execution group building and reviewing the Bolt). Because Ideation Stage 1.5 (`team-formation`) was conditionally skipped for this solo-builder robotics workflow, all four Bolts are assigned to the AI Developer (`aidlc-developer-agent`) working directly with the project owner at each human checkpoint, aligned with `team-practices.md` and `unit-of-work.md`.

---

## Bolt-to-Mob Assignment Table

| Bolt | Unit(s) | Unit Kind | Planned Builder (Mob) | Domain Focus | Human Checkpoint Owner |
|---|---|---|---|---|---|
| **Bolt 1** | `U1` (`u1-robot-runtime-bridges`) | `service` | `aidlc-developer-agent` (AI) | Brownfield ROS 2 `amr_bringup` (`LaptopMappingService`, `SimulationProfile`, `PhysicalMotionGate`, C3 UDP loopback) | Project Owner (Unit 1 completion checkpoint) |
| **Bolt 2** | `U2` (`u2-web-control-gateway`) | `service` | `aidlc-developer-agent` (AI) | Pure-Python safety coordinator (`ControlLease`, `ManualDriveLease`), telemetry projector, local offline HTTP/WS gateway | Project Owner (Unit 2 completion checkpoint) |
| **Bolt 3** | `U3` (`u3-web-control-ui`) | `ui` | `aidlc-developer-agent` (AI) | Offline JS/TS browser app, 2D occupancy canvas, deadman D-Pad/keyboard controls, responsive `360x740`/desktop WCAG 2.1 AA UI | Project Owner (Unit 3 completion checkpoint) |
| **Bolt 4** | `U4` (`u4-launch-and-packaging`) | `packaging` | `aidlc-developer-agent` (AI) | Unified ROS 2 launch profiles, `.agents/skills/run-amr-project/`, `scripts/release_archive.py`, CI `>= 90%` multi-language checks | Project Owner (Unit 4 & Build-and-Test gate) |

---

## Execution Mode & Handoff Cadence

- **Iteration & Concurrency**: Single-builder `unit-major` serial execution (`Construction Iteration: unit-major`, `Construction Execution: serial`, `Construction Checkpoints: enabled`) — each Bolt completes its applicable Construction design stages, fail-first TDD Code Generation, and verification check before the next Bolt starts.
- **Branching & Integration (`team.md`)**: Integration branch is `main`; changes land directly on `main` (using short-lived branches/worktrees only when isolation is helpful).
- **Physical Hardware Responsibility (`NFR9`)**: Automated software verification in Bolts 1–4 is executed by `aidlc-developer-agent`; any subsequent supervised physical robot floor commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`) is owned exclusively by the human Robot Operator.
