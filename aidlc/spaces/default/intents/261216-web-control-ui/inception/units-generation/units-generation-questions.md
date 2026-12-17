# Units Generation — Decomposition & Deployment Topology Questions

Units Generation maps the 7 logical components from `components.md` into independently buildable, testable Units of Work (`U1`–`U{n}`), chooses deployment topology, and defines the cycle-free dependency DAG. (Economic build order and Bolt sequencing are decided later in Delivery Planning.)

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Architect] Unit boundary strategy, granularity, and unit kinds

How should we group the 7 components from `components.md` (`LaptopMappingRuntime`, `MotionGateAdapter`, `OperatorControlCoordinator`, `LiveMapTelemetryProjector`, `WebControlGateway`, `WebControlApp`, `LaunchAndPackaging`) into Units of Work?

A. **4 balanced Units aligned by runtime boundary and artifact kind (Recommended)**:
   - **`U1` (`u1-robot-runtime-bridges`, `kind: service`)**: Extends `LaptopMappingRuntime` (grid `origin`, `sessionOrigin`, continuous `>= 5 Hz` non-mutating pose readout while paused, `No Map Loaded` handling, `pause`/`resume`) and `MotionGateAdapter` (extended `operator.sock` velocity/stationarity + extended `PhysicalMotionGate` supervised manual mode & local owner-only physical gate IPC).
   - **`U2` (`u2-web-control-gateway`, `kind: service`)**: Local offline Python HTTP/WebSocket gateway + pure-Python `OperatorControlCoordinator` (`ControlLease`, `ManualDriveLease`, `Stop Mapping`/`Resume`, fail-fast stationary mode switch) + `LiveMapTelemetryProjector` (`Known`/`Discovering` classification, staleness, inhibits, static asset serving on `0.0.0.0:8080`).
   - **`U3` (`u3-web-control-ui`, `kind: ui`)**: Single-screen dark-mode JS/TS browser application (`WebControlApp` — all 17 `UX` decisions from `interaction-spec.md`: 2D occupancy canvas, pose HUD, Auto-Follow/pan-zoom, Control Ownership, Session & Mode `Stop Mapping`/`Resume`/`Switch`, `Slow`/`Normal` presets, 4-way D-Pad + keyboard deadman `STOP`, WCAG 2.1 AA, offline compiled bundle + `>= 90%` frontend tests).
   - **`U4` (`u4-launch-and-packaging`, `kind: packaging`)**: Unified primary simulation launch (replacing Stage 1 keyboard teleop as primary workflow), physical launch integration (`physical_mapping.launch.py`, `laptop_mapping.launch.py`), `.agents/skills/run-amr-project/`, `scripts/release_archive.py` allowlists, and offline end-to-end smoke + `>= 90%` multi-language CI checks.
B. **3 coarse Units (merge `U1` + `U2` into one backend `service` Unit)** — Combine all brownfield ROS runtime extensions and the new web gateway into one large `u1-host-backend` (`service`) Unit alongside `u2-web-control-ui` (`ui`) and `u3-launch-and-packaging` (`packaging`).
C. **5 finer Units (split `U1` into separate `u1-mapping-runtime` and `u2-motion-gate` Units)** — Split brownfield `LaptopMappingRuntime` and `MotionGateAdapter` into two separate `service` Units before `u3-web-control-gateway`, `u4-web-control-ui`, and `u5-launch-and-packaging`.
X. Other (please specify)

[Answer]: A

---

## Q2. [Architect] Host process deployment model for `WebControlGateway` across simulation and physical profiles

How should `u2-web-control-gateway` deploy and talk to `SimulationProfile` (`operator.sock`), `LaptopMappingService` (`laptop_operator.sock` / `laptop_status.sock`), and `PhysicalMotionGate` (inside `physical_mapping_node.py`) on the Ubuntu 26.04 LTS operator laptop?

A. **Dedicated standalone local Python process (`amr_web_gateway`) communicating uniformly over owner-only `AF_UNIX` `SOCK_SEQPACKET` sockets in both profiles (Recommended)** — Runs `WebControlGateway` + `OperatorControlCoordinator` + `LiveMapTelemetryProjector` as one lightweight standalone local process in both simulation and physical launches, connecting over existing `laptop_operator.sock` / `laptop_status.sock`, extended `operator.sock` (simulation), and a matching owner-only `0700` `SO_PEERCRED` `physical_operator.sock` exposed by `physical_mapping_node.py` (physical). Keeps `robot.psk`, C3 UDP, and ROS DDS strictly isolated in their existing processes with identical gateway code across both profiles.
B. **Embedded in-process inside `physical_mapping_node.py` for physical runs, standalone process for simulation** — Run the HTTP/WebSocket server inside the physical ROS node process on physical hardware and as a separate process in simulation.
C. **Run `WebControlGateway` as an `rclpy` ROS 2 node subscribing solely to ROS topics (`/map`, `/odom`, `/cmd_vel`)** — Bypass the existing `SOCK_SEQPACKET` session and motion-gate IPC sockets and communicate over ROS 2 topics/services instead.
X. Other (please specify)

[Answer]: A

---

## Q3. [Architect] Parallelism between `u3-web-control-ui` (`ui`) and backend Units (`u1` -> `u2`)

Should `u3-web-control-ui` be modeled as an independent DAG root (`depends_on: []`) built and tested against the formal `/api/v1` + `/ws/v1` schema from Contract Design in parallel with `u1 -> u2`, with final cross-stack integration verified in `u4-launch-and-packaging`?

A. **Yes — keep `u3-web-control-ui` independent (`depends_on: []`) for parallel build/test against Contract Design (Recommended)** — Allows frontend UI and backend runtime/gateway work to proceed independently (and pass all `>= 90%` unit/interaction tests in isolation), joining cleanly in `u4-launch-and-packaging` for full-stack launch, bundling, and offline smoke tests.
B. **No — force strict serial order (`u1` -> `u2` -> `u3` -> `u4`)** — Make `u3-web-control-ui` depend directly on `u2-web-control-gateway` so UI work waits until both backend Units finish.
X. Other (please specify)

[Answer]: A
