# U3 Robot Integration Entities

```yaml
entities:
  - name: PhysicalLinkSession
    owner: RobotInterface
    description: Authenticated laptop-to-ESP32-S3 WiFi link session binding peer identity, protocol version, monotonic connection epoch, and per-stream observation health.
    attributes:
      - {name: connectionEpoch, type: opaque-id, required: true, unique: true}
      - {name: gateEpoch, type: opaque-id, required: true, description: "Laptop C1 gate epoch mapped 1:1 with the physical adapter instance and rotated on restart"}
      - {name: peerIdentity, type: string, required: true, constraints: matches expected controller identity}
      - {name: protocolVersion, type: semver, required: true, constraints: compatible with C3 1.x}
      - {name: linkState, type: enum, required: true, allowed: [disconnected, handshaking, active, faulted]}
      - {name: requiredStreams, type: list-of-stream-health, required: true, description: "Per-stream C1 health entries (stream, status, lastAcceptedSequence, cause) for lidar, wheel_feedback, and imu"}
      - {name: faultCause, type: diagnostic, required: false}
    constraints: [Reconnection mints a fresh connectionEpoch and invalidates prior windows, Unauthenticated or incompatible peers fail closed]
    relationships:
      - {target: PhysicalObservationFrame, cardinality: "1 to 0..*", direction: transports}
      - {target: ControllerDriveWindow, cardinality: "1 to 0..*", direction: authorizes}
      - {target: ControllerHealthSnapshot, cardinality: "1 to 0..*", direction: reports}
      - {target: PhysicalInhibitionEvent, cardinality: "1 to 0..*", direction: records}
  - name: PhysicalObservationFrame
    owner: RobotController
    description: Robot-side sensor sample acquired on ESP32-S3 (LD14 LiDAR, wheel encoders, MPU6050 IMU, or optional profile module) stamped on controller monotonic clock.
    attributes:
      - {name: connectionEpoch, type: opaque-id, required: true, references: PhysicalLinkSession}
      - {name: stream, type: enum, required: true, allowed: [lidar, wheel_feedback, imu, profile_module]}
      - {name: sequence, type: nonnegative-integer, required: true}
      - {name: sampledAt, type: monotonic-timestamp, required: true}
      - {name: frameId, type: string, required: true}
      - {name: payload, type: typed-by-stream, required: true}
    constraints: [Strictly increasing sequence per stream within an epoch, SI units and finite values only, Baseline required streams are lidar wheel_feedback and imu]
    relationships: [{target: PhysicalLinkSession, cardinality: "* to 1", direction: references}]
  - name: ControllerDriveWindow
    owner: RobotController
    description: Controller-issued bounded actuation window authorizing drive commands on the ESP32-S3 MKE-M18 motor output.
    attributes:
      - {name: controllerIssuedWindowId, type: opaque-id, required: true, unique: true}
      - {name: connectionEpoch, type: opaque-id, required: true, references: PhysicalLinkSession}
      - {name: sessionId, type: opaque-id, required: true}
      - {name: authorizationId, type: opaque-id, required: true}
      - {name: lastAcceptedDriveSequence, type: nonnegative-integer, required: true, default: 0}
      - {name: expiresAt, type: controller-monotonic-timestamp, required: true}
      - {name: windowState, type: enum, required: true, allowed: [active, revoked, expired]}
    constraints: [Clock authority is controller-local monotonic clock, Strictly increasing drive sequence per window, Expired or revoked windows cannot be reactivated]
    relationships: [{target: PhysicalLinkSession, cardinality: "* to 1", direction: references}]
  - name: ControllerHealthSnapshot
    owner: RobotController
    description: Authoritative ESP32-S3 module health, local drive state, and inhibition cause reported over C3 and mapped to C1 health and inhibition.
    attributes:
      - {name: connectionEpoch, type: opaque-id, required: true, references: PhysicalLinkSession}
      - {name: controllerEpoch, type: opaque-id, required: true}
      - {name: moduleHealth, type: map-of-stream-status, required: true}
      - {name: driveState, type: enum, required: true, allowed: [stopped, authorized, inhibited]}
      - {name: cause, type: diagnostic, required: false}
    constraints: [Default driveState is stopped, Local input or watchdog fault inhibits drive independently of laptop state]
    relationships: [{target: PhysicalLinkSession, cardinality: "* to 1", direction: references}]
  - name: PhysicalInhibitionEvent
    owner: RobotInterface
    description: C1 inhibition event and retained delivery state for fault latching and consumer resynchronization.
    attributes:
      - {name: gateEpoch, type: opaque-id, required: true}
      - {name: faultId, type: nonnegative-integer, required: true}
      - {name: sessionId, type: opaque-id, required: false}
      - {name: cause, type: diagnostic, required: true}
      - {name: detectedAt, type: laptop-monotonic-timestamp, required: true}
      - {name: acknowledged, type: boolean, required: true, default: false}
    constraints: [Monotonically increasing faultId within gateEpoch, Retained in unresolvedEvents until exact (gateEpoch, faultId) acknowledgement]
    relationships: [{target: PhysicalLinkSession, cardinality: "* to 1", direction: references}]
  - name: CommissioningRecord
    owner: RobotInterface
    description: Separate operator-controlled physical verification record aligned with C6 evidenceFields distinguishing software fixture passes from actual robot commissioning evidence.
    attributes:
      - {name: recordId, type: opaque-id, required: true, unique: true}
      - {name: check, type: string, required: true}
      - {name: profile, type: string, required: true, default: physical}
      - {name: environment, type: enum, required: true, allowed: [software-fixture, physical-robot]}
      - {name: sourceRevision, type: string, required: true}
      - {name: interfaceVersions, type: map-of-semver, required: true, description: "Recorded C1, C2, C3, and C6 contract versions"}
      - {name: outcome, type: enum, required: true, allowed: [passed, failed, pending-physical-check]}
    constraints: [Software fixture evidence never satisfies physical-robot commissioning checks]
    relationships: []
```

`PhysicalLinkSession` tracks the authenticated WiFi epoch, `gateEpoch`, and per-stream `requiredStreams` health (`lidar`, `wheel_feedback`, `imu`). `PhysicalObservationFrame` carries controller-acquired samples, `ControllerDriveWindow` tracks inbound drive sequence and controller-local monotonic expiry, `ControllerHealthSnapshot` reports ESP32-S3 drive state, `PhysicalInhibitionEvent` models C1 `(gateEpoch, faultId)` latching and resynchronization, and `CommissioningRecord` captures C6 release evidence fields.

## Sources

- [Unit of work](../../../inception/units-generation/unit-of-work.md) and [component catalogue](../../../inception/domain-design/components.md)
- [Contracts C1, C2, C3, and C6](../../../inception/contract-design/contract-summary.md)
- [Requirements](../../../inception/requirements-analysis/requirements.md) and [user stories](../../../inception/user-stories/stories.md)
