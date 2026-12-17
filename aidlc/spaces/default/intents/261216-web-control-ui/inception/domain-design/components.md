# Component Catalogue — `web-control-ui`

## Provenance & Upstream Inputs

Derived from `requirements.md`, `stories.md` (`US1.1`–`US5.3`), `architecture.md`, `component-inventory.md`, `team-practices.md`, and confirmed boundary choices in `domain-design-questions.md` (`Q1 A`–`Q4 A`). Architectural rationales and rejected alternatives are recorded in `decisions.md` (`ADR-001`–`ADR-005`).

---

## Machine-Readable Component Catalogue

```yaml
components:
  - name: WebControlApp
    summary: Single-screen responsive dark-mode browser application for live 2D map viewing, ownership/session/mode control, and hold-to-move deadman driving.
    behaviour: >
      Starts every tab safely in Read-Only Viewing with mutation and drive controls disabled; renders fixed-world 2D occupancy grids projected by map origin and resolution plus live directional robot pose (never snapping Pose Unavailable to origin); manages Auto-Follow camera with manual pan/zoom override and Re-center on Robot; streams 100 ms manual hold heartbeats with monotonic sequence numbers while a single unambiguous direction is held in manual mode; cancels motion on simultaneous multi-direction holds and emits explicit stop within <= 50 ms on release, STOP (Stop Drive), Spacebar, window blur, visibilitychange, pagehide, pointercancel, or control-lock demotion; reconnects automatically with capped exponential backoff and jitter into Read-Only Viewing; enforces WCAG 2.1 AA contrast, >= 48x48 px targets, and zero runtime external network requests.
    responsibilities:
      - Render persistent 5-badge status header, plain-language inhibit banner, 2D occupancy canvas, pose HUD, and responsive control dock
      - Manage browser-local camera viewport state (Auto-Follow vs. manual pan/zoom)
      - Manage browser-local D-Pad/keyboard hold state, SpeedPreset selection (defaulting to Slow on manual entry), and client deadman cutoff timers
      - Maintain WebSocket reconnection with capped backoff and full state resynchronization
    depends_on:
      - component: WebControlGateway
        interaction: Fetches offline static bundle and exchanges versioned telemetry snapshots, control ownership/mode/session actions, and deadman manual drive frames over HTTP/WebSocket
        style: async
    dependents:
      - component: LaunchAndPackaging
        interaction: Bundles compiled offline static assets into release archives and verifies offline serving
        style: sync
    external_dependencies:
      - name: Evergreen Browser Runtime (HTML5 2D Canvas, Pointer Events, WebSocket)
        kind: other
        purpose: Client-side rendering and local LAN WebSocket communication on desktop and mobile browsers
    entities:
      - name: ViewportCameraState
        identifier: tabSessionId
        attributes: [zoomScale, panOffsetX, panOffsetY, autoFollowEnabled]
        references:
          - entity: MapViewSnapshot
            owned_by: LiveMapTelemetryProjector
            relationship: ViewportCameraState frames and pans over the active MapViewSnapshot
      - name: LocalInputHoldState
        identifier: tabSessionId
        attributes: [activeDirection, conflictingHold, speedPreset, nextCommandSeq, lastHeartbeatMonotonicMs]
        references:
          - entity: ControlLease
            owned_by: OperatorControlCoordinator
            relationship: LocalInputHoldState is only enabled while this tab matches the active ControlLease

  - name: WebControlGateway
    summary: Thin local offline HTTP and WebSocket server serving compiled UI assets and routing validated browser commands and telemetry snapshots on the operator laptop.
    behaviour: >
      Binds configurable host/port defaulting to 0.0.0.0:8080 (supporting 127.0.0.1 laptop-only runs) and prints localhost plus detected LAN IPv4 URLs on startup; serves pre-built static assets with strict CSP default-src 'self' and zero external network fetches; validates versioned /api/v1 and /ws/v1 JSON frames against strict schemas, numeric finiteness, and <= 64 KiB payload caps; forwards session heartbeats and commands to OperatorControlCoordinator; fans out normalized status/pose (>= 5 Hz) and occupancy grid (>= 1 Hz) snapshots from LiveMapTelemetryProjector to up to 5+ concurrent read-only tabs plus 1 controlling tab; redacts all host secrets (robot.psk) from logs and responses; fails fast on invalid bind config, port conflict, or missing asset bundle.
    responsibilities:
      - Serve pre-built offline static frontend bundle with strict CSP headers
      - Accept and validate local LAN HTTP/WebSocket connections and enforce payload size/schema guards
      - Fan out live telemetry snapshots and control-ownership updates to all connected browser tabs
      - Track per-connection session heartbeats and report disconnects to OperatorControlCoordinator
    depends_on:
      - component: OperatorControlCoordinator
        interaction: Delegates Take/Release Control, Stop Mapping/Resume, Switch to Manual/Auto, manual drive heartbeats, manual STOP, and tab heartbeat/disconnect events
        style: sync
      - component: LiveMapTelemetryProjector
        interaction: Pulls and subscribes to normalized OperatorStatusSnapshot and MapViewSnapshot updates for WebSocket fan-out
        style: sync
    dependents:
      - component: WebControlApp
        interaction: Serves static UI bundle and versioned HTTP/WebSocket endpoints to browser clients
        style: async
      - component: LaunchAndPackaging
        interaction: Starts gateway with configured bind host/port and runs offline startup smoke checks
        style: sync
    external_dependencies:
      - name: Local LAN HTTP/WebSocket Server Library (Permissive OSS Python)
        kind: other
        purpose: Serve local offline static files and low-latency WebSocket connections on Ubuntu 26.04 LTS
    entities:
      - name: BrowserClientSession
        identifier: clientSessionId
        attributes: [connectedAtMonotonicMs, lastSessionHeartbeatMonotonicMs, remoteAddress, protocolVersion]
        references:
          - entity: ControlLease
            owned_by: OperatorControlCoordinator
            relationship: At most one BrowserClientSession holds the active ControlLease at any time

  - name: OperatorControlCoordinator
    summary: Pure-Python domain orchestrator owning exclusive single-tab control leases, deadman manual drive leases, active-mapping Stop/Resume handoffs, and fail-fast stationary mode switching.
    behaviour: >
      Serializes all state mutations under a single host lock using injected monotonic clocks; enforces exclusive single-tab ControlLease with monotonic control_epoch so displaced or non-controlling tabs cannot actuate; permits immediate Take Control when No Active Controller, allows multi-tab takeover only when robot is verified stationary, and automatically revokes stale ControlLease after 3.0 s of missed session heartbeats; orchestrates active-mapping Stop Mapping (pausing LaptopMappingRuntime cleanly and respecting saving/faulted phases) and Resume (only when resumable paused session exists); performs fail-fast stationarity pre-checks before delegating Switch to Manual (pausing active mapping first) or Switch to Auto (keeping paused mapping paused) to MotionGateAdapter; validates manual drive seq ordering, finiteness, and SpeedPreset/CommandGate caps (0.15 m/s, 0.60 rad/s); enforces monotonic manual drive-lease expiry (<= 200 ms physical, <= 300 ms simulation) and emits structured ISO 8601 UTC + monotonic audit logs for all safety transitions.
    responsibilities:
      - Own and serialize exclusive single-tab ControlLease acquisition, release, stationary takeover, and 3.0 s stale-tab expiry
      - Own ManualDriveLease lifecycle, sequence-number monotonicity, speed-preset scaling, and host deadman cutoff
      - Orchestrate Stop Mapping / Resume session transitions and fail-fast stationary mode switching across profiles
      - Emit structured local safety-event logs without secrets
    depends_on:
      - component: MotionGateAdapter
        interaction: Queries stationarity/mode/fault state, delegates mode switches, and dispatches clamped manual drive and stop commands
        style: sync
      - component: LaptopMappingRuntime
        interaction: Queries mapping phase/resumability and issues pause (Stop Mapping) and resume commands
        style: sync
    dependents:
      - component: WebControlGateway
        interaction: Receives validated browser control, mode, session, and heartbeat commands
        style: sync
      - component: LiveMapTelemetryProjector
        interaction: Supplies authoritative ControlLease ownership and active coordination inhibit reasons for status projection
        style: sync
    external_dependencies:
      - name: CommandGate (existing amr_bringup pure domain limiter)
        kind: other
        purpose: Enforce hard linear (0.15 m/s), angular (0.60 rad/s), and 60 RPM differential-drive bounds
    entities:
      - name: ControlLease
        identifier: controlEpoch
        attributes: [holderSessionId, acquiredAtMonotonicMs, lastHeartbeatMonotonicMs, expiresAtMonotonicMs, ownershipState]
        references: []
      - name: ManualDriveLease
        identifier: lastAppliedSeq
        attributes: [holderSessionId, controlEpoch, linearMps, angularRadps, speedPreset, expiresAtMonotonicMs, active]
        references:
          - entity: MotionGateState
            owned_by: MotionGateAdapter
            relationship: ManualDriveLease commands are admitted only when MotionGateState is healthy and in manual mode

  - name: LiveMapTelemetryProjector
    summary: Pure-Python read-model projector classifying Known vs. Discovering Map, normalizing map origin and live pose/staleness, and aggregating plain-language inhibit banners.
    behaviour: >
      Derives authoritative MapViewState classification from LaptopMappingRuntime session origin and active phase (Known Map when pre-existing select-map session is stopped/ready/paused; Discovering Map when create-map session OR when autonomous exploration is running/recovering regardless of 20 s checkpoints; No Map Loaded when no grid exists); includes map origin (x, y, yaw) and validates grid dimensions/length so malformed grids are skipped cleanly while retaining the last valid snapshot; normalizes live robot pose and distinguishes poseValid = false strictly from (0, 0); tracks independent poseAgeMs and mapAgeMs monotonic staleness; translates MotionGateAdapter, LaptopMappingRuntime, and OperatorControlCoordinator faults/rejections into concise plain-language inhibit reasons.
    responsibilities:
      - Classify Known Map vs. Discovering Map vs. No Map Loaded deterministically
      - Project and validate occupancy grid snapshots with world-frame origin and monotonic revision numbers
      - Assemble unified OperatorStatusSnapshot (mode, ownership, mapping phase, pose validity, velocity, independent staleness ages, and plain-language inhibits)
    depends_on:
      - component: LaptopMappingRuntime
        interaction: Reads occupancy grid with origin, live robot pose, session origin, and mapping phase snapshots
        style: sync
      - component: MotionGateAdapter
        interaction: Reads current operating mode, measured velocity, stationarity, and hardware/gate fault inhibits
        style: sync
      - component: OperatorControlCoordinator
        interaction: Reads active ControlLease ownership state and latest command rejection reasons
        style: sync
    dependents:
      - component: WebControlGateway
        interaction: Serves normalized OperatorStatusSnapshot and MapViewSnapshot payloads for WebSocket broadcast
        style: sync
    external_dependencies: []
    entities:
      - name: MapViewSnapshot
        identifier: mapRevision
        attributes: [mapId, mapClassification, frameId, width, height, resolution, originX, originY, originYaw, occupancyCells, updatedAtMonotonicMs]
        references:
          - entity: MappingSessionRecord
            owned_by: LaptopMappingRuntime
            relationship: MapViewSnapshot projects the live occupancy grid and classification of one MappingSessionRecord
      - name: OperatorStatusSnapshot
        identifier: snapshotSeq
        attributes: [robotMode, mappingPhase, canResumeMapping, poseX, poseY, poseYaw, poseValid, linearVelocityMps, angularVelocityRadps, controlEpoch, holderSessionId, poseAgeMs, mapAgeMs, activeInhibitCode, activeInhibitMessage]
        references:
          - entity: ControlLease
            owned_by: OperatorControlCoordinator
            relationship: OperatorStatusSnapshot exposes the active ControlLease epoch and holder
          - entity: MotionGateState
            owned_by: MotionGateAdapter
            relationship: OperatorStatusSnapshot mirrors current MotionGateState mode and inhibits
          - entity: MappingSessionRecord
            owned_by: LaptopMappingRuntime
            relationship: OperatorStatusSnapshot reflects current MappingSessionRecord phase and pose validity

  - name: MotionGateAdapter
    summary: Unified motion-gating port abstracting SimulationModeGate (operator.sock) and extended PhysicalMotionGate (supervised manual mode + C3 drive lifecycle).
    behaviour: >
      Presents one uniform interface to OperatorControlCoordinator and LiveMapTelemetryProjector across both simulation and physical host profiles; ensures deterministic safe stationary autonomous startup defaults with zero initial velocity; extends PhysicalMotionGate (physical_robot_adapter.py) to support supervised manual mode and stationary manual <-> autonomous transitions; on physical hardware keeps renewable DRIVE_PERMISSION windows alive while in manual mode, issues zero-velocity DRIVE(0, 0) on normal D-pad release so the controller stays ready without tripping inhibited, enforces <= 200 ms physical drive-lease expiry ahead of the 250 ms ESP32-S3 watchdog, and sends explicit C3 STOP plus permission revocation on manual STOP (Stop Drive), mode exit, control release, disconnect, or hardware fault; blocks manual admission whenever gate or physical telemetry reports inhibited, faulted, or stale sensors.
    responsibilities:
      - Unify mode switching, stationarity reporting, and manual velocity/stop admission across simulation and physical backends
      - Extend PhysicalMotionGate to support supervised manual mode without altering ESP32-S3 C3 wire format or firmware
      - Isolate private C3 UDP transport, robot.psk credentials, and UID-checked operator.sock IPC from upper web layers
    depends_on: []
    dependents:
      - component: OperatorControlCoordinator
        interaction: Receives fail-fast verified mode switches, clamped manual velocity commands, and explicit stop calls
        style: sync
      - component: LiveMapTelemetryProjector
        interaction: Supplies mode, measured velocity, stationarity, and fault/inhibit health
        style: sync
      - component: LaunchAndPackaging
        interaction: Configured with unified safe startup defaults across simulation and physical launches
        style: sync
    external_dependencies:
      - name: SimulationProfile / SimulationModeGate (existing amr_bringup + operator.sock)
        kind: other
        purpose: Simulation wheel-feedback health, 50 ms Gazebo actuator leases, and mode switching
      - name: PhysicalRobotAdapter & ESP32-S3 C3 UDP Link (existing amr_bringup + robot.psk)
        kind: other
        purpose: Authenticated private Wi-Fi UDP telemetry, DRIVE_PERMISSION windows, and DRIVE/STOP frames
    entities:
      - name: MotionGateState
        identifier: gateEpoch
        attributes: [profileKind, mode, modeGeneration, stationary, faultCode, hardwareInhibited, drivePermissionWindowId, lastWheelVelocityRadps]
        references: []

  - name: LaptopMappingRuntime
    summary: Extended brownfield LaptopMappingService exposing map origin in visualization snapshots, clean pause/resume IPC, and continuous passive pose ingestion during manual driving.
    behaviour: >
      Preserves existing MapStore crash-consistent persistence, SessionCoordinator lifecycle (ready, running, recovering, saving, paused, stopped, faulted), ExplorationPlanner, RecoveryController, and CLI-owned create-map/select-map/saved-map CRUD (EX-01); splits passive C1 observation and SLAM/odometry pose ingestion from autonomous ExplorationPlanner velocity proposals so live pose continues updating at >= 5 Hz while autonomous mapping is paused for manual driving; adds explicit origin (x, y, yaw) and sessionOrigin (created vs. selected) metadata to visualization_snapshot() and status_snapshot() on laptop_status.sock / in-process API.
    responsibilities:
      - Own MappingSessionRecord lifecycle, saved map persistence, and session origin tracking
      - Maintain continuous >= 5 Hz pose/map observation ingestion during paused/stopped/manual states without running autonomous exploration
      - Expose grid origin and clean pause/resume operations for OperatorControlCoordinator and LiveMapTelemetryProjector
    depends_on: []
    dependents:
      - component: OperatorControlCoordinator
        interaction: Accepts pause (Stop Mapping) and resume requests and reports phase/resumability
        style: sync
      - component: LiveMapTelemetryProjector
        interaction: Provides visualization_snapshot() (with origin), live pose, sessionOrigin, and mapping phase
        style: sync
      - component: LaunchAndPackaging
        interaction: Launched inside unified simulation and physical host profiles
        style: sync
    external_dependencies:
      - name: MapStore (existing local JSON atomic persistence)
        kind: object-store
        purpose: Crash-consistent versioned occupancy grid and resume-state storage
      - name: slam_toolbox & Nav2 Planner Server (existing ROS 2 LOCALHOST nodes)
        kind: other
        purpose: 2D SLAM occupancy mapping, map->odom TF, and autonomous global path planning
    entities:
      - name: MappingSessionRecord
        identifier: sessionId
        attributes: [mapId, sessionOrigin, phase, lastCommittedVersionId, poseX, poseY, poseYaw, poseValid, faultReason]
        references: []

  - name: LaunchAndPackaging
    summary: Unified ROS 2 simulation and physical launch composition, repository runner integration, and offline release archive allowlist and smoke verification.
    behaviour: >
      Provides the unified session-managed simulation + web control UI launch entry point in amr_bringup replacing standalone Stage 1 mapping.launch.py + teleop_twist_keyboard as the primary simulation workflow (while preserving legacy mapping.launch.py regression tests); wires WebControlGateway into physical_mapping.launch.py and laptop_mapping.launch.py while enforcing ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST; updates .agents/skills/run-amr-project/scripts/run.sh and operator docs; keeps scripts/release_archive.py (_allowed, ROS_COMMANDS, REQUIRED_PAYLOADS) and offline smoke verification synchronized with all gateway modules and pre-built static WebControlApp assets.
    responsibilities:
      - Compose unified simulation and physical launch profiles with configurable web gateway host/port and startup defaults
      - Maintain .agents/skills/run-amr-project/ primary runner alignment
      - Maintain scripts/release_archive.py allowlists and network-isolated offline smoke tests
    depends_on:
      - component: WebControlGateway
        interaction: Launches and configures the local HTTP/WS gateway and runs offline startup smoke checks
        style: sync
      - component: WebControlApp
        interaction: Includes pre-built static frontend bundle assets in release archives and verifies HTTP 200 serving offline
        style: sync
      - component: LaptopMappingRuntime
        interaction: Launches session-managed mapping service within unified simulation and physical topologies
        style: sync
      - component: MotionGateAdapter
        interaction: Configures unified stationary autonomous startup defaults across simulation and physical launches
        style: sync
    dependents: []
    external_dependencies:
      - name: ROS 2 Lyrical Launch & colcon Build System
        kind: other
        purpose: Process composition, package share resolution, and LOCALHOST DDS environment isolation
      - name: scripts/release_archive.py & GitHub Actions amr-release.yml
        kind: other
        purpose: Allowlisted relocatable tarball assembly, SHA-256 verification, and offline CI checks
    entities:
      - name: RuntimeLaunchProfile
        identifier: profileName
        attributes: [bindHost, bindPort, startupMode, initialSessionMode, staticAssetsDir, releaseManifestEntries]
        references: []
```

---

## Component Diagram

```mermaid
flowchart LR
    App["WebControlApp"] -->|"HTTP/WS static + telemetry + commands (async)"| GW["WebControlGateway"]
    GW -->|"ownership, mode, session, drive commands (sync)"| Coord["OperatorControlCoordinator"]
    GW -->|"normalized map + status snapshots (sync)"| Proj["LiveMapTelemetryProjector"]
    Coord -->|"stationarity, mode switch, drive/stop (sync)"| Gate["MotionGateAdapter"]
    Coord -->|"pause/resume & phase query (sync)"| MapRT["LaptopMappingRuntime"]
    Proj -->|"grid + origin + pose + phase (sync)"| MapRT
    Proj -->|"mode, velocity, hardware inhibits (sync)"| Gate
    Proj -->|"ControlLease + rejections (sync)"| Coord
    Pkg["LaunchAndPackaging"] -->|"launch & smoke check (sync)"| GW
    Pkg -->|"bundle offline static assets (sync)"| App
    Pkg -->|"launch mapping service (sync)"| MapRT
    Pkg -->|"configure startup defaults (sync)"| Gate
```
<!-- Text fallback: WebControlApp communicates asynchronously over HTTP/WebSocket with WebControlGateway. WebControlGateway delegates control, mode, session, and drive commands synchronously to OperatorControlCoordinator and reads normalized map and status snapshots from LiveMapTelemetryProjector. OperatorControlCoordinator calls MotionGateAdapter (for stationarity, mode switching, and manual drive/stop) and LaptopMappingRuntime (for pause/resume and session phase). LiveMapTelemetryProjector reads snapshots from LaptopMappingRuntime, MotionGateAdapter, and OperatorControlCoordinator. LaunchAndPackaging composes and packages WebControlGateway, WebControlApp, LaptopMappingRuntime, and MotionGateAdapter. The graph is strictly acyclic. -->

---

## Component Summary

| Component | Purpose | Depends On | Dependents | Entities Owned |
|---|---|---|---|---|
| `WebControlApp` | Single-screen responsive dark-mode browser UI for 2D map viewing and deadman manual driving | `WebControlGateway` | `LaunchAndPackaging` | `ViewportCameraState`, `LocalInputHoldState` |
| `WebControlGateway` | Thin local offline HTTP/WS server serving static assets and routing validated browser frames | `OperatorControlCoordinator`, `LiveMapTelemetryProjector` | `WebControlApp`, `LaunchAndPackaging` | `BrowserClientSession` |
| `OperatorControlCoordinator` | Pure-Python domain owner of exclusive `ControlLease`, `ManualDriveLease`, session Stop/Resume, and stationary mode switching | `MotionGateAdapter`, `LaptopMappingRuntime` | `WebControlGateway`, `LiveMapTelemetryProjector` | `ControlLease`, `ManualDriveLease` |
| `LiveMapTelemetryProjector` | Pure-Python read-model owner of `Known`/`Discovering` classification, grid `origin` projection, staleness, and inhibit messages | `LaptopMappingRuntime`, `MotionGateAdapter`, `OperatorControlCoordinator` | `WebControlGateway` | `MapViewSnapshot`, `OperatorStatusSnapshot` |
| `MotionGateAdapter` | Unified motion-gating port bridging `SimulationModeGate` and extended `PhysicalMotionGate` supervised manual mode | None | `OperatorControlCoordinator`, `LiveMapTelemetryProjector`, `LaunchAndPackaging` | `MotionGateState` |
| `LaptopMappingRuntime` | Extended `LaptopMappingService` exposing map `origin`, `pause`/`resume`, and continuous passive pose ingestion | None | `OperatorControlCoordinator`, `LiveMapTelemetryProjector`, `LaunchAndPackaging` | `MappingSessionRecord` |
| `LaunchAndPackaging` | Unified simulation/physical launch composition, `run-amr-project` runner, and `scripts/release_archive.py` parity | `WebControlGateway`, `WebControlApp`, `LaptopMappingRuntime`, `MotionGateAdapter` | None | `RuntimeLaunchProfile` |

---

## Entity Ownership

| Entity | Owning Component | Identifier | Attributes | References |
|---|---|---|---|---|
| `ViewportCameraState` | `WebControlApp` | `tabSessionId` | `zoomScale`, `panOffsetX`, `panOffsetY`, `autoFollowEnabled` | `MapViewSnapshot` (`LiveMapTelemetryProjector`) |
| `LocalInputHoldState` | `WebControlApp` | `tabSessionId` | `activeDirection`, `conflictingHold`, `speedPreset`, `nextCommandSeq`, `lastHeartbeatMonotonicMs` | `ControlLease` (`OperatorControlCoordinator`) |
| `BrowserClientSession` | `WebControlGateway` | `clientSessionId` | `connectedAtMonotonicMs`, `lastSessionHeartbeatMonotonicMs`, `remoteAddress`, `protocolVersion` | `ControlLease` (`OperatorControlCoordinator`) |
| `ControlLease` | `OperatorControlCoordinator` | `controlEpoch` | `holderSessionId`, `acquiredAtMonotonicMs`, `lastHeartbeatMonotonicMs`, `expiresAtMonotonicMs`, `ownershipState` | None |
| `ManualDriveLease` | `OperatorControlCoordinator` | `lastAppliedSeq` | `holderSessionId`, `controlEpoch`, `linearMps`, `angularRadps`, `speedPreset`, `expiresAtMonotonicMs`, `active` | `MotionGateState` (`MotionGateAdapter`) |
| `MapViewSnapshot` | `LiveMapTelemetryProjector` | `mapRevision` | `mapId`, `mapClassification`, `frameId`, `width`, `height`, `resolution`, `originX`, `originY`, `originYaw`, `occupancyCells`, `updatedAtMonotonicMs` | `MappingSessionRecord` (`LaptopMappingRuntime`) |
| `OperatorStatusSnapshot` | `LiveMapTelemetryProjector` | `snapshotSeq` | `robotMode`, `mappingPhase`, `canResumeMapping`, `poseX`, `poseY`, `poseYaw`, `poseValid`, `linearVelocityMps`, `angularVelocityRadps`, `controlEpoch`, `holderSessionId`, `poseAgeMs`, `mapAgeMs`, `activeInhibitCode`, `activeInhibitMessage` | `ControlLease` (`OperatorControlCoordinator`), `MotionGateState` (`MotionGateAdapter`), `MappingSessionRecord` (`LaptopMappingRuntime`) |
| `MotionGateState` | `MotionGateAdapter` | `gateEpoch` | `profileKind`, `mode`, `modeGeneration`, `stationary`, `faultCode`, `hardwareInhibited`, `drivePermissionWindowId`, `lastWheelVelocityRadps` | None |
| `MappingSessionRecord` | `LaptopMappingRuntime` | `sessionId` | `mapId`, `sessionOrigin`, `phase`, `lastCommittedVersionId`, `poseX`, `poseY`, `poseYaw`, `poseValid`, `faultReason` | None |
| `RuntimeLaunchProfile` | `LaunchAndPackaging` | `profileName` | `bindHost`, `bindPort`, `startupMode`, `initialSessionMode`, `staticAssetsDir`, `releaseManifestEntries` | None |

---

## External Dependencies

| Component | Dependency | Kind | Purpose |
|---|---|---|---|
| `WebControlApp` | Evergreen Browser Runtime (HTML5 2D Canvas, Pointer Events, WebSocket) | `other` | Client-side rendering and local LAN WebSocket communication on desktop and mobile browsers |
| `WebControlGateway` | Local LAN HTTP/WebSocket Server Library (Permissive OSS Python) | `other` | Serve local offline static files and low-latency WebSocket connections on Ubuntu 26.04 LTS |
| `OperatorControlCoordinator` | `CommandGate` (existing `amr_bringup` pure domain limiter) | `other` | Enforce hard linear (`0.15 m/s`), angular (`0.60 rad/s`), and `60 RPM` differential-drive bounds |
| `MotionGateAdapter` | `SimulationProfile` / `SimulationModeGate` (existing `amr_bringup` + `operator.sock`) | `other` | Simulation wheel-feedback health, `50 ms` Gazebo actuator leases, and mode switching |
| `MotionGateAdapter` | `PhysicalRobotAdapter` & ESP32-S3 C3 UDP Link (existing `amr_bringup` + `robot.psk`) | `other` | Authenticated private Wi-Fi UDP telemetry, `DRIVE_PERMISSION` windows, and `DRIVE`/`STOP` frames |
| `LaptopMappingRuntime` | `MapStore` (existing local JSON atomic persistence) | `object-store` | Crash-consistent versioned occupancy grid and resume-state storage |
| `LaptopMappingRuntime` | `slam_toolbox` & Nav2 Planner Server (existing ROS 2 `LOCALHOST` nodes) | `other` | 2D SLAM occupancy mapping, `map -> odom` TF, and autonomous global path planning |
| `LaunchAndPackaging` | ROS 2 Lyrical Launch & `colcon` Build System | `other` | Process composition, package share resolution, and `LOCALHOST` DDS environment isolation |
| `LaunchAndPackaging` | `scripts/release_archive.py` & GitHub Actions `amr-release.yml` | `other` | Allowlisted relocatable tarball assembly, SHA-256 verification, and offline CI checks |

---

## Rationale

| Component | Why It Is a Separate Building Block | Alternatives Rejected (see `decisions.md`) |
|---|---|---|
| `WebControlApp` | Distinct browser JS/TS runtime, visual/accessibility change rate, and client-side input/canvas rendering concerns | Rejected embedding server-rendered templates or forking Vizanti/ROSboard (`ADR-001`, `C-09`) |
| `WebControlGateway` | Thin transport & static-asset boundary isolating HTTP/WS framing, CSP, and payload size guards from pure domain logic | Rejected combining transport + state machine in one monolithic class (`ADR-001`) |
| `OperatorControlCoordinator` | Distinct safety-critical write-side state machine (`ControlLease`, `ManualDriveLease`, fail-fast stationarity) testable deterministically with injected monotonic clocks (`team-practices.md`) | Rejected embedding tab locks inside `LaptopMappingService` or trusting browser-only interlocks (`ADR-001`, `ADR-005`) |
| `LiveMapTelemetryProjector` | Distinct read-side projection (`MapViewSnapshot`, `Known` vs. `Discovering` classification, independent staleness, plain-language inhibits) decoupled from control mutation lock contention | Rejected duplicating `/odom` tracking outside `LaptopMappingRuntime` (`ADR-003`) |
| `MotionGateAdapter` | Isolates differing simulation (`operator.sock`) vs. physical (`PhysicalMotionGate` + C3 `DRIVE_PERMISSION` / `DRIVE(0, 0)` / `STOP`) mechanics behind one uniform port | Rejected firmware redesign or divergent simulation/physical startup semantics (`ADR-002`, `ADR-004`) |
| `LaptopMappingRuntime` | Existing brownfield owner of `MappingSessionRecord`, `MapStore`, and SLAM ingestion; additive extension preserves `EX-01` CLI ownership and `C5` persistence invariants | Rejected freezing pose during manual driving or bypassing `LaptopMappingService` (`ADR-003`) |
| `LaunchAndPackaging` | Distinct lifecycle & release-engineering change rate spanning ROS launch composition, `.agents/skills/run-amr-project/`, and `scripts/release_archive.py` allowlists | Rejected leaving legacy `mapping.launch.py` + `teleop_twist_keyboard` as primary simulation entry point (`FR6.2`, `FR6.4`) |
