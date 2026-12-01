# Long-Term 2D Mapping Component Catalogue

The catalogue describes logical software responsibilities for the approved requirements and stories. A dependency arrow points from a consumer to its provider. An event dependency means the consumer observes a provider's output. Deployment grouping, algorithm selection, and concrete interfaces follow in later design work.

```yaml
components:
  - name: OperatorTools
    summary: "Expose session commands and readable status through existing tools."
    behaviour: "Keep command acknowledgement separate from session completion. Identify the selected map and report failure reasons in text. Supply map and pose data to existing visualization. Preserve the manual simulation entry point."
    responsibilities:
      - "Translate operator requests"
      - "Render session status and map inspection data"
    depends_on:
      - component: SessionCoordinator
        interaction: "Submit session commands and read status"
        style: sync
      - component: MappingEngine
        interaction: "Read map and pose for inspection"
        style: event
    dependents: []
    external_dependencies:
      - name: "ROS 2 CLI and RViz"
        kind: other
        purpose: "Existing operator and map inspection surfaces"
    entities: []
  - name: SessionCoordinator
    summary: "Own the operator-visible mapping session and motion authorization policy."
    behaviour: "Keep a single session bound to a selected map. Invalidate motion permission on pause, stop, completion, or fault. Complete a normal save before acknowledging it. Make periodic durable snapshots early enough to meet the one-minute loss budget. Resume after a data fault only on an explicit request and after prerequisites are valid. After a normal charging interruption, allow automatic resume only after a current successful recovery outcome."
    responsibilities:
      - "Select or create map and coordinate load and save"
      - "Own session transitions and explicit-resume latch"
      - "Accept current recovery outcomes and drive exploration lifecycle"
    depends_on:
      - component: MapStore
        interaction: "Select named map and commit or reload versions"
        style: sync
      - component: MappingEngine
        interaction: "Activate the map and request resumable checkpoints"
        style: sync
      - component: RecoveryController
        interaction: "Start or cancel an attempt and receive its outcome"
        style: async
      - component: ExplorationPlanner
        interaction: "Start or stop exploration and receive completion"
        style: async
      - component: MotionGate
        interaction: "Arm current session motion or revoke authorization"
        style: sync
    dependents:
      - component: OperatorTools
        interaction: "Submit session commands and read status"
    entities:
      - name: MappingSession
        identifier: sessionId
        attributes: [sessionId, mapId, phase, resumeRequired, faultReason, lastCommittedVersionId]
        references:
          - entity: NamedMap
            owned_by: MapStore
            relationship: "The session selects this map"
          - entity: MapVersion
            owned_by: MapStore
            relationship: "The session records the most recent durable save"
  - name: RecoveryController
    summary: "Own each bounded attempt to locate the stationary robot after charging."
    behaviour: "Start with fresh required data. Include retries in one 60-second budget. Return the attempt identity, outcome and candidate pose without authorizing motion. Cancel on loss of required data so a later result cannot bypass the session fault latch."
    responsibilities:
      - "Manage attempts and deadline"
      - "Resolve success, ambiguity, timeout and interruption"
    depends_on:
      - component: MappingEngine
        interaction: "Evaluate candidate poses against read-only map state"
        style: sync
      - component: RobotInterface
        interaction: "Observe required input freshness during an attempt"
        style: event
    dependents:
      - component: SessionCoordinator
        interaction: "Start or cancel an attempt and receive its outcome"
    entities:
      - name: RecoveryAttempt
        identifier: attemptId
        attributes: [attemptId, sessionId, mapId, startedAt, deadline, outcome, candidatePose]
        references:
          - entity: NamedMap
            owned_by: MapStore
            relationship: "The attempt searches the map selected for recovery"
  - name: MappingEngine
    summary: "Own live mapping state and pose estimates."
    behaviour: "Use accepted observations to update the active map. Preserve fixed structure and evaluate cleared footprints for persistent occupancy. Support read-only pose evaluation while recovery is unresolved. Apply a recovered pose only after session acceptance. Provide a consistent checkpoint of the grid and resumable mapping state."
    responsibilities:
      - "Own live map, pose and mapping state"
      - "Evaluate pose against existing mapped structure"
      - "Prepare checkpoint and map inspection data"
    depends_on:
      - component: RobotInterface
        interaction: "Consume observations and input health"
        style: event
    dependents:
      - component: OperatorTools
        interaction: "Read map and pose for inspection"
      - component: SessionCoordinator
        interaction: "Activate the map and request resumable checkpoints"
      - component: RecoveryController
        interaction: "Evaluate candidate poses against read-only map state"
      - component: ExplorationPlanner
        interaction: "Read active occupancy and pose"
      - component: MotionGate
        interaction: "Read current pose validity"
    external_dependencies:
      - name: "Existing ROS mapping stack"
        kind: other
        purpose: "Baseline integration to evaluate during algorithm selection"
    entities:
      - name: LiveMap
        identifier: liveMapId
        attributes: [liveMapId, mapId, occupancy, mappingState, poseEstimate, observationTime]
        references:
          - entity: NamedMap
            owned_by: MapStore
            relationship: "Live state belongs to the selected named map"
  - name: MapStore
    summary: "Own map names and durable versions."
    behaviour: "Validate map identity and preserve independent maps. A new version becomes visible only after a complete durable commit. Keep the previous valid version recoverable after interruption and surface missing, corrupt, or failed loads and saves. Return only validated version data to the coordinator."
    responsibilities:
      - "Own named-map catalogue"
      - "Commit and recover complete map versions"
    depends_on: []
    dependents:
      - component: SessionCoordinator
        interaction: "Select named map and commit or reload versions"
    external_dependencies:
      - name: "Local filesystem"
        kind: other
        purpose: "Durable storage of map catalogue and versions"
    entities:
      - name: NamedMap
        identifier: mapId
        attributes: [mapId, displayName, currentVersionId]
      - name: MapVersion
        identifier: versionId
        attributes: [versionId, mapId, committedAt, coveredThrough, occupancySnapshot, resumeState]
  - name: ExplorationPlanner
    summary: "Find reachable unknown space and propose obstacle-aware motion."
    behaviour: "Use live obstacles for route blocking and compare clear observations against current traversability. Stop proposing movement when no viable motion exists. Report exploration exhaustion separately from a temporary obstruction, so a blocked route alone cannot finish the session."
    responsibilities:
      - "Select viable exploration targets"
      - "Propose drive commands and report exploration outcomes"
    depends_on:
      - component: MappingEngine
        interaction: "Read active occupancy and pose"
        style: event
      - component: RobotInterface
        interaction: "Read current obstacle observations"
        style: event
    dependents:
      - component: SessionCoordinator
        interaction: "Start or stop exploration and receive completion"
      - component: MotionGate
        interaction: "Consume proposed autonomous commands"
    entities: []
  - name: MotionGate
    summary: "Independently enforce conditions for forwarding drive commands."
    behaviour: "Reject commands for an inactive session, stale commands and invalid prerequisites. Inhibit on fault or revoked authorization, maintain session identity across command handoffs, and keep simulation bumper behavior. Publish the stopped or inhibited state for the coordinator. Treat physical local stopping as an independent layer."
    responsibilities:
      - "Validate motion permission, inputs and command freshness"
      - "Forward bounded authorized motion or request a stop"
    depends_on:
      - component: ExplorationPlanner
        interaction: "Consume proposed autonomous commands"
        style: event
      - component: MappingEngine
        interaction: "Read current pose validity"
        style: event
      - component: RobotInterface
        interaction: "Consume input health and forward approved drive commands"
        style: event
    dependents:
      - component: SessionCoordinator
        interaction: "Arm current session motion or revoke authorization"
    entities:
      - name: MotionAuthorization
        identifier: authorizationId
        attributes: [authorizationId, sessionId, issuedAt, expiresAt, authorizationState]
  - name: RobotInterface
    summary: "Present consistent observations, link health and drive access to laptop logic."
    behaviour: "Identify stale, missing and out-of-order input. In simulation adapt existing observations and use gated output. In the physical profile exchange observations and commands through the ESP32-S3 and WiFi. Keep raw transport details out of mapping and session policy."
    responsibilities:
      - "Adapt simulation and hardware feedback"
      - "Track required-input and link health"
      - "Send gated drive commands"
    depends_on:
      - component: RobotController
        interaction: "Exchange live observations and bounded drive commands over the physical link"
        style: async
    dependents:
      - component: RecoveryController
        interaction: "Observe required input freshness during an attempt"
      - component: MappingEngine
        interaction: "Consume observations and input health"
      - component: ExplorationPlanner
        interaction: "Read current obstacle observations"
      - component: MotionGate
        interaction: "Consume input health and forward approved drive commands"
    external_dependencies:
      - name: "Gazebo and ROS bridge"
        kind: other
        purpose: "Existing simulation data and gated drive path"
      - name: "Local WiFi"
        kind: other
        purpose: "Physical link between controller and off-robot laptop"
    entities: []
  - name: RobotController
    summary: "Acquire physical sensors and enforce local drive stopping."
    behaviour: "Acquire LD14, encoders, IMU and required module data through the ESP32-S3. Reject stale commands and stop drive outputs on command expiry or controller-local faults independently of laptop navigation. Report local health. Prove driver and stopping behavior during later commissioning."
    responsibilities:
      - "Acquire and report robot-side observations"
      - "Apply drive output and enforce local command-loss stop"
    depends_on: []
    dependents:
      - component: RobotInterface
        interaction: "Exchange live observations and bounded drive commands over the physical link"
    external_dependencies:
      - name: "ESP32-S3 peripherals and MKE-M18"
        kind: other
        purpose: "Sensor acquisition and motor output"
    entities: []
  - name: ReleaseVerification
    summary: "Automate reproducible releases and build and test checks."
    behaviour: "Produce identifiable versioned software bundles. Run relevant build, test, and coverage checks. Retain the existing Python coverage denominator and 90 percent floor with branch measurement. Publish commissioning evidence separately from simulation results."
    responsibilities:
      - "Run automated regression and coverage checks"
      - "Prepare versioned bundles and commissioning instructions"
    depends_on: []
    dependents: []
    external_dependencies:
      - name: "Repository CI runtime"
        kind: other
        purpose: "Run build, test and package workflows"
    entities: []
```

## Component Diagram

```mermaid
flowchart LR
    OperatorTools["OperatorTools"]
    SessionCoordinator["SessionCoordinator"]
    RecoveryController["RecoveryController"]
    MappingEngine["MappingEngine"]
    MapStore["MapStore"]
    ExplorationPlanner["ExplorationPlanner"]
    MotionGate["MotionGate"]
    RobotInterface["RobotInterface"]
    RobotController["RobotController"]
    ReleaseVerification["ReleaseVerification"]
    OperatorTools -->|sync| SessionCoordinator
    OperatorTools -->|event| MappingEngine
    SessionCoordinator -->|sync| MapStore
    SessionCoordinator -->|sync| MappingEngine
    SessionCoordinator -->|async| RecoveryController
    SessionCoordinator -->|async| ExplorationPlanner
    SessionCoordinator -->|sync| MotionGate
    RecoveryController -->|sync| MappingEngine
    RecoveryController -->|event| RobotInterface
    MappingEngine -->|event| RobotInterface
    ExplorationPlanner -->|event| MappingEngine
    ExplorationPlanner -->|event| RobotInterface
    MotionGate -->|event| ExplorationPlanner
    MotionGate -->|event| MappingEngine
    MotionGate -->|event| RobotInterface
    RobotInterface -->|async| RobotController
```

Text fallback. The operator tools invoke the session coordinator and observe mapping data. The coordinator calls the map store, mapping engine, recovery controller, exploration planner, and motion gate. Recovery uses map state and input health. The planner reads pose, map, and observations. The motion gate consumes proposed commands, pose validity, and input health before forwarding drive commands. The robot interface adapts Gazebo in simulation and exchanges data with the robot controller over WiFi on hardware. Release verification runs separately.

## Component Summary

| Component | Purpose | Depends On | Dependents | Entities Owned |
| --- | --- | --- | --- | --- |
| OperatorTools | Expose session commands and readable status through existing tools. | SessionCoordinator, MappingEngine | — | — |
| SessionCoordinator | Own the operator-visible mapping session and motion authorization policy. | MapStore, MappingEngine, RecoveryController, ExplorationPlanner, MotionGate | OperatorTools | MappingSession |
| RecoveryController | Own each bounded attempt to locate the stationary robot after charging. | MappingEngine, RobotInterface | SessionCoordinator | RecoveryAttempt |
| MappingEngine | Own live mapping state and pose estimates. | RobotInterface | OperatorTools, SessionCoordinator, RecoveryController, ExplorationPlanner, MotionGate | LiveMap |
| MapStore | Own map names and durable versions. | — | SessionCoordinator | NamedMap, MapVersion |
| ExplorationPlanner | Find reachable unknown space and propose obstacle-aware motion. | MappingEngine, RobotInterface | SessionCoordinator, MotionGate | — |
| MotionGate | Independently enforce conditions for forwarding drive commands. | ExplorationPlanner, MappingEngine, RobotInterface | SessionCoordinator | MotionAuthorization |
| RobotInterface | Present consistent observations, link health and drive access to laptop logic. | RobotController | RecoveryController, MappingEngine, ExplorationPlanner, MotionGate | — |
| RobotController | Acquire physical sensors and enforce local drive stopping. | — | RobotInterface | — |
| ReleaseVerification | Automate reproducible releases and build and test checks. | — | — | — |

## Entity Ownership

| Entity | Owning Component | Identifier | Attributes | References |
| --- | --- | --- | --- | --- |
| MappingSession | SessionCoordinator | sessionId | sessionId, mapId, phase, resumeRequired, faultReason, lastCommittedVersionId | NamedMap, MapVersion |
| RecoveryAttempt | RecoveryController | attemptId | attemptId, sessionId, mapId, startedAt, deadline, outcome, candidatePose | NamedMap |
| LiveMap | MappingEngine | liveMapId | liveMapId, mapId, occupancy, mappingState, poseEstimate, observationTime | NamedMap |
| NamedMap | MapStore | mapId | mapId, displayName, currentVersionId | — |
| MapVersion | MapStore | versionId | versionId, mapId, committedAt, coveredThrough, occupancySnapshot, resumeState | — |
| MotionAuthorization | MotionGate | authorizationId | authorizationId, sessionId, issuedAt, expiresAt, authorizationState | — |

## External Dependencies

| Component | Dependency | Kind | Purpose |
| --- | --- | --- | --- |
| OperatorTools | ROS 2 CLI and RViz | other | Existing operator and map inspection surfaces |
| MappingEngine | Existing ROS mapping stack | other | Baseline integration to evaluate during algorithm selection |
| MapStore | Local filesystem | other | Durable storage of map catalogue and versions |
| RobotInterface | Gazebo and ROS bridge | other | Existing simulation data and gated drive path |
| RobotInterface | Local WiFi | other | Physical link between controller and off-robot laptop |
| RobotController | ESP32-S3 peripherals and MKE-M18 | other | Sensor acquisition and motor output |
| ReleaseVerification | Repository CI runtime | other | Run build, test and package workflows |

## Rationale

| Component | Boundary rationale |
| --- | --- |
| OperatorTools | Keeps operator commands and display independent of control policy. |
| SessionCoordinator | Owns the session lifecycle and decides when the planner and gate may run. |
| RecoveryController | Recovery attempts have their own deadline and cancellation rules. |
| MappingEngine | Owns live state while storage retains durable generations. |
| MapStore | Changes in route selection and temporary blockage are distinct from map persistence. |
| ExplorationPlanner | Motion authorization remains independently enforceable. |
| MotionGate | Isolates hardware and simulator feedback contracts. |
| RobotInterface | Maintains local stopping when the laptop or link is unavailable. |
| RobotController | Versioned delivery and automated checks run independently of sessions. |
| ReleaseVerification |  |

The owner chose separate recovery attempt ownership and a dedicated map store in the [confirmed design answers](domain-design-questions.md). The [decision records](decisions.md) capture those choices and the alternatives.

## Sources

- [Requirements](../requirements-analysis/requirements.md) and [user stories](../user-stories/stories.md)
- [Existing architecture](../../../../codekb/auto-mobile-robot/architecture.md) and [component inventory](../../../../codekb/auto-mobile-robot/component-inventory.md)
- [Team practices](../practices-discovery/team-practices.md)
