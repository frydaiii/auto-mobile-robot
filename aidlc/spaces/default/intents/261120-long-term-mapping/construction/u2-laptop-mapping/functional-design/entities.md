# U2 Laptop Mapping Entities

```yaml
entities:
  - name: NamedMap
    owner: MapStore
    description: Isolated map catalogue entry.
    attributes:
      - {name: mapId, type: opaque-id, required: true, unique: true}
      - {name: displayName, type: string, required: true, unique: true, constraints: nonempty after trimming}
      - {name: currentVersionId, type: opaque-id, required: false, references: MapVersion}
    constraints: [Current version belongs to this map, A new empty map has no committed version]
    relationships: [{target: MapVersion, cardinality: "1 to 0..*", direction: owns}]
  - name: MapVersion
    owner: MapStore
    description: Immutable committed pair of occupancy and resumable mapping state.
    attributes:
      - {name: versionId, type: opaque-id, required: true, unique: true}
      - {name: mapId, type: opaque-id, required: true, references: NamedMap}
      - {name: committedAt, type: timestamp, required: true}
      - {name: coveredThrough, type: progress-watermark, required: true}
      - {name: occupancySnapshot, type: framed-occupancy-grid, required: true}
      - {name: resumeState, type: versioned-opaque-state, required: true}
    constraints: [Both representations identify the same map and capture boundary, Committed generations are immutable]
    relationships: [{target: NamedMap, cardinality: "* to 1", direction: references}]
  - name: MappingSession
    owner: SessionCoordinator
    description: Operator-visible session and authority to initiate autonomous mapping.
    attributes:
      - {name: sessionId, type: opaque-id, required: true, unique: true}
      - {name: mapId, type: opaque-id, required: true, references: NamedMap}
      - {name: phase, type: enum, required: true, allowed: [ready, running, saving, paused, stopped, recovering, completed, faulted]}
      - {name: resumeRequired, type: boolean, required: true, default: false}
      - {name: faultReason, type: diagnostic, required: false}
      - {name: lastCommittedVersionId, type: opaque-id, required: false, references: MapVersion}
    constraints: [Only one active session, Selection changes invalidate in-flight results and require stopped motion]
    relationships: [{target: NamedMap, cardinality: "* to 1", direction: references}, {target: RecoveryAttempt, cardinality: "1 to 0..*", direction: owns-lifecycle}, {target: MotionAuthorization, cardinality: "1 to 0..*", direction: requests}]
  - name: LiveMap
    owner: MappingEngine
    description: Volatile mapping state, occupancy, and localization for the selected map.
    attributes:
      - {name: liveMapId, type: opaque-id, required: true, unique: true}
      - {name: mapId, type: opaque-id, required: true, references: NamedMap}
      - {name: occupancy, type: framed-occupancy-grid, required: true}
      - {name: mappingState, type: opaque-state, required: true}
      - {name: poseEstimate, type: framed-pose-with-validity, required: false}
      - {name: observationTime, type: timestamp, required: false}
    constraints: [Only current map state may be published or captured, Unknown occupancy is distinct from observed free space]
    relationships: [{target: NamedMap, cardinality: "0..1 to 1", direction: references}]
  - name: RecoveryAttempt
    owner: RecoveryController
    description: Stationary search for a reliable pose with a single episode deadline.
    attributes:
      - {name: attemptId, type: opaque-id, required: true, unique: true}
      - {name: sessionId, type: opaque-id, required: true, references: MappingSession}
      - {name: mapId, type: opaque-id, required: true, references: NamedMap}
      - {name: startedAt, type: monotonic-timestamp, required: true}
      - {name: deadline, type: monotonic-timestamp, required: true, constraints: startedAt plus 60 seconds}
      - {name: outcome, type: enum, required: true, allowed: [active, succeeded, failed, cancelled]}
      - {name: candidatePose, type: framed-pose-with-validity, required: false}
    constraints: [At most one active attempt per session, Internal retries share the original deadline]
    relationships: [{target: MappingSession, cardinality: "* to 1", direction: references}, {target: NamedMap, cardinality: "* to 1", direction: references}]
  - name: MotionAuthorization
    owner: MotionGate
    description: Bounded permission to admit current autonomous drive proposals.
    attributes:
      - {name: authorizationId, type: opaque-id, required: true, unique: true}
      - {name: sessionId, type: opaque-id, required: true, references: MappingSession}
      - {name: issuedAt, type: monotonic-timestamp, required: true}
      - {name: expiresAt, type: monotonic-timestamp, required: true, constraints: strictly after issuedAt}
      - {name: authorizationState, type: enum, required: true, allowed: [active, revoked, expired]}
    constraints: [At most one current permission, A revoked or expired permission cannot be reactivated]
    relationships: [{target: MappingSession, cardinality: "* to 1", direction: references}]
```

A named map retains immutable versions. The mapping engine exposes one live map at a time. The session coordinator associates the active map, recovery attempt, and drive permission without taking ownership of their state.

## Sources

- [Domain components and ownership](../../../inception/domain-design/components.md)
- [U2 scope](../../../inception/units-generation/unit-of-work.md) and [contracts C1, C2, C7](../../../inception/contract-design/contract-summary.md)
