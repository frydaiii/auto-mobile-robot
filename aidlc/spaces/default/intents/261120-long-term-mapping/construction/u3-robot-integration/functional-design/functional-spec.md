# U3 Robot Integration Functional Specification

## Scope and boundaries

U3 (`u3-robot-integration`) owns `RobotController` (ESP32-S3 firmware acquiring LD14 LiDAR, wheel encoders, MPU6050 IMU, and optional profile modules and driving the MKE-M18 motor outputs) and the physical implementation of `RobotInterface` (the off-robot laptop WiFi adapter injected into U2 via C2). U3 implements C1 (`robot-interface`), C2 (`laptop-profile` physical composition), C3 (`physical-link`), and supplies C6 (`release-input`) to U4. U3 implements `US5.1` and the physical data-path, fault-latch, and local-stopping portion of `US4.2` from [User Stories](../../../inception/user-stories/stories.md). U2 (`SessionCoordinator`, `MotionGate`, `MappingEngine`, `MapStore`) retains ownership of pose validity, map load/save state, and operator resume authorization; U3 enforces unresolved C1/C3 fault rejection and independent controller-local stopping.

Automatic charging return remains disabled on the physical profile until separately qualified. Baseline required sensor streams for the listed hardware are `lidar` (LD14), `wheel_feedback` (two wheel encoders), and `imu` (MPU6050); `profile_module` is optional and not required for the baseline physical profile.

## Workflows

### 1. Physical profile startup and C2 composition

1. Operator invokes the physical profile entry point, which injects the physical `RobotInterface` adapter into U2 via C2 with `profileId=physical`, compatible `robotInterfaceVersion` (`1.x`), and validated `profileConfig`.
2. Validate adapter presence, version compatibility, and configuration within a bounded startup timeout. On any mismatch or unavailable peer, transition to `Faulted / Stopped` (`linkState=faulted`, `driveState=stopped`), report the profile and failure cause, and allow the operator to fix the cause and retry startup.
3. Enter `Handshaking` (`linkState=handshaking`, `driveState=stopped`) and perform the C3 `hello` handshake over local WiFi without external service access: verify `peerIdentity`, negotiate `protocolVersion`, establish a fresh `connectionEpoch` and `controllerEpoch`, and bind a fresh laptop `gateEpoch` on adapter start/restart.
4. Enter `Stopped (Active Link)` (`linkState=active`, `driveState=stopped`) with zero motor output, no active drive window, and automatic charging return disabled. Covers US5.1 (`AC5.1.1`) and BR1.1.

### 2. Continuous sensor acquisition, per-stream health, and freshness

1. On the ESP32-S3 (`RobotController`), acquire required baseline streams (`lidar`, `wheel_feedback`, `imu`) and any optional `profile_module` telemetry.
2. Stamp each `PhysicalObservationFrame` with the active `connectionEpoch`, strictly increasing per-stream `sequence`, controller monotonic `sampledAt`, expected `frameId`, and finite SI-unit payload, then transmit over local WiFi.
3. On the off-robot laptop (`RobotInterface`), track per-stream `requiredStreams` (`stream`, `status`, `lastAcceptedSequence`, `cause`). Evaluate freshness on the laptop's own monotonic receive clock (and mapped epoch-local source-age offset once calibrated) without comparing raw unsynchronized clocks directly.
4. Reject malformed, wrong-epoch, duplicate, or out-of-order frames and immediately update the affected stream's `status` to `invalid` or `stale`. Covers US5.1 (`AC5.1.1`, `AC5.1.2`) and BR1.2.

### 3. Bounded drive forwarding, window renewal, and controller-local stopping

1. When U2's `SessionCoordinator` and `MotionGate` have validated explicit resume, pose validity, and map state and issued an active `authorizationId`, U3 requests a bounded `ControllerDriveWindow` (`drivePermission`) with a relative duration budget.
2. `RobotController` issues a `controllerIssuedWindowId` whose `expiresAt` is set on the controller-local monotonic clock. To sustain continuous exploration (up to 2 hours per NFR1), U3 requests a successor `ControllerDriveWindow` before the current relative window duration elapses without comparing laptop and controller clocks directly.
3. On each C1 drive command, `RobotInterface` evaluates local preconditions and returns one of the four C1 results: `inhibited` (active fault latch or controller inhibited), `rejected-stale` (`validUntil` expired on laptop monotonic clock or non-increasing sequence), `rejected-invalid` (non-finite velocities, mismatched session/authorization, or no active window), or `accepted-for-forwarding` (forwarded as C3 `drive` with `controllerIssuedWindowId`).
4. `RobotController` starts its local watchdog only on accepted fresh `drive` commands matching the bound peer, current `connectionEpoch`, `authorizationId`, `controllerIssuedWindowId`, and strictly increasing `lastAcceptedDriveSequence`. If commands cease, expire, repeat, or fail validation, or if any local peripheral/motor fault occurs, `RobotController` immediately drives MKE-M18 outputs to zero independently of laptop navigation and reports `driveState=inhibited` with its C3 fault code.
5. On explicit `stop` or shutdown from any active or inhibited state, U3 revokes drive permission, sends C3 `stop`, ensures zero motor output, and on shutdown closes the adapter to `Disconnected` (`linkState=disconnected`, `driveState=stopped`). Covers US4.2 (`AC4.2.1`) and US5.1 (`AC5.1.3`), BR2.1–BR2.2.

### 4. Fault latching, C3-to-C1 mapping, resynchronization, and explicit resume

1. Map C3 faults deterministically to C1 `inhibition.cause` and `health.requiredStreams[].cause`:
   - `incompatible-peer` / `malformed-message` → `invalid-peer-or-frame`
   - `stale-command` / `command-timeout` → `controller-command-timeout`
   - `required-input-loss` → `required-input-unavailable`
   - `controller-fault` → `controller-hardware-fault`
2. On any required-stream loss/invalidity, WiFi drop, or C3 inhibition, `RobotInterface` transitions to `Inhibited` (`driveState=inhibited`), allocates the next monotonic `faultId` within `gateEpoch`, records a `PhysicalInhibitionEvent` in `unresolvedEvents`, and notifies U2.
3. Repeated events and acknowledgements are idempotent. Acknowledgements carrying a different `gateEpoch` are ignored. After subscribing, reconnecting, or detecting a gap, U2 resynchronizes from U3's current state (`gateEpoch`, `motionState`, `activeCause`, `unresolvedEvents`).
4. When WiFi reconnects or sensor traffic resumes, `RobotInterface` and `RobotController` establish a fresh `connectionEpoch`, invalidate all prior `ControllerDriveWindow` instances, and remain in `Inhibited` (`linkState=active`, `driveState=inhibited`). Restored traffic, delayed/replayed commands, or acknowledgement alone never restore motion.
5. Only after U2 acknowledges every unresolved `(gateEpoch, faultId)` and U2 issues a fresh `authorizationId` (following U2's explicit operator `resume`, pose validity, and map-state checks) while all required streams are `fresh` does U3 request a fresh `ControllerDriveWindow` and transition to `Authorized`. Covers US4.2 (`AC4.2.1`–`AC4.2.3`) and US5.1 (`AC5.1.2`), BR2.3.

### 5. Software fixture verification and separate physical commissioning

1. Execute automated `physical-profile-fixture` and `physical-link-fixture` tests covering startup failure, loss/delay/duplication/reconnection, watchdog expiry, and explicit resume without hardware.
2. Record `CommissioningRecord` entries with all C6 `evidenceFields` (`check`, `profile=physical`, `environment=software-fixture`, `sourceRevision`, `interfaceVersions`, `outcome=passed`) and record hardware stopping, motor drive, and real-WiFi checks as `outcome=pending-physical-check` until verified during supervised commissioning on the listed robot (`environment=physical-robot`). Covers US5.1 (`AC5.1.3`) and BR3.1.

## State transitions

| Combined state (`linkState`, `driveState`) | Event or guard | Next state (`linkState`, `driveState`) | Drive and status |
| --- | --- | --- | --- |
| Disconnected (`disconnected`, `stopped`) | Valid C2 startup initiation | Handshaking (`handshaking`, `stopped`) | Validate adapter/config and initiate C3 `hello` |
| Handshaking (`handshaking`, `stopped`) | Authenticated C3 `hello` with compatible peer | Stopped Active Link (`active`, `stopped`) | Fresh `connectionEpoch` and `gateEpoch`, zero output |
| Handshaking (`handshaking`, `stopped`) | Missing/incompatible adapter, bad peer, or timeout | Faulted Startup (`faulted`, `stopped`) | Fail closed, report profile and cause |
| Faulted Startup (`faulted`, `stopped`) | Operator retries startup after fixing cause | Handshaking (`handshaking`, `stopped`) | Re-validate C2 inputs and C3 `hello` |
| Stopped Active Link (`active`, `stopped`) | Fresh required streams + valid U2 authorization + `drivePermission` | Authorized (`active`, `authorized`) | Active `ControllerDriveWindow`, bounded drive admitted |
| Stopped Active Link (`active`, `stopped`) | Required stream fault, WiFi drop, or controller fault | Inhibited (`faulted` or `active`, `inhibited`) | Record monotonic `(gateEpoch, faultId)` in `unresolvedEvents` |
| Stopped Active Link (`active`, `stopped`) | Normal shutdown (`close-adapter`) | Disconnected (`disconnected`, `stopped`) | Close WiFi link, zero output |
| Authorized (`active`, `authorized`) | Explicit `stop` or revoke | Stopped Active Link (`active`, `stopped`) | Window revoked, zero output, no fault latch |
| Authorized (`active`, `authorized`) | Normal shutdown (`close-adapter`) | Disconnected (`disconnected`, `stopped`) | Revoke window, send C3 `stop`, close adapter |
| Authorized (`active`, `authorized`) | Missing/stale/invalid stream, WiFi drop, watchdog expiry, or C3 fault | Inhibited (`faulted` or `active`, `inhibited`) | Zero output immediately, latch `(gateEpoch, faultId)` |
| Inhibited (`faulted` or `active`, `inhibited`) | WiFi reconnect or traffic recovery alone | Inhibited (`active`, `inhibited`) | Fresh `connectionEpoch`, prior windows invalid, latch preserved |
| Inhibited (`active`, `inhibited`) | Exact `(gateEpoch, faultId)` ack + fresh required streams + fresh U2 authorization + `drivePermission` | Authorized (`active`, `authorized`) | Fresh `ControllerDriveWindow` in current epoch |
| Inhibited (`faulted` or `active`, `inhibited`) | Normal shutdown (`close-adapter`) | Disconnected (`disconnected`, `stopped`) | Ensure zero output, close adapter |

## Entity relationships

```mermaid
erDiagram
    PHYSICAL_LINK_SESSION ||--o{ PHYSICAL_OBSERVATION_FRAME : transports
    PHYSICAL_LINK_SESSION ||--o{ CONTROLLER_DRIVE_WINDOW : authorizes
    PHYSICAL_LINK_SESSION ||--o{ CONTROLLER_HEALTH_SNAPSHOT : reports
    PHYSICAL_LINK_SESSION ||--o{ PHYSICAL_INHIBITION_EVENT : records
    COMMISSIONING_RECORD {
        string recordId
        string check
        string profile
        string environment
        string outcome
    }
```

Text fallback: `PhysicalLinkSession` transports `PhysicalObservationFrame` samples, authorizes bounded `ControllerDriveWindow` instances, reports `ControllerHealthSnapshot` status, and records `PhysicalInhibitionEvent` entries. `CommissioningRecord` records C6 software-fixture and physical-robot verification outcomes independently.

## Rules summary

| Rule | Responsibility |
| --- | --- |
| BR1.1 | Fail closed on physical profile startup and C2 adapter composition |
| BR1.2 | Acquire and forward all required baseline physical sensors over local WiFi with laptop-clock freshness validation |
| BR2.1 | Stop, inhibit, and emit monotonic C1 fault events on missing, stale, or invalid inputs or link loss |
| BR2.2 | Enforce independent controller-local stopping and bounded drive-window renewal |
| BR2.3 | Retain fault latch across link recovery with idempotent exact acknowledgement and explicit U2 resume |
| BR3.1 | Record C6 evidence with separate software-fixture and supervised physical-robot commissioning outcomes |

## Sources

- [Unit of work](../../../inception/units-generation/unit-of-work.md) and [story map](../../../inception/units-generation/unit-of-work-story-map.md)
- [Requirements](../../../inception/requirements-analysis/requirements.md) and [user stories](../../../inception/user-stories/stories.md)
- [Component catalogue](../../../inception/domain-design/components.md) and [contracts C1, C2, C3, and C6](../../../inception/contract-design/contract-summary.md)
