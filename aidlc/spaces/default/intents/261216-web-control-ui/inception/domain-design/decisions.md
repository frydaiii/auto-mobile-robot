# Architecture Decision Records — `web-control-ui`

This log records the significant domain-design and brownfield integration decisions for `web-control-ui` (`components.md`), following the Inception Architecture Standards (`Context`, `Decision`, `Consequences`, `Alternatives Rejected`, and security/compliance implications).

---

## ADR-001: Hexagonal Decomposition of the Local Web Control Domain

- **Status**: Accepted
- **Date**: 2026-12-17
- **Source**: `domain-design-questions.md` (`Q1 A`), `team-practices.md`, `architecture.md`

### Context
The existing `amr_bringup` codebase strictly separates pure-Python domain logic (frozen dataclasses, fail-closed validation, injected monotonic clocks) from thin ROS 2 / Unix `SOCK_SEQPACKET` / C3 UDP adapters (`team-practices.md`), and enforces `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`), `>= 90%` frontend JS/TS coverage, and `>= 90%` C++ coverage. Adding browser-based map supervision, single-tab control ownership, active-mapping `Stop Mapping`/`Resume`, and deadman manual driving introduces both safety-critical write-side state transitions and read-heavy map/pose telemetry projection over local Wi-Fi.

### Decision
We decompose the logical architecture into 4 new focused building blocks (`WebControlApp`, `WebControlGateway`, `OperatorControlCoordinator`, `LiveMapTelemetryProjector`) interacting with 2 extended brownfield boundaries (`MotionGateAdapter`, `LaptopMappingRuntime`) and 1 enabling boundary (`LaunchAndPackaging`), forming a strictly acyclic DAG (`components.md`). Pure-Python `OperatorControlCoordinator` and `LiveMapTelemetryProjector` have zero HTTP, WebSocket, or `rclpy` runtime dependencies.

### Consequences
- **Positive**:
  - Control-lock races, deadman lease cutoffs, `Known` vs. `Discovering` map classification, and malformed-grid guards can be TDD-tested deterministically at microsecond speed with injected monotonic clocks (`>= 90%` branch coverage).
  - Security boundary is explicit: `WebControlGateway` enforces CSP (`default-src 'self'`), schema/size limits (`<= 64 KiB`), and secret redaction before any input reaches domain logic; ROS 2 DDS remains `LOCALHOST`-isolated and `robot.psk`/C3 UDP stay confined inside `MotionGateAdapter`.
  - Clear ownership prevents circular dependencies and lets Units Generation split backend domain, transport, physical gate, and frontend cleanly.
- **Negative**:
  - Introduces thin boundary translation structs between `WebControlGateway`, `OperatorControlCoordinator`, and `LiveMapTelemetryProjector`.
- **Neutral**:
  - Deployment topology (e.g., whether `WebControlGateway`, `OperatorControlCoordinator`, and `LiveMapTelemetryProjector` run inside one local Python process) is deliberately deferred to Units Generation.

### Alternatives Rejected
1. **Coarse 2-component split (`MonolithicWebGateway` + `WebControlApp`)**: Rejected because coupling HTTP/WebSocket async I/O with safety-critical control-lock and deadman-timer logic makes deterministic monotonic-clock unit testing harder and increases blast radius when transport framing changes.
2. **Embed web gateway and control lock directly inside `LaptopMappingService`**: Rejected because `LaptopMappingService` already owns `MapStore`, `SessionCoordinator`, SLAM bridging, and 2-hour `C5` persistence invariants (`architecture.md`); adding LAN HTTP/WS servers and multi-tab leases into it violates single responsibility and risks destabilizing `C5` endurance checks.

---

## ADR-002: Physical ESP32-S3 Manual Stop & `<= 200 ms` Lease Strategy Without Firmware Redesign

- **Status**: Accepted
- **Date**: 2026-12-17
- **Source**: `domain-design-questions.md` (`Q2 A`), `architecture.md`, `requirements.md` (`FR3.4`, `NFR1`)

### Context
On physical hardware (`firmware/esp32_robot_controller/core/controller.hpp`), `RobotController` enforces a `250 ms` drive-packet watchdog inside a `2000 ms` `DRIVE_PERMISSION` window (`500 ms` renewal). Receiving a C3 `STOP` frame or exceeding the `250 ms` watchdog puts the ESP32-S3 into `DriveState::inhibited`, requiring explicit recovery/re-authorization before driving again. Meanwhile, `requirements.md` (`FR3.4`, `NFR1`) requires responsive tap-and-release D-pad driving on physical hardware with `<= 350 ms` end-to-end deadman cutoff and zero unrecoverable faults on normal button release.

### Decision
`MotionGateAdapter` (extending `PhysicalMotionGate` in `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py`) manages supervised `manual` mode entirely on the host without modifying ESP32-S3 firmware wire formats:
1. While in supervised `manual` mode with healthy sensors and an active `ControlLease`, `PhysicalMotionGate` maintains a renewable C3 `DRIVE_PERMISSION` window (`500 ms` renewal) during active manual operation.
2. On normal D-pad directional release, the host commands zero-velocity `DRIVE(0, 0)` (stopping wheels immediately while keeping `RobotController` cleanly ready for the next D-pad press without tripping `inhibited`).
3. On silent Wi-Fi/browser lease loss, the physical host manual drive-lease expires strictly below the firmware watchdog margin (`<= 200 ms` physical lease timeout vs. `250 ms` firmware watchdog; simulation keeps `<= 300 ms`), immediately zeroing velocity and issuing explicit C3 `STOP` + permission revocation.
4. On explicit manual `STOP` (`Stop Drive`), `Switch to Auto`, `Release Control`, disconnect, or hardware/sensor fault, the host immediately issues explicit C3 `STOP` and revokes `DRIVE_PERMISSION`; any `inhibited`, `faulted`, or stale telemetry state blocks manual admission fail-closed.

### Consequences
- **Positive**:
  - Eliminates the `300 ms > 250 ms` timing contradiction and avoids putting the ESP32-S3 into `inhibited` on every normal finger lift, keeping D-pad responsiveness smooth.
  - Preserves existing C3 v1 HMAC-SHA256 wire vectors (`host/wire_vector.txt`), ESP-IDF `v6.1.1` firmware builds, and `C6` qualification stability with zero firmware protocol drift.
  - Security & safety: `robot.psk` and private C3 UDP (`SO_BINDTODEVICE`) never cross out of `MotionGateAdapter`; software simulation/loopback tests remain explicitly separated from physical commissioning (`NFR9`).
- **Negative**:
  - Requires deterministic host-side `DRIVE(0, 0)` keepalive cadence while idle in `manual` mode (or clean permission teardown after an idle grace window) so the `250 ms` firmware watchdog does not unexpectedly fire between consecutive D-pad taps — exact state timing will be formalized in Contract Design.

### Alternatives Rejected
1. **Send explicit C3 `STOP` on every D-pad release and re-acquire `DRIVE_PERMISSION` on every press**: Rejected because every finger lift forces `DriveState::inhibited` and adds full UDP handshake/ACK round-trip latency before each subsequent tap.
2. **Modify ESP32-S3 C++ firmware (`controller.hpp`) to add a new soft-stop packet/state**: Rejected because it breaks C3 wire simplicity, increases firmware regression surface, and is unnecessary when `DRIVE(0, 0)` already commands zero wheel duty safely within existing `MotorHealth` and `100 ms` MKE-M18 watchdogs.

---

## ADR-003: Continuous Passive Pose Ingestion in `LaptopMappingRuntime` During Paused-Mapping Manual Driving

- **Status**: Accepted
- **Date**: 2026-12-17
- **Source**: `domain-design-questions.md` (`Q3 A`), `stories.md` (`US2.2`, `US2.3`, `US4.1`)

### Context
In the existing codebase (`ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py`), `LaptopMappingService._step_live_mapping()` returns immediately whenever session phase is `paused` or `stopped`. Because entering `manual` mode via `Stop Mapping` -> `Switch to Manual` pauses autonomous mapping (`US4.1`, `US4.2`), keeping that early return would freeze `visualization_snapshot().pose` while the operator drives manually (`US2.3`). Additionally, `visualization_snapshot()` currently omits occupancy grid `origin (x, y, yaw)` needed for accurate world-to-grid projection (`US2.2`).

### Decision
Extend `LaptopMappingRuntime` (`LaptopMappingService`) to separate passive sensor/SLAM/pose observation ingestion from autonomous frontier exploration actuation:
1. Whenever a session is loaded (`ready`, `paused`, `stopped`, `running`), continue ingesting `C1` observations (`OdometryPoseTracker` / `RosSlamBridge` `map -> odom -> base_link` TF and `/map` snapshots) so live pose updates at `>= 5 Hz` during `manual` driving.
2. Gate `ExplorationPlanner` autonomous velocity proposals and autonomous `MotionGate` admission strictly to `phase == running && mode == autonomous`.
3. Add `origin: {x, y, yaw}` and `sessionOrigin` (`created` vs. `selected`) to `visualization_snapshot()` / `status_snapshot()` so `LiveMapTelemetryProjector` classifies `Known Map` vs. `Discovering Map` accurately without guessing from `lastCommittedVersionId`.

### Consequences
- **Positive**:
  - Guarantees live robot position and heading move smoothly on the 2D map at `>= 5 Hz` in `map` frame while driving manually, with zero frame mismatch against the rendered occupancy grid.
  - Preserves `LaptopMappingRuntime` as the single source of truth for `MappingSessionRecord` and `MapStore` checkpoints (`EX-01`).
- **Negative**:
  - Requires careful regression testing to ensure passive observation ticks in `paused`/`stopped` phases never emit autonomous velocity proposals or unintended `MapStore` checkpoint mutations.

### Alternatives Rejected
1. **Read raw `/odom` directly inside `LiveMapTelemetryProjector` whenever `LaptopMappingRuntime` is paused**: Rejected because raw `odom`-frame coordinates drift relative to the SLAM `map`-frame occupancy grid and duplicate pose-tracking ownership across two components.
2. **Accept frozen robot pose while driving in `manual` mode**: Rejected because it directly violates `US2.3` (`AC2.3.2`) and degrades operator situational awareness during manual recovery maneuvers.

---

## ADR-004: Unified Stationary `autonomous` Startup Default & Fail-Fast Stationarity Pre-Check

- **Status**: Accepted
- **Date**: 2026-12-17
- **Source**: `domain-design-questions.md` (`Q4 A`), `stories.md` (`US1.2`, `US1.3`, `US4.2`), `architecture.md`

### Context
Currently, `SimulationModeGate` initializes in `manual` mode with a latched `gate restart` fault and waits up to `2.0 s` for wheel velocities `<= 0.01 rad/s` on mode switches, whereas `PhysicalMotionGate` initializes in `autonomous` mode (`architecture.md`). Divergent startup defaults and blocking mode-switch waits across profiles create unpredictable operator behavior and ambiguous test expectations.

### Decision
Standardize both unified simulation (`LaunchAndPackaging`) and physical (`physical_mapping.launch.py`) profiles behind `MotionGateAdapter` and `OperatorControlCoordinator`:
1. Both profiles start in the exact same deterministic safe state: `mode = autonomous`, stationary with zero commanded velocity, `No Active Controller` (all tabs enter `Read-Only Viewing`), and `No Map Loaded` unless an explicit startup session flag is passed.
2. `OperatorControlCoordinator` performs a fail-fast stationarity pre-check (`|v| <= v_eps` and `|w| <= w_eps` with zero active drive command) before delegating `Switch to Manual`, `Switch to Auto`, or multi-tab `Take Control` takeover to `MotionGateAdapter` — immediately returning a plain-language inhibit reason when moving rather than blocking the UI for `2.0 s`.

### Consequences
- **Positive**:
  - Identical operator mental model and identical automated acceptance test expectations across simulation and physical profiles.
  - Fail-fast UI feedback prevents ambiguous "hanging button" states when an operator clicks `Switch to Auto` or `Take Control` while rolling.
- **Negative**:
  - Unified simulation startup must explicitly clear/initialize `SimulationModeGate` into safe stationary `autonomous` state (while keeping existing `SimulationModeGate` unit tests backward-compatible).

### Alternatives Rejected
1. **Preserve divergent profile defaults (`manual` in sim, `autonomous` on physical) and differing wait semantics**: Rejected because simulation tests would no longer match physical operator workflows (`US1.2` vs. `US1.3`).
2. **Start both simulation and physical profiles in `manual` mode by default**: Rejected because `autonomous` with zero active session and `Read-Only Viewing` is strictly safer fail-closed on physical hardware power-up (`AC1.3.3`).

---

## ADR-005: Trusted Host-Side Single-Tab `ControlLease` with Monotonic Epochs & `3.0 s` Stale-Tab Expiry

- **Status**: Accepted
- **Date**: 2026-12-17
- **Source**: `requirements.md` (`FR2.1`–`FR2.4`, `NFR3`, `NFR4`), `stories.md` (`US3.1`, `US3.2`)

### Context
Multiple desktop and mobile browser tabs may connect simultaneously over local Wi-Fi with zero login walls (`C-07`, `EX-03`). Client-side UI locking alone cannot prevent stale packets from a displaced tab, simultaneous `Take Control` clicks, or a permanently stuck lock when a controlling phone loses Wi-Fi or enters mobile background sleep.

### Decision
`OperatorControlCoordinator` is the sole authoritative owner of `ControlLease`, keyed by a strictly monotonic `controlEpoch` integer and tracked with host monotonic clocks (`time.monotonic_ns()`):
1. Every mutating command (`Stop Mapping`, `Resume`, `Switch to Manual`, `Switch to Auto`, manual drive heartbeat, manual `STOP`) must carry the active `(clientSessionId, controlEpoch)` and is rejected immediately on mismatch.
2. Concurrent `Take Control` requests serialize under one host lock; when occupied, takeover succeeds only if the fail-fast stationarity check passes, incrementing `controlEpoch` and broadcasting demotion to the displaced tab.
3. `ControlLease` auto-expires after `3.0 s` of missed tab-session heartbeats (`<= 1.0 s` client cadence), returning host ownership to `No Active Controller` (while manual motion already stopped within `<= 200 ms` physical / `<= 300 ms` simulation).

### Consequences
- **Positive**:
  - Prevents split-brain control, stale late-arriving WebSocket drive packets, and permanently orphaned locks without introducing login walls or external databases.
  - Security & compliance: Enforces trusted server-side authorization on every mutating WebSocket/HTTP call on the local LAN (`NFR3`).
- **Negative**:
  - Requires browser tabs holding control to maintain a lightweight `<= 1.0 s` session heartbeat even while idle (separate from the `100 ms` manual drive-hold heartbeat).

### Alternatives Rejected
1. **Client-side-only UI locking without host `controlEpoch`**: Rejected because network races, page refreshes, or crafted local packets could drive the robot from multiple tabs simultaneously.
2. **Indefinite lock retention until explicit `Release Control` or reconnect**: Rejected because a crashed or sleeping phone would block control recovery without manual takeover (`Q5`).
