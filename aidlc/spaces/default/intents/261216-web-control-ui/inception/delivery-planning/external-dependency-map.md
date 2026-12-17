# External Dependency Map — `web-control-ui`

## Standalone Context

This map tracks any external team hand-offs, third-party APIs, data availability windows, hardware windows, or approval lead times outside this repository that could gate our four **Bolts** (each Bolt is one build pass over a Unit of Work, ending in runnable, tested software). Per `delivery-planning-questions.md` (`Q3 A`), `requirements.md` (`NFR3`, `NFR7`, `NFR9`), and `team-practices.md`, construction of `web-control-ui` is **100% locally self-contained and offline** with zero cloud or external team blockers.

---

## External & Local Environment Dependencies

| Dependency | Owner | Lead Time | Consuming Bolt(s) | Blocking Status | Contingency / Fallback |
|---|---|---|---|---|---|
| **Ubuntu 26.04 LTS + ROS 2 Lyrical + Gazebo Sim 10 local toolchain** | Project Owner (local workstation) | `0 days` (installed) | Bolt 1 (`U1`), Bolt 2 (`U2`), Bolt 4 (`U4`) | Not blocked | Already verified in `scripts/amr_release_checks.sh` and `reverse-engineering`. |
| **Permissive OSS Python HTTP/WebSocket library & Node/JS/TS build toolchain** | Project Owner (build-time install / pinned lockfile) | `< 1 day` (build-time only; zero runtime internet fetches) | Bolt 2 (`U2`), Bolt 3 (`U3`), Bolt 4 (`U4`) | Not blocked | Select MIT/Apache-2.0/BSD packages only (`\$0`, `NFR7`); commit lockfile and bundle static assets into `web-control-ui/dist/` so runtime and release archives run 100% offline (`unshare --net`). |
| **External Cloud / Auth / Third-Party APIs** | None | N/A | None | Explicitly out of scope (`EX-03`, `project.md`) | Strictly prohibited at runtime (`NEVER load external CDN, cloud, or internet assets at runtime`). |
| **Physical ESP32-S3 Robot Bench & Floor Commissioning (`COMMISSIONING.md`)** | Human Robot Operator | Operator-scheduled post-software milestone | Post-Bolt 4 Operation / Commissioning (NOT blocking Construction Bolts 1–4) | Non-blocking for automated software Bolts (`NFR9`) | Automated Construction validates physical paths via C++17 `host/` CTest and `PhysicalRobotAdapter` UDP loopback fixtures (`software-fixture`), clearly marked `pending-physical-check` until the operator runs supervised bench/floor checks. |
