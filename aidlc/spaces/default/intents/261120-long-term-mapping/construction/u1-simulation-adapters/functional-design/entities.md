# U1 Simulation Adapter Entities

```yaml
entities:
  - name: Observation
    description: Accepted feedback for one robot stream.
    attributes:
      sourceEpoch: {type: opaque ID, required: true}
      stream: {type: enum, values: [lidar, wheel_feedback, imu, profile_module], required: true}
      sequence: {type: integer, min: 0, required: true}
      sampledAt: {type: source timestamp, required: true}
      frameId: {type: nonblank profile frame, required: true}
      payload: {type: stream-specific record, required: true}
    constraints:
      - The tuple of source epoch, stream, and sequence is unique.
      - Lidar carries angle start and increment in radians and ordered range samples in metres. A validity marker distinguishes a missing reading from clear space within the supported scan range.
      - Wheel feedback identifies left and right independently and gives each wheel's angular position in radians and angular velocity in radians per second.
      - IMU feedback identifies its sensor frame and reports angular velocity in radians per second and linear acceleration in metres per second squared.
      - Use right-handed frames with forward x, left y, and up z at the robot base. Report sensor-frame measurements with a declared transform to the base.
    relationships:
      - {target: GateState, direction: supplies freshness to, cardinality: many-to-one}
  - name: GateState
    description: Authoritative selected mode and forwarding state.
    attributes:
      gateEpoch: {type: opaque ID, required: true}
      modeGeneration: {type: integer, min: 0, required: true}
      mode: {type: enum, values: [manual, autonomous], required: true}
      forwardingState: {type: enum, values: [stopped, forwarding, transitioning, switch_failed, inhibited], required: true}
      autonomousFaultLatched: {type: boolean, required: true, default: false}
      lastFaultId: {type: integer, min: 0, required: false}
    constraints:
      - A fresh gate epoch starts stopped. Generations increase within an epoch.
      - The autonomous fault latch persists across mode changes until a matching explicit resume.
    relationships:
      - {target: FaultEvent, direction: records, cardinality: one-to-many}
  - name: ModeDriveAdmission
    description: Simulation gate input context stamped by a source before it enqueues drive.
    attributes:
      gateEpoch: {type: opaque ID, required: true}
      modeGeneration: {type: integer, min: 0, required: true}
      sourceMode: {type: enum, values: [manual, autonomous], required: true}
      sequence: {type: integer, min: 0, required: true}
      validUntil: {type: monotonic timestamp, required: true}
    constraints:
      - This context wraps drive data at the simulation admission boundary. Existing standalone manual launch remains separate.
      - Admission requires the exact committed epoch, generation, source mode, and a strictly increasing unexpired sequence in that scope.
  - name: FaultEvent
    description: An inhibition retained for coordinator observation.
    attributes:
      gateEpoch: {type: opaque ID, required: true}
      faultId: {type: integer, min: 0, required: true}
      cause: {type: nonblank reason, required: true}
      detectedAt: {type: monotonic timestamp, required: true}
      sessionId: {type: opaque ID, required: false}
    constraints:
      - The gate allocates increasing IDs within its epoch and retains each unresolved event until its matching acknowledgement.
```

Observation is read-only feedback. GateState controls forwarding. FaultEvent carries delivery state and does not confer motion authority.
