# Domain Design — Architectural & Component Boundary Questions

These questions settle the logical building blocks, entity ownership, and brownfield integration boundaries for `components.md` and `decisions.md` (ADRs). (Deployment topology is decided next in Units Generation; exact wire payloads and tech-stack NFR patterns follow in Contract Design and NFR stages.)

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Architect] Logical component decomposition for the web control domain and brownfield integration

Following the repository's existing hexagonal pattern (`team-practices.md`: pure-Python domain helpers separated from thin ROS/socket/transport adapters), how should we decompose the logical building blocks of `web-control-ui`?

A. **Focused hexagonal decomposition — 4 new building blocks + 3 existing/enabling boundaries (Recommended)** — Separate distinct responsibilities and change rates into:
   1. `WebControlApp` (browser single-screen UI, map canvas, D-Pad/keyboard deadman controller),
   2. `WebControlGateway` (thin local HTTP/WS transport, static offline bundle serving, CSP, schema/size validation),
   3. `OperatorControlCoordinator` (pure-Python domain owner of `ControlLease`, `ManualDriveLease`, speed-preset clamping, active-mapping `Stop Mapping`/`Resume`, and stationary mode-switch orchestration),
   4. `LiveMapTelemetryProjector` (pure-Python domain owner of `MapViewState` classification, occupancy grid `origin` projection, pose/staleness normalization, and inhibit banner aggregation),
   5. `MotionGateAdapter` (unified port bridging `SimulationModeGate` via `operator.sock` and extended `PhysicalMotionGate` supervised manual mode),
   6. `LaptopMappingRuntime` (extended existing `LaptopMappingService` exposing grid `origin`, `pause`/`resume`, and continuous pose updates), and
   7. `LaunchAndPackaging` (unified simulation launch, physical launch wiring, `.agents/skills/run-amr-project/`, and `scripts/release_archive.py` parity).
B. **Coarse 2-component split (`MonolithicWebGateway` + `WebControlApp`)** — Place HTTP/WS serving, single-tab control ownership, deadman timers, map classification, and ROS/socket bridging inside one single `WebControlGateway` component.
C. **Embed web gateway and control lock directly inside `LaptopMappingService`** — Extend `LaptopMappingService` to own HTTP/WS transport, tab ownership, and manual drive leases directly without separate domain components.
X. Other (please specify)

[Answer]: A

---

## Q2. [Architect] Physical ESP32-S3 `250 ms` C3 watchdog and normal D-pad release vs. lease-expiry stopping strategy

In `firmware/esp32_robot_controller/core/controller.hpp` (`architecture.md`), `RobotController` enforces a `250 ms` drive-packet watchdog inside a `2000 ms` `DRIVE_PERMISSION` window, and receiving a C3 `STOP` frame or hitting the `250 ms` watchdog puts the controller into `inhibited` state. How should `MotionGateAdapter` / `PhysicalMotionGate` handle normal D-pad release versus silent Wi-Fi drop or explicit `STOP` (`Stop Drive`)?

A. **Zero-velocity `DRIVE(0, 0)` on normal D-pad release + physical host drive-lease timeout `<= 200 ms` + explicit C3 `STOP` on `STOP` button / mode exit / control release / fault (Recommended)** — Keeps zero firmware wire changes: while in supervised `manual` mode, normal D-pad release commands `DRIVE(0, 0)` (stopping the robot immediately while keeping the controller cleanly ready for the next D-pad press without tripping `inhibited`); host manual drive-lease expiry runs strictly below the firmware margin (`<= 200 ms` on physical, still `<= 300 ms` in simulation, `<= 350 ms` end-to-end) and emits zero-velocity / explicit C3 `STOP` on `STOP` (`Stop Drive`), `Switch to Auto`, `Release Control`, disconnect, or fault.
B. **Send explicit C3 `STOP` on every D-pad release and auto-reauthorize `DRIVE_PERMISSION` on the next press** — Every button release transitions the ESP32-S3 to `inhibited`, requiring a fresh `DRIVE_PERMISSION` round-trip ACK before every subsequent directional press.
C. **Modify ESP32-S3 C++ firmware (`controller.hpp`) to introduce a new non-inhibiting soft-stop packet/state** — Extend firmware state transitions and host CTest fixtures specifically for web manual mode.
X. Other (please specify)

[Answer]: A

---

## Q3. [Architect] Keeping live robot pose updating at `>= 5 Hz` during `manual` driving while autonomous mapping is paused

Currently, `LaptopMappingService._step_live_mapping()` returns immediately when session phase is `paused` or `stopped`, which would freeze the robot pose marker during `manual` driving (`US2.3`). Which component should own continuous pose updates while autonomous exploration is paused?

A. **Split passive observation/pose ingestion from autonomous exploration actuation inside `LaptopMappingRuntime` (Recommended)** — Keep `C1` observation ingestion (`OdometryPoseTracker` / `RosSlamBridge` `map -> odom -> base_link` TF and `/map` snapshot updates) running continuously whenever a session is loaded (`ready`, `paused`, `stopped`, `running`), while restricting only `ExplorationPlanner` autonomous velocity proposals to `phase == running && mode == autonomous`.
B. **Bypass `LaptopMappingRuntime` and read raw `/odom` directly in `LiveMapTelemetryProjector` during `manual` mode** — Compute an independent odometry-only pose inside the web gateway whenever mapping is paused (accepts potential `odom`-to-`map` frame drift against the SLAM grid).
C. **Do not update robot pose on the map while autonomous mapping is paused** — Keep pose frozen during `manual` mode until autonomous exploration resumes.
X. Other (please specify)

[Answer]: A

---

## Q4. [Architect] Unified startup operating mode and fail-fast stationarity check across simulation and physical profiles

Currently, `SimulationModeGate` starts in `manual` mode with a `2.0 s` wait on mode switches, whereas `PhysicalMotionGate` starts in `autonomous` mode (`architecture.md`). How should `OperatorControlCoordinator` and `MotionGateAdapter` unify startup behavior and stationarity checking?

A. **Consistent stationary `autonomous` startup default (`No Map Loaded` unless a startup session flag is passed) + fail-fast stationarity pre-check in `OperatorControlCoordinator` (Recommended)** — Both unified simulation and physical launches open in the same deterministic safe state (`autonomous`, stationary, zero velocity, `Read-Only Viewing`, `No Map Loaded` unless launched with an explicit session flag), and `OperatorControlCoordinator` enforces a fail-fast stationarity check (`|v| <= v_eps` and `|w| <= w_eps`) before delegating mode switches or multi-tab takeovers to either `SimulationModeGate` or `PhysicalMotionGate`.
B. **Preserve divergent profile defaults (`manual` in simulation, `autonomous` on physical) and differing mode-switch waits** — Allow simulation to wait up to `2.0 s` while physical rejects fail-fast.
C. **Start both unified simulation and physical profiles in `manual` mode by default** — Boot both runtimes directly into `manual` mode with zero velocity.
X. Other (please specify)

[Answer]: A
