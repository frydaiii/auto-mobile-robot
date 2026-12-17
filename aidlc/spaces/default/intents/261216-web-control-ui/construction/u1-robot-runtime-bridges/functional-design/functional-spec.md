# Functional Specification — `u1-robot-runtime-bridges`

## Scope & Upstream Story Alignment

Derived from `requirements.md`, `stories.md` (`US1.2`, `US1.3`, `US2.1`, `US2.2`, `US2.3`, `US4.1`, `US4.2`, `US5.1`), `unit-of-work.md`, `components.md`, `contract-summary.md` (`C-IPC-01`, `C-IPC-02`, `C-RUN-01`), and `decisions.md` (`ADR-002` superseded by `C-IPC-02` Q2 A, `ADR-003`, `ADR-004`).

`u1-robot-runtime-bridges` extends the existing brownfield `amr_bringup` runtime nodes (`LaptopMappingService`, `SimulationProfile` / `SimulationModeGate`, and `PhysicalRuntime` / `PhysicalMotionGate`) with dual-compatible (legacy CLI + normalized `C-IPC-01`/`C-IPC-02`) local IPC contracts so `u2-web-control-gateway` can observe map/pose/status and mediate safe mode switching and deadman manual driving across both simulation and physical profiles without breaking any existing brownfield CLI or regression test.

### Wire-Schema Reconciliation Notes (`C-IPC-01` & `C-IPC-02`)

- **`C-IPC-01` Dual-Envelope Support**: `laptop_status.sock` and `laptop_operator.sock` accept BOTH legacy C7 1.1 requests (`{"requestId", "command": ...}`) returning the exact C7 1.1 envelope (`{"requestId", "disposition", "reason", "status": {...}}` with additive fields) AND normalized `C-IPC-01` requests (`{"op": "status"}`, `{"op": "pause"}`, `{"op": "resume"}`) returning top-level `{"ok": true, "sessionId", "mapId", "sessionOrigin", "phase", "canResume", "mapRevision", "mapMonotonicNs", "pose", "poseValid", "poseMonotonicNs", "faultReason"}` on `status` and `{"ok": bool, "phase": str, "reason": str|null}` on `pause`/`resume`. The `phase` enum explicitly includes `completed` alongside `none`, `ready`, `running`, `recovering`, `saving`, `paused`, `stopped`, and `faulted`.
- **`C-IPC-02` Dual-Key Support & UUID `gateEpoch`**: Both `operator.sock` (simulation) and `physical_operator.sock` (physical) emit `state` with `ok: true` plus BOTH legacy snake_case fields (`gate_epoch`, `generation`, `mode`, `state`, `fault`, `pending`, `receiver_bound`, `health`, `health_causes`, `linear_velocity_mps`, `angular_velocity_radps`, `stationary`, `transition_state`, `hardware_inhibited`, `fault_reason`) AND normalized `C-IPC-02` camelCase fields (`profile`, `gateEpoch`, `modeGeneration`, `transitionState`, `linearVelocityMps`, `angularVelocityRadps`, `hardwareInhibited`, `faultReason`). `gateEpoch` is an opaque UUID `string` matching brownfield `SimulationModeGate.epoch` (superseding the `integer` typo in `contract-summary.md`). `init_autonomous` returns `{"ok": bool, "mode": str, "reason": str|null}`; `stop` returns `{"ok": true, "accepted": true, "stopped": true, "reason": null}` (preserving both legacy `accepted` and `C-IPC-02` `ok`/`stopped`/`reason`).

---

## Workflows (Source of Truth)

### WF-1: Passive Live Pose, Freshness Timestamps & Non-Mutating Status Polling (`US2.1`, `US2.3`, `US4.1`)

1. On every `LaptopMappingService.step_once()` tick (20 Hz):
   - Poll ROS `RosSlamBridge` (when attached), return provider, operator/status/map IPC sockets, and `SessionCoordinator.tick()`.
   - Run `_step_passive_pose_observation()` independently of whether autonomous exploration is `running`, enforcing strict precedence (`BR1.6`):
     1. **Unlocalized / No-Map Precedence**: If `sess.mapId == 'none'` OR `not self._coordinator.pose_valid` (e.g., freshly loaded saved map awaiting localization recovery or invalidated pose), force `pose = None` and `poseValid = False` (never substituting `(0.0, 0.0)` and never overriding with stale ROS TF).
     2. **Fresh ROS TF + `/odom` Precedence**: Otherwise, if `RosSlamBridge` is attached, check monotonic receipt timestamps (`_last_odom_ns`, `_last_map_tf_ns`) against the `500 ms` freshness TTL (`POSE_FRESH_TTL_NS = 500_000_000`). Only when BOTH `/odom` and `map -> odom` TF are fresh, compute `(px, py, pyaw)` without waiting for `/map`, set `poseValid = True`, and advance `poseMonotonicNs` ONLY to `max(_last_odom_ns, _last_map_tf_ns)` when a newer sample arrived (never stamping idle 20 Hz tick times).
     3. **Fresh C1 Odometry Fallback**: Otherwise (no fresh ROS TF bridge), if C1 `wheel_feedback` and `imu` streams are fresh and a valid pose exists on the active session, advance `OdometryPoseTracker` ONLY when `wheel_sample.sequence > self._last_wheel_seq` and set `poseMonotonicNs = wheel_sample.capture_ns`.
     4. **Stale/Missing Handling**: When no new observation arrives, leave `poseMonotonicNs` unchanged so downstream `poseAgeMs` grows accurately (`AC2.5.3`).
   - Strictly prohibit calling `ingest_lidar_scan()` or mutating occupancy cells whenever `phase != 'running'`, guaranteeing a paused `Known Map` stays intact during manual driving.
2. On `laptop_status.sock`:
   - Enforce `0700` dir + `SO_PEERCRED` UID (`BR1.2`).
   - Accept both C7 1.1 `{"requestId", "command": "status"}` (returning the exact C7 1.1 envelope with additive fields inside `status`) and `C-IPC-01` `{"op": "status"}` (returning top-level `ok: true` + all status fields, `< 1 KiB`).
   - `visualization_snapshot()` is also updated to include `origin: {"x": ..., "y": ..., "yaw": ...}`, project the passive live pose and `poseValidity`, and handle `mapId == 'none'` safely (`hasMap: false`, `occupancy: []`, `pose: null`, `poseValidity: false`) without raising `ValueError` (`BR1.4`, `BR1.5`).

### WF-2: Buffered Non-Blocking Streamed Map Snapshot Over `laptop_map.sock` (`US2.1`, `US2.2`)

1. `OccupancyGrid` keeps its backward-compatible 2-tuple `origin: tuple[float, float]` and adds an optional `origin_yaw: float = 0.0` field; `ros_occupancy_grid_to_model()` extracts `origin_yaw` from `msg.info.origin.orientation` quaternion (`atan2(...)`). Persisted `MapStore` 2-tuple origins default cleanly to `origin_yaw = 0.0`.
2. Whenever `create-map`, `select-map`, `apply_observation`, `ingest_lidar_scan`, or `ingest_ros_map` initializes or modifies occupancy cells, `LaptopMappingService` increments monotonic `mapRevision` and updates `mapMonotonicNs = now`.
3. `laptop_map.sock` (`AF_UNIX` `SOCK_STREAM`, owner-only `0700`, `SO_PEERCRED` UID-checked) uses **per-peer incremental non-blocking read/write buffers** (bounded to `<= 4` concurrent peers, `<= 4 KiB` request limit, `<= 8 MiB` response limit, `1.0 s` per-peer deadline) polled on every `step_once()` so large frames spanning multiple `SO_SNDBUF` writes drain cleanly without blocking the 20 Hz loop (`BR1.5`):
   - Request format: `[uint32_be length][utf8_json]`.
   - If `op != 'map_snapshot'`, queue `{"ok": false, "hasMap": false, "mapRevision": 0, "error": "unsupported op"}`.
   - If `mapId == 'none'`, queue `{"ok": true, "hasMap": false, "mapRevision": 0}` (`BR1.4`).
   - If `knownRevision == mapRevision` and `mapRevision > 0`, queue `{"ok": true, "hasMap": true, "unchanged": true, "mapRevision": mapRevision}`.
   - Otherwise validate grid (`width >= 1`, `height >= 1`, `resolution > 0`, `len(cells) == width * height`, cells in `{-1, 0, 100}`), pack signed `int8` bytes, compress with `zlib` (level 1), Base64-encode as `occupancyZlibBase64`, attach `origin: {"x": ox, "y": oy, "yaw": origin_yaw}`, verify length `<= 8 MiB`, and queue `[uint32_be length][json_bytes]`.
4. `send_result()` on `SOCK_SEQPACKET` catches `OSError(errno.EMSGSIZE)` cleanly without crashing `step_once()` (`BR1.4`).

### WF-3: Active Mapping Pause (`Stop Mapping`) & `Resume` (`US4.1`)

1. `laptop_operator.sock` accepts both C7 1.1 `{"requestId", "command": "pause"|"resume"}` and normalized `C-IPC-01` `{"op": "pause"|"resume"}` (internally assigning a synthetic `requestId` for `C-IPC-01` calls and translating `CommandAcknowledgement` to `{"ok": bool, "phase": str, "reason": str|null}`).
2. **All-phase `pause` semantics (`BR1.7`)**:
   - `mapId == 'none'`: reject (`no map selected`).
   - `running`, `recovering`, or `ready`: revoke autonomous motion, freeze terminal capture, transition to `saving`, acknowledge `accepted` (`saving`), and flush durable commit on `tick()` to `paused` (or `faulted` on store error). (Retaining `ready -> saving -> paused` keeps existing C7 CLI tests passing.)
   - `paused` or `saving`: idempotent `accepted` returning current phase without corrupting any pending terminal capture.
   - `stopped` or `completed`: `accepted` no-op preserving current phase cleanly.
   - `faulted`: if a retained failed pending save exists, preserve existing C7 retry behavior; otherwise reject cleanly with current `faultReason`.
3. **`resume` semantics (`BR1.7`)**:
   - Preserve existing `SessionCoordinator._cmd_start_or_resume()` C7 1.1 behavior in full (permitting CLI recovery from `paused`, `faulted`, and `resumeRequired` when inputs are fresh and no pending save is unresolved).
   - Expose `canResume = (mapId != 'none' and phase == 'paused' and faultReason is None and not has_pending_save)` on `status_snapshot()` so `U2` and `U3` strictly gate the web UI `Resume` button to cleanly paused sessions (`AC4.1.4`).

### WF-4: Unified Stationary Mode Switching, Startup & Inhibit Truth Table (`US1.2`, `US1.3`, `US4.2`)

1. **Startup initialization & pre-sensor grace (`BR2.1`, `BR3.3`)**:
   - `SimulationProfile` declares parameter `startup_mode` defaulting to `'manual'` (preserving all existing simulation tests). When launched with `startup_mode='autonomous'` (unified launch) or when `{"op": "init_autonomous"}` is called:
     - Defer `SimulationModeGate`'s missing-sensor auto-inhibit until first fresh required observations arrive (`_ever_ready`), preventing spurious startup faults while Gazebo initializes.
     - Clear ONLY the benign initial `'gate restart'` latch once stationary (never clearing any subsequent real fault) and set `mode = 'autonomous'`, `state = 'stopped'`, output `(0.0, 0.0)`.
   - `PhysicalMotionGate` starts in `mode = 'autonomous'`, `state = 'stopped'`, output `(0.0, 0.0)`. Its inherited initial `'gate restart'` latch remains visible to legacy tests until cleared by `init_autonomous`, `SessionCoordinator` explicit start/resume, or stationary `mode('manual')` when healthy (`adapter.connected`, `controller_fault == ''`, `required_fresh(now)`).
2. **`hardwareInhibited` & `faultReason` truth table (`BR2.2`, `BR3.3`)**:
   - **Simulation (`operator.sock`)**:
     - `hardwareInhibited = True` if `(not receiver_bound)` OR `(gate.fault is not None)` OR `(any required stream status != 'fresh')` OR `(limiter.require_bumpers and not limiter._bumpers_clear(now_sec))`.
     - `faultReason`: first non-empty cause in order: `gate.fault.cause` -> `'simulator receiver disconnected'` -> `'bumper inhibited'` -> `'required input unavailable: <streams>'` -> `None`.
   - **Physical (`physical_operator.sock`)**:
     - `hardwareInhibited = True` if `(not adapter.connected)` OR `(gate.fault is not None and not benign_startup_latch)` OR `(any required stream status != 'fresh')` OR `(bool(adapter.controller_fault) and not adapter.waiting_for_permission)`.
     - `faultReason`: first non-empty cause in order: `gate.fault.cause` (when active) -> `adapter.controller_fault` -> `'controller disconnected'` -> `'required input unavailable: <streams>'` -> `None`.
3. **Body velocity & stationarity (`BR2.2`, `BR3.1`)**:
   - Computed from fresh `wheel_feedback` using configured `(wheel_radius=0.0325, wheel_separation=0.220)`: `linearVelocityMps = 0.5 * r * (wl + wr)`, `angularVelocityRadps = r * (wr - wl) / sep`; both are `null` when `wheel_feedback` is not fresh.
   - `stationary = (wheel_feedback.status == 'fresh' and max(|wl|, |wr|) <= STATIONARY_RAD_S)`.
4. **Two-phase stationary mode switch (`{"op": "mode", "mode": "manual"|"autonomous"}`)**:
   - Reject (`accepted: false`) if target mode invalid, already `transitioning`, `hardwareInhibited`, or (on physical) `adapter.waiting_for_permission`.
   - If already in target mode and not `switch_failed`, return `accepted: true` (`transitionState: 'idle'`).
   - Otherwise stop/revoke active output (issuing C3 `STOP` on physical if authorized), clear benign initial `'gate restart'` latch if transitioning into `manual` while healthy, and enter `transitioning` until fresh stationary `wheel_feedback` confirms `confirm_stationary(sample)` (polled in `SimulationProfile._consume_sample()` and `PhysicalRuntime.poll()`), flipping mode, incrementing `generation`, and setting `state = 'stopped'` (`transitionState = 'idle'`). Timeout after `2.0 s` sets `state = 'switch_failed'` (`transitionState = 'faulted'`).
5. **Explicit stationary manual-inhibit recovery (`{"op": "clear_inhibit"}` on physical) (`BR3.4`)**:
   - Never auto-clears silently. When explicitly invoked by operator while `adapter.connected`, `controller_fault != CONTROLLER_OUTPUT_FAULT`, `required_fresh(now)`, and fresh `wheel_feedback` is stationary, clears `_fault`/`_pending`, increments `generation`, and returns to `state = 'stopped'` (`ok: true, recovered: true`).
6. **`PhysicalRuntime` lifecycle (`BR3.1`)**:
   - Accepts `(adapter, service, *, runtime_dir=None, clock=monotonic_ns, wheel_radius=0.0325, wheel_separation=0.220)`, binds `physical_operator.sock` inside validated `0700` `runtime_dir` (defaulting to `service._runtime_dir`), polls `physical_operator.sock` and calls `gate.confirm_stationary()` on every fresh `wheel_feedback` in `poll()`, and closes/unlinks `physical_operator.sock` in `destroy_node()`.

### WF-5: Supervised Manual Driving & Deadman Stop (`US4.2`, `US5.1`)

1. **Simulation `operator.sock` (`drive` / `stop`) (`BR2.3`)**:
   - Legacy `{"op": "drive", "command": {...}}` preserves exact `{"accepted": bool}` response.
   - Normalized `C-IPC-02` `{"op": "drive", "seq", "linearMps", "angularRadps", "leaseDurationMs", ["gateEpoch", "modeGeneration"]}` checks `receiver_bound`, `mode == 'manual'`, `not hardwareInhibited`, optional `(gateEpoch, modeGeneration)` match if supplied, strictly increasing `seq`, `leaseDurationMs` in `[50, 300]`, and finite velocities; clamps via `CommandGate`, feeds `SimulationModeGate.admit()`, and returns `{"ok": true, "accepted": true, "clampedLinearMps": v, "clampedAngularRadps": w, "reason": null}`.
   - `{"op": "stop"}` immediately zeroes output, stops/revokes active lease, and returns `{"ok": true, "accepted": true, "stopped": true, "reason": null}`.
2. **Physical `physical_operator.sock` (`drive` / `stop`) (`BR3.5`, `BR3.6`)**:
   - `PhysicalMotionGate` owns an internal `CommandGate(require_bumpers=False)` (assembled 2WD physical robot has no physical bumpers).
   - `PhysicalMotionGate.advance(now)` runs `_check_inputs(now)` in ALL modes (`autonomous`, `manual`, and `transitioning`); any link loss, stale sensor, or `controller_fault` (excluding `waiting_for_permission` RTT) inhibits the gate and issues C3 `STOP`.
   - On valid manual `drive` (`mode == 'manual'`, not inhibited/faulted, connected, fresh sensors, strictly increasing `seq`, `leaseDurationMs` in `[50, 300]`, finite velocities):
     - Clamp `(linearMps, angularRadps)` through `CommandGate(require_bumpers=False)` BEFORE C3 packing.
     - **Zero-velocity shortcut**: If clamped `linear == 0.0 and angular == 0.0`, call `stop()` (explicit C3 `STOP` -> `DriveState::stopped`, `Fault::none`) and return `{"ok": true, "accepted": true, "clampedLinearMps": 0.0, "clampedAngularRadps": 0.0, "reason": null}` without sending C3 `DRIVE(0, 0)`.
     - **Non-zero manual drive**:
       - Set `localExpiryNs = min(now + leaseDurationMs * 1_000_000, now + 180_000_000)`.
       - If no manual C3 authority is currently active, mint a fresh monotonic `authorization_id = f'manual-{self.generation}-{self._manual_auth_counter}'` with `session_id = active_map_session_id or 'manual-operator'`, call `adapter.request_authority(...)` (`DRIVE_PERMISSION`), enter `ManualWaitingPermission`, and return `{"ok": true, "accepted": true, "clampedLinearMps": v, "clampedAngularRadps": w, "reason": "waiting_for_permission"}`.
       - Once C3 permission window is granted (`_window != ZERO_ID`), transmit C3 `DRIVE` passing `valid_until_ns = now + DRIVE_NS` (`250 ms` full firmware margin, independent of `leaseDurationMs`) so `localExpiryNs <= 180 ms` ALWAYS leaves `>= 70 ms` UDP delivery margin ahead of the `250 ms` ESP32-S3 watchdog (`controller.hpp:92,107-108`), and renew window via `adapter.maintain_authority(now)`.
   - **Cleanup & expiry**: When `localExpiryNs` elapses in EITHER `ManualWaitingPermission` OR `ManualForwarding`, OR `{"op": "stop"}` arrives, OR permission retries exhaust, OR mode exits, OR fault occurs: zero velocity immediately, call `adapter.revoke()` (explicit C3 `STOP` -> `DriveState::stopped`, `Fault::none`), clear `localExpiryNs`, and retire the manual `authorization_id` so the next press mints a fresh ID (`controller.hpp:66`).

---

## State Machines (Source of Truth)

### Physical Supervised Manual Lease Lifecycle

```mermaid
stateDiagram-v2
    [*] --> AutonomousStopped: startup (BR3.3)
    AutonomousStopped --> TransitioningToManual: mode(manual) + healthy (BR3.4)
    TransitioningToManual --> ManualIdle: confirm_stationary() (BR3.4)
    TransitioningToManual --> SwitchFailed: 2.0s timeout (BR3.4)
    TransitioningToManual --> Inhibited: sensor stale / link lost / fault (BR3.5)
    SwitchFailed --> TransitioningToManual: retry mode(manual)
    SwitchFailed --> TransitioningToAuto: retry mode(autonomous)
    SwitchFailed --> Inhibited: sensor stale / link lost / fault (BR3.5)
    ManualIdle --> ManualWaitingPermission: non-zero drive() mints fresh auth_id + arms <=180ms localExpiryNs (BR3.6)
    ManualWaitingPermission --> ManualForwarding: C3 ACK window granted + DRIVE(250ms) (BR3.6)
    ManualWaitingPermission --> ManualIdle: stop() / drive(0,0) / <=180ms localExpiryNs -> C3 STOP (BR3.6)
    ManualWaitingPermission --> Inhibited: permission retry exhausted / sensor stale / link lost / fault -> C3 STOP (BR3.5)
    ManualForwarding --> ManualIdle: stop() / drive(0,0) / <=180ms localExpiryNs -> C3 STOP (BR3.6)
    ManualIdle --> TransitioningToAuto: mode(autonomous) (BR3.4)
    ManualForwarding --> TransitioningToAuto: mode(autonomous) -> C3 STOP (BR3.4)
    TransitioningToAuto --> AutonomousStopped: confirm_stationary() (BR3.4)
    TransitioningToAuto --> SwitchFailed: 2.0s timeout (BR3.4)
    TransitioningToAuto --> Inhibited: sensor stale / link lost / fault (BR3.5)
    ManualIdle --> Inhibited: sensor stale / link lost / fault (BR3.5)
    ManualForwarding --> Inhibited: sensor stale / link lost / fault -> C3 STOP (BR3.5)
    Inhibited --> ManualIdle: explicit clear_inhibit + healthy + stationary in manual (BR3.4)
    Inhibited --> AutonomousStopped: explicit clear_inhibit / resume + healthy + stationary in autonomous (BR3.4)
```
<!-- Text fallback: PhysicalMotionGate starts in AutonomousStopped. Requesting manual enters TransitioningToManual and moves to ManualIdle once wheel feedback confirms stationarity (or SwitchFailed on 2.0 s timeout, or Inhibited on sensor/link/controller fault). In ManualIdle, a non-zero manual drive mints a fresh authorization_id, arms <= 180 ms localExpiryNs, and enters ManualWaitingPermission; once the C3 window ACK arrives, it enters ManualForwarding (sending DRIVE with full 250 ms valid_until). Explicit stop, zero-velocity drive(0, 0), or <= 180 ms localExpiryNs from either ManualWaitingPermission or ManualForwarding sends explicit C3 STOP and returns cleanly to ManualIdle (ESP32-S3 DriveState::stopped, Fault::none). Mode switch back to autonomous enters TransitioningToAuto and moves to AutonomousStopped on confirm_stationary() (or SwitchFailed on 2.0 s timeout, or Inhibited on fault). Any sensor staleness, link loss, permission exhaustion, or controller fault transitions to Inhibited with C3 STOP. Explicit clear_inhibit (when connected, healthy, no motor output fault, and stationary) recovers cleanly out of Inhibited back to ManualIdle or AutonomousStopped without auto-clearing silently. -->

---

## Derived Views

### Entity-Relationship Diagram (Derived from `entities.md`)

```mermaid
erDiagram
    MappingSessionRecord ||--o| StreamedMapSnapshot : "projects (mapRevision > 0)"
    MotionGateState ||--o| PhysicalManualLease : "owns in physical manual mode"
```
<!-- Text fallback: Each MappingSessionRecord projects zero or one current StreamedMapSnapshot (present when mapRevision > 0). Each MotionGateState owns zero or one active PhysicalManualLease when running on the physical profile in supervised manual mode. -->

### Rules Coverage Summary (Derived from `rules.md`)

- **Mapping Runtime (`BR1.1`–`BR1.7`)**: Deterministic startup on C7 1.1 + `C-IPC-01` (`BR1.1`), `0700`/`SO_PEERCRED` auth (`BR1.2`), immutable `sessionOrigin` (`BR1.3`), safe `No Map Loaded` (`laptop_map.sock` & `visualization_snapshot()`) & `EMSGSIZE` protection (`BR1.4`), buffered non-blocking `laptop_map.sock` `SOCK_STREAM` + `OccupancyGrid.origin_yaw` + `zlib` `int8` cells (`BR1.5`), strict pose-validity precedence + monotonic source-event `poseMonotonicNs` + non-mutating `>= 5 Hz` pose (`BR1.6`), and dual C7 1.1/`C-IPC-01` `pause`/`resume` preserving CLI fault recovery + `canResume` (`BR1.7`).
- **Simulation Motion Gate (`BR2.1`–`BR2.3`)**: Safe `startup_mode='autonomous'` with pre-sensor `_ever_ready` grace & `init_autonomous` (`BR2.1`), dual legacy/`C-IPC-02` `operator.sock` `state` + `hardwareInhibited` truth table + stationary mode switch (`BR2.2`), and dual legacy/`C-IPC-02` manual drive + `CommandGate` clamp + `stop` (`BR2.3`).
- **Physical Motion Gate (`BR3.1`–`BR3.6`)**: `PhysicalRuntime` `physical_operator.sock` + injectable clock + wheel geometry + `confirm_stationary()` + `destroy_node()` cleanup (`BR3.1`), strict `robot.psk`/C3 isolation (`BR3.2`), safe stationary `autonomous` startup & physical `hardwareInhibited` truth table (`BR3.3`), stationary `autonomous <-> manual` switching + explicit stationary `clear_inhibit` recovery (`BR3.4`), continuous `_check_inputs()` fail-closed supervision across manual & transitioning states (`BR3.5`), and physical `CommandGate` (`require_bumpers=False`) + `250 ms` C3 `DRIVE` + `<= 180 ms` local lease-expiry C3 `STOP` (wait & drive) + `drive(0, 0)` -> `STOP` + fresh monotonic `authorization_id` (`BR3.6`).
