# Unit Dependency Graph — `web-control-ui`

> **Topology Scope Note**: This document specifies the cycle-free technical dependency DAG and parallel development opportunities only. It deliberately does **not** select a single recommended implementation sequence or identify a critical path — economic Bolt sequencing is decided in **Delivery Planning** (Stage 2.9).

---

## Machine-Readable Dependency Edge Block

```yaml
units:
  - name: u1-robot-runtime-bridges
    kind: service
    depends_on: []
  - name: u2-web-control-gateway
    kind: service
    depends_on: [u1-robot-runtime-bridges]
  - name: u3-web-control-ui
    kind: ui
    depends_on: []
  - name: u4-launch-and-packaging
    kind: packaging
    depends_on: [u1-robot-runtime-bridges, u2-web-control-gateway, u3-web-control-ui]
```

---

## Dependency DAG Visualization

```mermaid
flowchart LR
    U1["U1: u1-robot-runtime-bridges (service)"] --> U2["U2: u2-web-control-gateway (service)"]
    U1 --> U4["U4: u4-launch-and-packaging (packaging)"]
    U2 --> U4
    U3["U3: u3-web-control-ui (ui)"] --> U4
```
<!-- Text fallback: u1-robot-runtime-bridges (service) and u3-web-control-ui (ui) have no dependencies (independent roots). u2-web-control-gateway (service) depends on u1-robot-runtime-bridges. u4-launch-and-packaging (packaging) depends on u1-robot-runtime-bridges, u2-web-control-gateway, and u3-web-control-ui. The graph is strictly acyclic. -->

---

## Direct Dependency Justification

| Dependent Unit | Depends On | Technical Reason |
|---|---|---|
| `u2-web-control-gateway` | `u1-robot-runtime-bridges` | `U2`'s host socket clients and integration tests directly consume `U1`'s extended `laptop_status.sock` (`origin`, `sessionOrigin`, `>= 5 Hz` continuous pose, `No Map Loaded`), `laptop_operator.sock` (`pause`/`resume`), extended `operator.sock` (velocity/stationarity), and `physical_operator.sock` (supervised manual `PhysicalMotionGate`). |
| `u4-launch-and-packaging` | `u1-robot-runtime-bridges`, `u2-web-control-gateway`, `u3-web-control-ui` | `U4` composes the unified simulation and physical launch files (`U1` + `U2`), bundles `U3`'s compiled static frontend assets into `scripts/release_archive.py`, and executes full-stack offline smoke tests across all three Units. |

---

## Cross-Unit Integration Points (Contracts Formalized in Contract Design)

| Producer Unit | Consumer Unit | Boundary & Mechanism | Key Data Crossing Boundary |
|---|---|---|---|
| `u1-robot-runtime-bridges` | `u2-web-control-gateway` | Local owner-only `0700` `SO_PEERCRED` `AF_UNIX` `SOCK_SEQPACKET` (`laptop_status.sock`, `laptop_operator.sock`, `operator.sock`, `physical_operator.sock`) | Map snapshot with `origin`, `sessionOrigin`, `>= 5 Hz` pose & validity, session phase (`ready`/`running`/`recovering`/`saving`/`paused`/`stopped`/`faulted`), `pause`/`resume`, wheel velocity & stationarity, mode switches, clamped manual drive & explicit C3 `STOP` |
| `u2-web-control-gateway` | `u3-web-control-ui` | Local LAN HTTP (`/api/v1/...`, static bundle with CSP `default-src 'self'`) + WebSocket (`/ws/v1/...`) | `OperatorStatusSnapshot` (`>= 5 Hz`, including `mapClassification`, `ownershipState`, `poseAgeMs`, `mapAgeMs`, inhibits), `MapViewSnapshot` (`>= 1 Hz`), `Take/Release Control`, `Stop Mapping`/`Resume`, `Switch to Manual`/`Auto`, `100 ms` manual drive heartbeats, `<= 1.0 s` tab session heartbeats, explicit `STOP` |
| `u3-web-control-ui` | `u4-launch-and-packaging` | Compiled offline static bundle directory (`dist/` -> `ros2_ws/src/amr_bringup/web_static/`) | Version-pinned static `index.html`, JS, CSS, SVG assets verified by `scripts/release_archive.py` SHA-256 manifest |
| `u1-robot-runtime-bridges`, `u2-web-control-gateway` | `u4-launch-and-packaging` | ROS 2 `amr_bringup` launch parameters & console script entry points | `bind_host`, `bind_port`, `startup_mode`, `runtime_dir`, `static_assets_dir`, `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` |

---

## Parallel Development Opportunities

Because `u3-web-control-ui` communicates exclusively over the versioned `/api/v1` and `/ws/v1` contract defined in **Contract Design** (and tests against deterministic WebSocket/HTTP mocks), the DAG admits multiple valid parallel work sets:

1. **Independent Root Set**: `u1-robot-runtime-bridges` (`service`) and `u3-web-control-ui` (`ui`) share zero code or test dependencies and can be built and verified simultaneously in isolated worktrees.
2. **Backend-vs-Frontend Overlap**: `u2-web-control-gateway` (`service`, once `u1` completes) and `u3-web-control-ui` (`ui`) can continue in parallel without blocking one another until joining at `u4-launch-and-packaging`.
3. **Convergence Point**: `u4-launch-and-packaging` (`packaging`) converges all three Units for launch wiring, release-archive allowlisting, and offline end-to-end smoke checks.
