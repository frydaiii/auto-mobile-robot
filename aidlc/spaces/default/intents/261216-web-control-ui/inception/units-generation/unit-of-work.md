# Units of Work — `web-control-ui`

## Upstream Provenance

Derived from `components.md`, `decisions.md`, `requirements.md`, `stories.md` (`US1.1`–`US5.3`), `mockups.md`, `interaction-spec.md`, and confirmed deployment topology choices in `units-generation-questions.md` (`Q1 A`, `Q2 A`, `Q3 A`).

---

## Unit Directory & Classification Summary

| Unit ID | Directory | Kind | Components Included | Deployment Model | Complexity | Primary Workspace Paths |
|---|---|---|---|---|---|---|
| `U1` | `u1-robot-runtime-bridges` | `service` | `LaptopMappingRuntime`, `MotionGateAdapter` | Embedded inside existing ROS 2 `amr_bringup` runtime nodes (`simulation_profile_node`, `laptop_mapping_node`, `physical_mapping_node`) | `L` | `ros2_ws/src/amr_bringup/amr_bringup/` |
| `U2` | `u2-web-control-gateway` | `service` | `OperatorControlCoordinator`, `LiveMapTelemetryProjector`, `WebControlGateway` | Standalone local Python service (`amr_web_gateway`) communicating over owner-only `0700` `SO_PEERCRED` `AF_UNIX` `SOCK_SEQPACKET` sockets | `L` | `ros2_ws/src/amr_bringup/amr_bringup/web_control/` |
| `U3` | `u3-web-control-ui` | `ui` | `WebControlApp` | Pre-built offline static browser bundle (HTML/CSS/JS) served by `U2` with zero external CDN requests | `L` | `web-control-ui/` (build output staged into `ros2_ws/src/amr_bringup/web_static/`) |
| `U4` | `u4-launch-and-packaging` | `packaging` | `LaunchAndPackaging` | ROS 2 launch profiles, repository runner script, allowlisted offline release archive, and CI smoke/coverage wiring | `M` | `ros2_ws/src/amr_bringup/launch/`, `.agents/skills/run-amr-project/`, `scripts/`, `.github/workflows/` |

---

## Unit Definitions

### `U1`: `u1-robot-runtime-bridges` (`kind: service`)

- **Purpose**: Extend the existing brownfield ROS 2 robot runtime services in `ros2_ws/src/amr_bringup` so both simulation and physical profiles expose identical, safe, non-mutating pose/map observation and supervised manual-mode motion gating over local owner-only `AF_UNIX` `SOCK_SEQPACKET` sockets.
- **Boundaries & Owned Responsibilities**:
  - **Mapping Runtime Extensions (`laptop_mapping_node.py`, `laptop_mapping_backend.py`, `laptop_mapping_models.py`)**:
    - Expose occupancy grid `origin` (`originX`, `originY`, `originYaw` defaulting to `0.0` for persisted 2-tuple origins) and `sessionOrigin` (`created` vs. `selected`) on `status_snapshot()` and `visualization_snapshot()` (`laptop_status.sock`).
    - Handle `No Map Loaded` (`mapId == 'none'`) cleanly in `visualization_snapshot()` without raising `ValueError`.
    - Separate `/map`-independent `>= 5 Hz` live pose reading (`map -> odom -> base_link` TF / `/odom` / `OdometryPoseTracker`) from autonomous `ExplorationPlanner` actuation so live robot pose updates continuously during `manual` driving while autonomous mapping is paused — explicitly prohibiting occupancy-mutating `ingest_lidar_scan()` updates against a paused `Known Map`.
    - Expose clean, idempotent `pause` (`Stop Mapping`, honoring `saving` and `faulted` phases) and `resume` (`Resume`, only when resumable paused session exists) over `laptop_operator.sock`.
  - **Motion Gate Extensions (`simulation_profile_node.py`, `simulation_mode_gate.py`, `physical_robot_adapter.py`, `physical_mapping_node.py`)**:
    - Extend `SimulationProfile` (`operator.sock`) `state` response to include measured wheel/body velocity, `stationary` flag, and startup `ack`/`resume` / safe `autonomous` startup initialization support while preserving `SimulationModeGate`'s two-phase `transitioning -> confirm_stationary` safety guarantees.
    - Extend `PhysicalMotionGate` (`physical_robot_adapter.py`) to support supervised `manual` mode: run `_check_inputs()` during `manual` mode, authorize manual C3 `DRIVE_PERMISSION` windows (matching `firmware/esp32_robot_controller/core/controller.hpp:97-104`, where explicit C3 `STOP` transitions cleanly to `DriveState::stopped` with `Fault::none` and fresh `authorization_id` on next press per `controller.hpp:66`), run wheel-feedback `confirm_stationary()` in `PhysicalRuntime.poll()`, block manual admission fail-closed on `inhibited`/`faulted`/stale telemetry, and expose a matching owner-only `0700` `SO_PEERCRED` `AF_UNIX` `SOCK_SEQPACKET` endpoint (`physical_operator.sock`) inside `physical_mapping_node.py` without exposing `robot.psk` or C3 UDP.
- **Deployment Model**: Embedded extensions inside existing `amr_bringup` ROS 2 runtime executables.
- **Implementation Notes & Constraints**:
  - Preserve `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, `0700` runtime dir / `SO_PEERCRED` UID checks, `0600` `robot.psk`, `C5` 2-hour persistence invariants, and `C6` hardware/software evidence separation (`NFR9`).
  - Fail-first TDD with `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`, `branch = True`).

---

### `U2`: `u2-web-control-gateway` (`kind: service`)

- **Purpose**: Deliver the dedicated standalone local Python web gateway (`amr_web_gateway`) hosting the pure-Python `OperatorControlCoordinator` and `LiveMapTelemetryProjector` domain modules plus thin offline HTTP/WebSocket serving on `0.0.0.0:8080`.
- **Boundaries & Owned Responsibilities**:
  - **Pure-Python Domain Core (`OperatorControlCoordinator`)**:
    - Single host lock + injected monotonic clocks (`time.monotonic_ns()`) owning exclusive single-tab `ControlLease` (monotonic `controlEpoch`, immediate claim when idle, stationary multi-tab takeover with displaced-tab demotion, automatic `3.0 s` stale-tab revocation on missed `<= 1.0 s` session heartbeats).
    - Own `ManualDriveLease` (keyed by stable `driveLeaseId`, per-epoch monotonic `lastAppliedSeq`, `CommandGate` deterministic clamping to `±0.15 m/s` and `±0.60 rad/s`, rejection of `NaN`/infinite/wrong-epoch/wrong-mode frames, host monotonic deadman cutoff `<= 200 ms` physical / `<= 300 ms` simulation).
    - Orchestrate `Stop Mapping` / `Resume` (forwarding to `laptop_operator.sock`) and fail-fast stationary `Switch to Manual` / `Switch to Auto` (checking stationarity first and bridging async `transitioning -> confirm_stationary` cleanly over `operator.sock` / `physical_operator.sock`).
  - **Pure-Python Read Model (`LiveMapTelemetryProjector`)**:
    - Classify `Known Map` / `Discovering Map` / `No Map Loaded` (`select-map` in `ready`/`paused`/`stopped` -> `Known Map`; `create-map` OR `running`/`recovering` -> `Discovering Map`), include `mapClassification` and `ownershipState` directly on `>= 5 Hz` `OperatorStatusSnapshot`, validate occupancy grids (retaining last valid grid on malformed frames), distinguish `poseValid = false` strictly from `(0, 0)`, track independent `poseAgeMs` and `mapAgeMs`, and translate gate/session/coordinator faults into concise plain-language inhibits.
  - **Thin Local HTTP/WS Server (`WebControlGateway`)**:
    - Bind configurable `--host` / `--port` (default `0.0.0.0:8080`, supporting `127.0.0.1`), print clickable `localhost` and detected LAN IPv4 URLs, fail fast on invalid config/port conflict/missing static bundle, serve static files with `Content-Security-Policy: default-src 'self'`, enforce versioned `/api/v1` & `/ws/v1` JSON schema + `<= 64 KiB` payload limits, fan out telemetry to `5+` read-only tabs + `1` controlling tab (`<= 10%` of one core, `<= 256 MiB` RSS), and emit structured ISO 8601 UTC + monotonic audit logs redacting all secrets.
- **Deployment Model**: Standalone local Python console executable (`amr_web_gateway`) installed via `amr_bringup`.
- **Implementation Notes & Constraints**:
  - Permissive OSS Python HTTP/WS library (`\$0`, MIT/BSD/Apache-2.0); zero cloud/external network access.
  - Fail-first TDD with `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`, `branch = True`).

---

### `U3`: `u3-web-control-ui` (`kind: ui`)

- **Purpose**: Deliver the complete single-screen responsive dark-mode browser application (`WebControlApp`) covering every screen, control, interaction state, and accessibility requirement specified in `mockups.md`, `interaction-spec.md` (`UX0.0.1`–`UX5.3.1`), `design-system-mapping.md`, and `accessibility-checklist.md`.
- **Boundaries & Owned Responsibilities (Explicit Screen & Control Ownership)**:
  - **Shell & Responsive Layout (`AppShellLayout`, `ControlDock`)**: Single-screen dark-mode utility layout across Desktop (`>= 1024 px` right rail), Tablet (`768–1023 px` compact split), and Mobile Portrait (`360x740` zero-scroll single-screen layout with compact thumb dock and `>= 48x48 px` targets).
  - **Status & Feedback Surfaces (`TopStatusHeader`, `StatusBadge`, `InhibitBanner`, `PoseTelemetryHud`)**: Persistent 5-badge paired icon + text header (`Connected`/`Reconnecting`/`Disconnected`, `Known Map`/`Discovering Map`/`No Map Loaded`, `Autonomous`/`Manual`, `Controlling`/`Read-Only · No Active Controller`/`Read-Only · Controlled Elsewhere`, `Localized`/`Pose Unavailable`), plain-language HTML-escaped `role="alert"` inhibit/fault banner, and bottom-left numeric pose/velocity HUD (`m`, `deg`, `m/s`, `rad/s`, `n/a` when unknown, independent pose/map `"Last updated Xs ago"` staleness badges).
  - **2D Map & Camera (`MapViewportCanvas`, `RobotPoseOverlay`, `MapCameraControls`)**: Fixed-world HTML5 2D Canvas rendering occupancy grid projected by `origin (x, y, yaw)` & `resolution`, cyan directional robot chevron updating at `>= 5 Hz` during both autonomous and manual modes, dashed ghost / hidden marker when `poseValid = false` (never snapping to `(0, 0)`), Auto-Follow default with mouse/touch pan & wheel/pinch zoom override, and `Zoom +` / `Zoom -` / `Re-center on Robot` (with fit-bounds fallback when `poseValid = false`), plus distinct `Loading`, `No Map Loaded`, and `Error` views.
  - **Ownership, Session & Mode Controls (`ControlOwnershipCard`, `SessionModeCard`)**: Safe `Read-Only Viewing` entry on load/reload/reconnect, `Take Control` / `Release Control`, context-aware `Stop Mapping` (with `Pausing...` during `saving`), `Resume` (hidden when idle/non-resumable/faulted), `Switch to Manual`, and `Switch to Auto` (blocking manual entry on host faults).
  - **Deadman Manual Driving (`SpeedPresetToggle`, `ManualDrivePad`, `ManualStopButton`)**: `Slow (50%)` / `Normal (100%)` segmented toggle (defaulting to `Slow` on entering `manual`, using valid ARIA `role="radiogroup"`/`role="radio"` or `aria-pressed`), 4-way hold-to-move D-Pad (`Forward`, `Reverse`, `Turn Left`, `Turn Right`, `touch-action: none`), desktop `W/A/S/D` & Arrow holds, deterministic zero-velocity on any simultaneous multi-key/button hold, prominent software **`STOP`** (`aria-label="Stop Drive"`, never `EMERGENCY STOP`, `Spacebar` unconditional stop precedence in `Manual` mode), and `<= 50 ms` release/`blur`/`visibilitychange`/`pagehide`/`pointercancel`/demotion stop emission plus `100 ms` hold heartbeats and `<= 1.0 s` session heartbeats.
  - **Offline Build & Accessibility**: 100% offline compiled static bundle (system fonts, zero CDN requests, WCAG 2.1 AA contrast including `>= 3:1` interactive borders `#5B7290`+ and clear map free/unknown contrast, skip-to-controls link, visible focus rings, `prefers-reduced-motion`).
- **Deployment Model**: Pre-built static frontend bundle compiled at build time (`web-control-ui/`) and staged into `amr_bringup` static assets for `U2` to serve offline.
- **Implementation Notes & Constraints**:
  - Built and TDD-tested independently against the formal `/api/v1` & `/ws/v1` contract from Contract Design (`>= 90%` JS/TS line/branch coverage via automated frontend test runner).

---

### `U4`: `u4-launch-and-packaging` (`kind: packaging`)

- **Purpose**: Wire `U1`, `U2`, and `U3` into unified simulation and physical ROS 2 launches, update the repository runner and operator documentation, synchronize `scripts/release_archive.py` allowlists, and verify full-stack offline smoke tests and `>= 90%` whole-codebase CI coverage.
- **Boundaries & Owned Responsibilities**:
  - **Unified Primary Simulation Launch (`ros2_ws/src/amr_bringup/launch/`)**: Compose Gazebo Sim, `SimulationProfile`, `LaptopMappingService`, and `amr_web_gateway` (serving compiled `U3` assets) into the unified primary simulation launch starting safely stationary in `autonomous` mode (`No Map Loaded` unless an explicit startup session flag is passed), replacing standalone `mapping.launch.py` + `teleop_twist_keyboard` as the primary workflow while keeping legacy `mapping.launch.py` regression tests green.
  - **Physical Host Profile Integration (`physical_mapping.launch.py`, `laptop_mapping.launch.py`)**: Wire `amr_web_gateway` into physical and laptop mapping launches with configurable `--host`/`--port` while preserving `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, `robot.psk` isolation, and `NFR9` hardware commissioning boundaries.
  - **Repository Runner & Docs (`.agents/skills/run-amr-project/`, `docs/`)**: Update `run.sh`, `SKILL.md`, and operator docs to launch and report the unified web control URL.
  - **Offline Release Archive & Whole-Codebase CI (`scripts/release_archive.py`, `scripts/amr_release_checks.sh`, `.github/workflows/amr-release.yml`, `tests/`)**: Allowlist all new `amr_bringup` gateway modules, launch files, and compiled `web-control-ui` static assets in `scripts/release_archive.py` (`_allowed()`, `ROS_COMMANDS`, `REQUIRED_PAYLOADS`), add network-isolated (`unshare --net`) HTTP 200 offline smoke checks, and enforce `>= 90%` automated coverage across Python (`ros2_ws/src/amr_*` + `scripts/`), frontend `web-control-ui` JS/TS, and C++ (`amr_simulation` + `firmware/esp32_robot_controller/core`).
- **Deployment Model**: Packaging, launch composition, and CI verification layer spanning `ros2_ws/`, `web-control-ui/`, `scripts/`, `tests/`, and `.agents/skills/run-amr-project/`.
- **Implementation Notes & Constraints**:
  - Must maintain strict zero-internet offline verification (`unshare --net`) and `>= 90%` coverage on modified `scripts/` modules (`tests/`).
