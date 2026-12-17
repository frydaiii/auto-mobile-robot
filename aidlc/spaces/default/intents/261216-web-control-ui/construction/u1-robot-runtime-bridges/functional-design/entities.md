# Entities — `u1-robot-runtime-bridges`

## Machine-Readable Entity Model

```yaml
entities:
  - name: MappingSessionRecord
    description: >
      Authoritative mapping lifecycle record owned by LaptopMappingRuntime. Tracks the active map,
      immutable session origin (created vs. selected), session phase (including completed), monotonic
      map revision, latest live pose observation with source-event monotonic timestamp, resumability
      flag, and fault reason while remaining backward compatible with both the C7 1.1 CLI status
      envelope and normalized C-IPC-01 status queries.
    attributes:
      - name: sessionId
        type: string
        required: true
        unique: true
        constraints: ["Non-empty identifier; 'none' when no map session is active"]
      - name: mapId
        type: string
        required: true
        constraints: ["Non-empty identifier; 'none' when No Map Loaded"]
      - name: sessionOrigin
        type: enum
        required: true
        allowed_values: [none, created, selected]
        default: none
        constraints: ["Set to 'created' on create-map and 'selected' on select-map; never changes on periodic 20 s checkpoints"]
      - name: phase
        type: enum
        required: true
        allowed_values: [none, ready, running, saving, paused, stopped, recovering, completed, faulted]
        default: stopped
      - name: canResume
        type: boolean
        required: true
        default: false
        constraints: ["True only when mapId != 'none' and phase == 'paused' and faultReason is null and no pending save is unresolved"]
      - name: mapRevision
        type: integer
        required: true
        min: 0
        default: 0
        constraints: ["Monotonically increases whenever active mapId or occupancy grid content changes; 0 when mapId == 'none'"]
      - name: mapMonotonicNs
        type: integer
        required: true
        min: 0
        default: 0
        constraints: ["Host monotonic timestamp (ns) of last occupancy grid change"]
      - name: pose
        type: object
        required: false
        constraints: ["Nullable {x, y, yaw} finite floats in map frame; null when poseValid is false"]
      - name: poseValid
        type: boolean
        required: true
        default: false
        constraints: ["False when mapId == 'none', unrecovered saved map awaits localization, or ROS/sensor pose is stale; never coerced to (0, 0)"]
      - name: poseMonotonicNs
        type: integer
        required: true
        min: 0
        default: 0
        constraints: ["Host monotonic timestamp (ns) of the last NEW fresh pose observation (never stamped by idle 20 Hz ticks)"]
      - name: lastCommittedVersionId
        type: string
        required: false
      - name: faultReason
        type: string
        required: false
    entity_constraints:
      - "When mapId == 'none', sessionOrigin MUST be 'none', mapRevision MUST be 0, pose MUST be null, poseValid MUST be false, and canResume MUST be false."
      - "Periodic 20 s checkpoints update lastCommittedVersionId without altering sessionOrigin."
      - "Live pose updates during ready/paused/stopped/completed phases MUST NOT mutate occupancy grid cells."
    relationships:
      - target: StreamedMapSnapshot
        cardinality: "1..0..1"
        direction: owns
        description: "Each active MappingSessionRecord projects at most one current StreamedMapSnapshot for mapRevision > 0."

  - name: StreamedMapSnapshot
    description: >
      Immutable point-in-time occupancy grid payload served over non-blocking owner-only AF_UNIX
      SOCK_STREAM (laptop_map.sock) with explicit world-frame origin (x, y, yaw) and zlib-compressed
      int8 cells, backed by OccupancyGrid.origin_yaw (default 0.0) so persisted 2-tuple origins stay
      backward compatible with MapStore.
    attributes:
      - name: hasMap
        type: boolean
        required: true
      - name: mapRevision
        type: integer
        required: true
        min: 0
      - name: mapId
        type: string
        required: false
      - name: frameId
        type: string
        required: false
        default: map
      - name: width
        type: integer
        required: false
        min: 1
      - name: height
        type: integer
        required: false
        min: 1
      - name: resolution
        type: number
        required: false
        min: 0.000001
      - name: originX
        type: number
        required: false
      - name: originY
        type: number
        required: false
      - name: originYaw
        type: number
        required: false
        default: 0.0
      - name: encoding
        type: enum
        required: false
        allowed_values: [zlib-i8-base64]
      - name: occupancyZlibBase64
        type: string
        required: false
        constraints: ["Decompresses to exactly width * height signed int8 bytes in {-1, 0, 100}; total wire frame <= 8 MiB"]
    entity_constraints:
      - "When hasMap == false, mapRevision MUST be 0 and no occupancy grid is attached."
      - "When client supplies knownRevision == mapRevision and hasMap == true, response MAY short-circuit with unchanged: true."
      - "OccupancyGrid preserves 2-tuple origin=(x, y) and adds optional origin_yaw: float = 0.0 populated from ROS msg.info.origin.orientation."
    relationships:
      - target: MappingSessionRecord
        cardinality: "0..1..1"
        direction: belongs_to
        description: "Derived from the active MappingSessionRecord and its underlying OccupancyGrid."

  - name: MotionGateState
    description: >
      Unified motion-gating state exposed over owner-only AF_UNIX SOCK_SEQPACKET (operator.sock for
      simulation, physical_operator.sock for physical). Emits both legacy SimulationProfile snake_case
      keys and normalized C-IPC-02 camelCase keys with ok: true, using UUID string gateEpoch/gate_epoch
      and integer modeGeneration/generation fencing.
    attributes:
      - name: ok
        type: boolean
        required: true
        default: true
      - name: profile
        type: enum
        required: true
        allowed_values: [simulation, physical]
      - name: gateEpoch
        type: string
        required: true
        unique: true
        constraints: ["Opaque non-empty UUID hex string matching SimulationModeGate.epoch (mirrored as gate_epoch; supersedes C-IPC-02 integer typo)"]
      - name: modeGeneration
        type: integer
        required: true
        min: 0
        constraints: ["Monotonic mode/revocation generation fencing drive and resume admissions (mirrored as generation)"]
      - name: mode
        type: enum
        required: true
        allowed_values: [autonomous, manual]
        default: autonomous
      - name: state
        type: enum
        required: true
        allowed_values: [stopped, forwarding, transitioning, switch_failed, inhibited]
      - name: transitionState
        type: enum
        required: true
        allowed_values: [idle, transitioning, faulted]
        constraints: ["Mirrored as transition_state"]
      - name: stationary
        type: boolean
        required: true
      - name: linearVelocityMps
        type: number
        required: false
        constraints: ["Nullable finite body linear velocity derived from fresh wheel feedback (mirrored as linear_velocity_mps)"]
      - name: angularVelocityRadps
        type: number
        required: false
        constraints: ["Nullable finite body angular velocity derived from fresh wheel feedback (mirrored as angular_velocity_radps)"]
      - name: hardwareInhibited
        type: boolean
        required: true
        constraints: ["Mirrored as hardware_inhibited"]
      - name: faultReason
        type: string
        required: false
        constraints: ["Mirrored as fault_reason"]
    entity_constraints:
      - "Startup initialization with startup_mode=autonomous clears only the benign initial 'gate restart' latch once stationary and enters autonomous stopped state with zero commanded velocity."
      - "Manual drive admission is strictly fenced by mode == 'manual', hardwareInhibited == false, monotonic seq/sequence, finite velocities, and optional explicit (gateEpoch, modeGeneration) matching."
      - "Transition between autonomous and manual requires fresh stationary wheel feedback confirmation before modeGeneration increments and mode flips."
    relationships:
      - target: PhysicalManualLease
        cardinality: "1..0..1"
        direction: owns
        description: "On physical profile, MotionGateState owns at most one active PhysicalManualLease during supervised manual driving."

  - name: PhysicalManualLease
    description: >
      Host-side C3 manual drive lease owned by PhysicalMotionGate in manual mode, paired with an
      in-process CommandGate (require_bumpers=False) applied prior to C3 DRIVE packing. Passes full
      250 ms DRIVE_NS to adapter.drive() while arming localExpiryNs <= 180 ms (including during
      ManualWaitingPermission) so expiry or zero-velocity drive triggers explicit C3 STOP
      (DriveState::stopped, Fault::none) without tripping firmware Fault::watchdog or Fault::window.
    attributes:
      - name: sessionId
        type: string
        required: true
        constraints: ["Uses active mapping sessionId when mapId != 'none', or deterministic 'manual-operator' when No Map Loaded"]
      - name: authorizationId
        type: string
        required: true
        unique: true
        constraints: ["Fresh monotonic manual authorization ID ('manual-<generation>-<counter>') minted whenever transitioning from DriveState::stopped"]
      - name: windowActive
        type: boolean
        required: true
      - name: waitingForPermission
        type: boolean
        required: true
      - name: localExpiryNs
        type: integer
        required: true
        min: 0
        constraints: ["Monotonic ns deadline min(now + leaseDurationMs * 1_000_000, now + 180_000_000) armed in both ManualWaitingPermission and ManualForwarding"]
      - name: lastSequence
        type: integer
        required: true
        min: 0
      - name: lastClampedLinearMps
        type: number
        required: true
        min: -0.15
        max: 0.15
      - name: lastClampedAngularRadps
        type: number
        required: true
        min: -0.60
        max: 0.60
    entity_constraints:
      - "On-wire C3 DRIVE valid_until is always passed as now + DRIVE_NS (250 ms) independently of leaseDurationMs, preserving >= 70 ms UDP delivery margin ahead of firmware watchdog."
      - "Zero-velocity manual drive(0, 0) executes explicit C3 STOP (DriveState::stopped, Fault::none) instead of sending C3 DRIVE(0, 0)."
      - "On explicit stop, localExpiryNs expiry (in ManualWaitingPermission or ManualForwarding), permission retry exhaustion, mode exit, or sensor/controller fault, PhysicalMotionGate zeroes velocity, sends C3 STOP, clears windowActive, and retires authorizationId."
      - "Never exposes robot.psk, HMAC session keys, or raw UDP frames over physical_operator.sock."
    relationships:
      - target: MotionGateState
        cardinality: "0..1..1"
        direction: belongs_to
        description: "Exists only while PhysicalMotionGate is in manual mode with healthy inputs."
```

## Entity Summary

`u1-robot-runtime-bridges` owns four tightly scoped runtime entities across two brownfield boundaries:

1. **`MappingSessionRecord`** extends `LaptopMappingService` additively for both C7 1.1 CLI requests (`{"requestId", "command"}`) and normalized `C-IPC-01` queries (`{"op": "status"|"pause"|"resume"}`) with `sessionOrigin`, `mapRevision`, `mapMonotonicNs`, `pose`, `poseValid`, source-timestamped `poseMonotonicNs`, `canResume`, and the full phase set including `completed`.
2. **`StreamedMapSnapshot`** separates large occupancy grids (`origin {x, y, yaw}` via optional `OccupancyGrid.origin_yaw`, `zlib`-compressed `int8` cells, `<= 8 MiB`) onto a non-blocking buffered owner-only `AF_UNIX` `SOCK_STREAM` socket (`laptop_map.sock`) so status polling on `laptop_status.sock` stays `< 1 KiB` and never hits Linux `SOCK_SEQPACKET` `EMSGSIZE`.
3. **`MotionGateState`** unifies simulation (`operator.sock`) and physical (`physical_operator.sock`) motion-gate inspection, stationary two-phase mode switching, safe `autonomous` startup initialization, explicit manual-inhibit recovery, and fenced manual drive/stop admission while emitting both legacy snake_case keys and normalized `C-IPC-02` camelCase keys (`gateEpoch` UUID string).
4. **`PhysicalManualLease`** governs supervised manual driving over the existing ESP32-S3 C3 protocol with zero firmware changes, pairing a physical `CommandGate` (`require_bumpers=False`), full `250 ms` on-wire `DRIVE` deadlines, `<= 180 ms` local lease-expiry C3 `STOP` (active during both `ManualWaitingPermission` and `ManualForwarding`), zero-velocity `drive(0, 0)` -> C3 `STOP`, and fresh monotonic `authorizationId` minting after every stop.
