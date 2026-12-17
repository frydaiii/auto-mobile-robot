# Business Rules — `u1-robot-runtime-bridges`

## Machine-Readable Business Rules

```yaml
rules:
  - id: BR1.1
    statement: "LaptopMappingService startup reports deterministic No Map Loaded status on both C7 1.1 and C-IPC-01 status queries."
    category: policy
    applies_to: MappingSessionRecord
    trigger: "LaptopMappingService initialized before create-map or select-map"
    logic: "IF no mapping session has been created or selected THEN status reports sessionId='none', mapId='none', sessionOrigin='none', phase='stopped', canResume=false, mapRevision=0, mapMonotonicNs=0, pose=null, poseValid=false, poseMonotonicNs=0; laptop_status.sock accepts both C7 1.1 {requestId, command:'status'} and C-IPC-01 {op:'status'} (returning ok:true plus top-level status fields)."
    violation: "Fail startup test or return malformed status envelope."
    source: FR6.2

  - id: BR1.2
    statement: "All mapping runtime IPC sockets enforce owner-only 0700 runtime directory permissions and Linux SO_PEERCRED UID matching."
    category: authorization
    applies_to: MappingSessionRecord
    trigger: "Peer connects to laptop_status.sock, laptop_operator.sock, or laptop_map.sock"
    logic: "IF runtime_dir is not absolute, symlink-free, owned by current UID with mode 0700 THEN refuse startup; IF connecting peer SO_PEERCRED uid != os.getuid() THEN reject with unauthorized error and close connection immediately."
    violation: "Refuse startup (ProfileConfigError) or drop unauthorized peer connection."
    source: NFR3

  - id: BR1.3
    statement: "SessionOrigin distinguishes created vs. selected maps immutably across periodic 20-second checkpoints and resume cycles."
    category: calculation
    applies_to: MappingSessionRecord
    trigger: "create-map, select-map, checkpoint commit, pause, or resume completes"
    logic: "IF session started via create-map THEN sessionOrigin='created' even after periodic checkpoints populate lastCommittedVersionId; IF session started via select-map THEN sessionOrigin='selected' across ready, running, recovering, paused, stopped, and completed phases; IF no session THEN sessionOrigin='none'."
    violation: "Misclassification of Known Map vs. Discovering Map by downstream projector."
    source: FR1.1

  - id: BR1.4
    statement: "No Map Loaded, visualization_snapshot(), and oversized/malformed IPC responses fail safely without crashing the service loop."
    category: validation
    applies_to: StreamedMapSnapshot
    trigger: "map_snapshot requested on laptop_map.sock, visualization_snapshot() called, or send_result writes to SOCK_SEQPACKET"
    logic: "IF mapId == 'none' THEN laptop_map.sock returns {ok:true, hasMap:false, mapRevision:0} and visualization_snapshot() returns {hasMap:false, mapId:'none', frameId:'map', width:0, height:0, resolution:0.0, origin:{x:0.0,y:0.0,yaw:0.0}, occupancy:[], pose:null, poseValidity:false} without raising ValueError; IF laptop_map.sock request exceeds 4 KiB or JSON is invalid THEN return structured error and close stream; IF SOCK_SEQPACKET send raises EMSGSIZE THEN catch cleanly and drop/return error without terminating step_once()."
    violation: "Service crash or unhandled ValueError / OSError(EMSGSIZE) in main tick loop."
    source: FR1.1

  - id: BR1.5
    statement: "StreamedMapSnapshot serves validated occupancy grids with world-frame origin (x, y, yaw) and monotonic mapRevision over buffered non-blocking AF_UNIX SOCK_STREAM."
    category: calculation
    applies_to: StreamedMapSnapshot
    trigger: "Occupancy grid created, restored, or updated, or client queries laptop_map.sock"
    logic: "OccupancyGrid preserves 2-tuple origin=(x, y) and adds optional origin_yaw: float = 0.0 (populated from ROS msg.info.origin.orientation); WHEN occupancy grid changes THEN increment mapRevision monotonically and update mapMonotonicNs; WHEN laptop_map.sock receives {op:'map_snapshot', knownRevision} over non-blocking incremental per-peer read/write buffers (1.0 s peer deadline) THEN IF knownRevision == mapRevision and mapRevision > 0 return {ok:true, hasMap:true, unchanged:true, mapRevision} ELSE validate cells in {-1,0,100} and len == width*height, encode int8 bytes via zlib level 1 + Base64 with origin {x, y, yaw}, and write uint32_be length-prefixed JSON <= 8 MiB (also exposing origin:{x,y,yaw} on visualization_snapshot())."
    violation: "Reject corrupt grid frame or cap error without sending malformed bytes or blocking step_once()."
    source: FR1.2

  - id: BR1.6
    statement: "Live pose streams independently of /map at >= 5 Hz with monotonic source-event freshness timestamps during paused/manual/stopped phases without mutating a paused map."
    category: policy
    applies_to: MappingSessionRecord
    trigger: "step_once() executes with fresh ROS TF+/odom or C1 wheel/IMU observations"
    logic: "PRECEDENCE: (1) IF mapId == 'none' OR coordinator pose_valid is false (e.g., freshly loaded saved map awaiting localization recovery) THEN force pose=null and poseValid=false; (2) ELSE IF RosSlamBridge is attached AND both /odom and map->odom TF were received within 500 ms TTL THEN project (px, py, pyaw) with poseValid=true and set poseMonotonicNs ONLY to the latest new /odom or /tf receipt timestamp; (3) ELSE IF C1 wheel_feedback and imu are fresh AND a valid pose exists THEN advance OdometryPoseTracker on new wheel_feedback sequences ONLY and set poseMonotonicNs to that sample timestamp; (4) ELSE retain last poseMonotonicNs (so staleness grows) and set poseValid=false if unlocalized. NEVER call ingest_lidar_scan() or mutate occupancy cells when phase != 'running'."
    violation: "Frozen pose during manual driving, fake 0 ms staleness when sensors stall, silent map corruption while paused, or false (0, 0) localization."
    source: FR1.3

  - id: BR1.7
    statement: "Pause and resume operations on laptop_operator.sock preserve C7 1.1 CLI fault-recovery semantics, support normalized C-IPC-01 payloads, handle all phases explicitly, and expose authoritative canResume."
    category: policy
    applies_to: MappingSessionRecord
    trigger: "pause or resume command arrives on laptop_operator.sock (C7 1.1 or C-IPC-01 {op:'pause'|'resume'}), or status_snapshot() is read"
    logic: "For pause: IF mapId == 'none' reject ('no map selected'); IF phase in ('running','recovering','ready') freeze capture and enter 'saving' -> flush to 'paused' (or 'faulted' on store error); IF phase in ('paused','saving','stopped','completed') return accepted cleanly without corrupting pending save; IF phase == 'faulted' preserve existing C7 pending-save retry or reject if unrecoverable. For resume: preserve existing SessionCoordinator._cmd_start_or_resume() C7 1.1 behavior (permitting recovery from 'paused', 'faulted', and resumeRequired states when inputs are fresh and no pending save is unresolved). For status: canResume is true IF AND ONLY IF mapId != 'none' AND phase == 'paused' AND faultReason is null AND no pending save is unresolved."
    violation: "Reject invalid transition with C7 1.1 disposition='rejected' (or C-IPC-01 ok:false, reason) without breaking CLI fault recovery."
    source: FR3.1

  - id: BR2.1
    statement: "SimulationProfile supports safe stationary autonomous startup initialization without spurious pre-sensor inhibits while preserving legacy SimulationModeGate defaults."
    category: policy
    applies_to: MotionGateState
    trigger: "SimulationProfile starts with startup_mode='autonomous' (or receives explicit init_autonomous)"
    logic: "Default SimulationProfile parameter startup_mode='manual' preserves legacy tests. WHEN startup_mode == 'autonomous' (or op=='init_autonomous' arrives) THEN defer sensor-missing auto-inhibit until first fresh required observations arrive (_ever_ready), clear ONLY the benign initial 'gate restart' fault latch once stationary (never auto-clearing any subsequent real fault), and enter mode='autonomous', state='stopped' with zero output. Return {ok:true, mode:'autonomous', reason:null} on init_autonomous success or {ok:false, mode, reason} if real fault/moving."
    violation: "Robot begins moving unexpectedly, spuriously faults before Gazebo publishes first samples, or clears a real safety fault."
    source: FR6.2

  - id: BR2.2
    statement: "Simulation operator.sock exposes additive C-IPC-02 and legacy state fields with an explicit hardwareInhibited truth table and two-phase stationary mode switching."
    category: constraint
    applies_to: MotionGateState
    trigger: "state or mode operation received on simulation operator.sock"
    logic: "On state, preserve all existing SimulationProfile keys AND emit ok:true, profile:'simulation', gateEpoch (string UUID), modeGeneration, transitionState ('idle'|'transitioning'|'faulted'), linearVelocityMps, angularVelocityRadps, stationary, hardwareInhibited, faultReason (plus snake_case mirrors). hardwareInhibited is true IFF (not receiver_bound) OR (gate.fault is not None) OR (any required observation status != 'fresh') OR (CommandGate bumper pressed/stale when require_bumpers=True). On mode(target), reject if invalid, already transitioning, or hardwareInhibited; else stop output and enter transitioning until fresh stationary wheel_feedback confirms confirm_stationary(). Return legacy {accepted:bool} for bare requests or {ok:true, accepted, transitionState, reason} when protocol=='c-ipc-02'."
    violation: "Return accepted=false (or transitionState='faulted' on 2.0 s timeout) while keeping safe stopped/prior mode."
    source: FR3.2

  - id: BR2.3
    statement: "Simulation manual drive admission supports both legacy and C-IPC-02 flat payloads with CommandGate clamping, fencing, and immediate stop revocation."
    category: validation
    applies_to: MotionGateState
    trigger: "drive or stop operation received on simulation operator.sock"
    logic: "For legacy {op:'drive', command:{...}}: preserve exact {accepted:bool} behavior. For C-IPC-02 {op:'drive', seq, linearMps, angularRadps, leaseDurationMs, [gateEpoch, modeGeneration]}: require receiver_bound, mode=='manual', not hardwareInhibited, optional gateEpoch/modeGeneration exact match if provided, strictly increasing seq, leaseDurationMs in [50, 300], finite velocities; clamp through CommandGate (±0.15 m/s, ±0.60 rad/s, 60 RPM) and return {ok:true, accepted:true, clampedLinearMps, clampedAngularRadps, reason:null}. On op=='stop': immediately zero output, revoke/stop active drive lease, and return {ok:true, accepted:true, stopped:true, reason:null}."
    violation: "Reject drive with accepted=false and retain zero output."
    source: FR4.3

  - id: BR3.1
    statement: "PhysicalRuntime exposes owner-only 0700 SO_PEERCRED AF_UNIX SOCK_SEQPACKET physical_operator.sock with injectable clock, wheel geometry, confirm_stationary() polling, and destroy_node() cleanup."
    category: authorization
    applies_to: MotionGateState
    trigger: "PhysicalRuntime starts, polls, and shuts down"
    logic: "PhysicalRuntime accepts (adapter, service, *, runtime_dir=None, clock=monotonic_ns, wheel_radius=0.0325, wheel_separation=0.220), binds physical_operator.sock inside validated 0700 runtime_dir with SO_PEERCRED uid == os.getuid(), polls physical_operator.sock and invokes gate.confirm_stationary() on fresh wheel_feedback in every poll() cycle, serves normalized C-IPC-02 state/init_autonomous/mode/drive/stop/clear_inhibit operations, and closes/unlinks physical_operator.sock in destroy_node()."
    violation: "Reject unauthorized peer, leak socket on shutdown, or miss stationary transition confirmation."
    source: FR6.3

  - id: BR3.2
    statement: "Physical runtime strictly isolates robot.psk, C3 HMAC session keys, and raw UDP frames from physical_operator.sock and all IPC responses."
    category: authorization
    applies_to: PhysicalManualLease
    trigger: "Any response or log emitted by physical_operator.sock or PhysicalMotionGate"
    logic: "physical_operator.sock responses carry ONLY normalized state/mode/drive/stop/recovery fields (never key bytes, hex digests of robot.psk, or raw C3 frames); PhysicalMotionGate remains inside physical_mapping_node."
    violation: "Security boundary violation; blocked by automated secret-isolation unit tests."
    source: NFR3

  - id: BR3.3
    statement: "PhysicalMotionGate starts safely stationary in autonomous mode and clears only benign initial gate restart via explicit init_autonomous or autonomous arming."
    category: policy
    applies_to: MotionGateState
    trigger: "PhysicalMotionGate initialized at physical_mapping startup or init_autonomous called"
    logic: "Initialize mode='autonomous', state='stopped', output=(0.0, 0.0) with no manual lease active and zero C3 DRIVE emitted. Benign initial 'gate restart' latch is cleared ONLY when explicitly requested via init_autonomous (or SessionCoordinator explicit start/resume) while adapter.connected, controller_fault == '', and required_fresh(now) hold; legacy tests without init_autonomous observe the exact existing initial fault latch. hardwareInhibited on physical is true IFF (not adapter.connected) OR (gate.fault is not None and gate.fault.cause != 'gate restart' when not armed, or any active fault during manual) OR (any required sensor status != 'fresh') OR (bool(adapter.controller_fault) and not adapter.waiting_for_permission)."
    violation: "Uncommanded physical actuator motion on startup or silent clearing of real faults."
    source: FR6.3

  - id: BR3.4
    statement: "PhysicalMotionGate supports stationary two-phase autonomous <-> manual mode switching and explicit stationary manual-inhibit recovery without bricking on transient glitches."
    category: constraint
    applies_to: MotionGateState
    trigger: "mode(manual), mode(autonomous), or clear_inhibit received on physical_operator.sock"
    logic: "On mode(target): reject if target not in {'autonomous','manual'}, already transitioning, adapter disconnected, adapter.waiting_for_permission, controller_fault active, or active real fault (non-'gate restart'); else immediately stop/revoke active motion (issuing C3 STOP if authorized), clear benign initial 'gate restart' latch when entering manual cleanly, and enter transitioning until fresh stationary wheel_feedback confirms confirm_stationary() (or switch_failed after 2.0 s). On explicit clear_inhibit (or operator recovery): IF adapter.connected AND controller_fault != CONTROLLER_OUTPUT_FAULT AND required_fresh(now) AND fresh wheel_feedback is stationary THEN clear _fault/_pending, increment generation, and enter state='stopped' (never auto-clearing silently)."
    violation: "Return accepted=false and preserve safe stopped/inhibited state."
    source: FR3.4

  - id: BR3.5
    statement: "PhysicalMotionGate enforces continuous _check_inputs() supervision in manual mode and fails closed on stale sensors, link loss, or controller faults."
    category: constraint
    applies_to: PhysicalManualLease
    trigger: "PhysicalMotionGate.advance(now) or manual drive admission in manual mode"
    logic: "Run _check_inputs(now) in BOTH autonomous and manual modes (including while transitioning); IF adapter disconnected, required sensor streams stale/missing/invalid, or controller_fault active (excluding benign waiting_for_permission RTT) THEN inhibit gate, revoke authority (issuing C3 STOP), and reject all manual drive admissions."
    violation: "Immediate C3 STOP, transition to inhibited, and rejection of subsequent drive frames."
    source: FR3.4

  - id: BR3.6
    statement: "Physical supervised manual drive clamps via CommandGate (require_bumpers=False), pairs full 250 ms C3 DRIVE valid_until with <= 180 ms host lease-expiry C3 STOP across both permission-wait and forwarding states, treats drive(0, 0) as explicit C3 STOP, and mints fresh monotonic authorization_id."
    category: constraint
    applies_to: PhysicalManualLease
    trigger: "Manual drive request, explicit stop, permission retry failure, or host manual drive lease expiry in PhysicalMotionGate"
    logic: "Clamp finite manual (linear, angular) through PhysicalMotionGate's CommandGate (require_bumpers=False, ±0.15 m/s, ±0.60 rad/s, 60 RPM) BEFORE C3 packing. IF clamped linear == 0.0 and angular == 0.0 THEN treat as explicit C3 STOP (calling adapter.revoke() -> DriveState::stopped, Fault::none) instead of sending C3 DRIVE(0, 0). ELSE IF no active manual authority exists THEN mint fresh monotonic authorization_id='manual-<generation>-<counter>' (with sessionId=active map sessionId or 'manual-operator'), call adapter.request_authority(), and arm localExpiryNs = min(now + leaseDurationMs * 1_000_000, now + 180_000_000) while in ManualWaitingPermission. WHEN C3 window is granted THEN call adapter.drive() with on-wire valid_until_ns = now + DRIVE_NS (250 ms) independently of leaseDurationMs while updating localExpiryNs <= now + 180 ms. WHEN localExpiryNs elapses (in ManualWaitingPermission OR ManualForwarding) OR explicit stop / permission retry failure / mode exit / fault occurs THEN zero velocity and send explicit C3 STOP so ESP32-S3 lands cleanly in DriveState::stopped (Fault::none)."
    violation: "Prevents firmware Fault::watchdog (250 ms), Fault::window (2000 ms), or rejected authorization_id reuse (controller.hpp:66)."
    source: NFR1
```

## Rules Summary

| Rule ID | Category | Applies To | Summary | Source |
|---|---|---|---|---|
| `BR1.1` | Policy | `MappingSessionRecord` | Deterministic `No Map Loaded` startup status (C7 1.1 + `C-IPC-01`) | `FR6.2` |
| `BR1.2` | Authorization | `MappingSessionRecord` | Owner-only `0700` dir & `SO_PEERCRED` UID enforcement on mapping sockets | `NFR3` |
| `BR1.3` | Calculation | `MappingSessionRecord` | Immutable `sessionOrigin` (`created` vs. `selected`) across checkpoints | `FR1.1` |
| `BR1.4` | Validation | `StreamedMapSnapshot` | Safe `No Map Loaded` (`laptop_map.sock` & `visualization_snapshot()`) & `EMSGSIZE`-safe `send_result()` | `FR1.1` |
| `BR1.5` | Calculation | `StreamedMapSnapshot` | Buffered non-blocking `SOCK_STREAM` `laptop_map.sock` + `OccupancyGrid.origin_yaw` + `zlib` `int8` cells | `FR1.2` |
| `BR1.6` | Policy | `MappingSessionRecord` | Strict pose-validity precedence + monotonic source-event `poseMonotonicNs` + non-mutating `>= 5 Hz` pose | `FR1.3` |
| `BR1.7` | Policy | `MappingSessionRecord` | Dual C7 1.1 / `C-IPC-01` `pause`/`resume`, preserved CLI fault recovery, all-phase `pause`, & `canResume` | `FR3.1` |
| `BR2.1` | Policy | `MotionGateState` | Safe `startup_mode='autonomous'` with `_ever_ready` pre-sensor grace & `init_autonomous` | `FR6.2` |
| `BR2.2` | Constraint | `MotionGateState` | Dual legacy/C-IPC-02 `operator.sock` `state`, explicit `hardwareInhibited` truth table, & stationary switch | `FR3.2` |
| `BR2.3` | Validation | `MotionGateState` | Dual legacy/C-IPC-02 `drive` with `CommandGate` clamp + `stop` (`ok`, `accepted`, `stopped`) | `FR4.3` |
| `BR3.1` | Authorization | `MotionGateState` | `PhysicalRuntime` `physical_operator.sock`, injectable clock, wheel geometry, `confirm_stationary()`, & cleanup | `FR6.3` |
| `BR3.2` | Authorization | `PhysicalManualLease` | Strict isolation of `robot.psk`, C3 HMAC keys, and raw UDP frames | `NFR3` |
| `BR3.3` | Policy | `MotionGateState` | Safe stationary `autonomous` startup & physical `hardwareInhibited` truth table | `FR6.3` |
| `BR3.4` | Constraint | `MotionGateState` | Physical stationary `autonomous <-> manual` switching & explicit stationary `clear_inhibit` recovery | `FR3.4` |
| `BR3.5` | Constraint | `PhysicalManualLease` | Continuous `_check_inputs()` fail-closed supervision across manual & transitioning states | `FR3.4` |
| `BR3.6` | Constraint | `PhysicalManualLease` | Physical `CommandGate` (`require_bumpers=False`), `250 ms` C3 `DRIVE`, `<= 180 ms` C3 `STOP` (wait & drive), `drive(0,0)` -> `STOP`, & fresh `authorization_id` | `NFR1` |
