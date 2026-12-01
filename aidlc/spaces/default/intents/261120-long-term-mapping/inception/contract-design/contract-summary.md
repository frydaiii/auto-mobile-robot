# Long-Term 2D Mapping Contract Summary

## Contracts

| # | Provider Unit | Consumer | Mechanism | Owner |
| --- | --- | --- | --- | --- |
| C1 | U1 Simulation adapters | U2 Laptop mapping and U3 Robot integration | Shared robot interface and conformance fixtures | U1 |
| C2 | U2 Laptop mapping | U3 Robot integration | Explicit adapter injection at launch | U2 owns the interface. U3 owns physical composition. |
| C3 | U3 Robot integration | U3 physical laptop adapter and ESP32-S3 controller | Local WiFi messages | U3 |
| C4 | U1 Simulation adapters | U4 Release packaging | Simulation adapter build and verification inputs | U1 supplies inputs. U4 owns the manifest. |
| C5 | U2 Laptop mapping | U4 Release packaging | Laptop profile build, launch, and verification inputs | U2 supplies inputs. U4 owns the manifest. |
| C6 | U3 Robot integration | U4 Release packaging | Physical profile and firmware build, launch, and verification inputs | U3 supplies inputs. U4 owns the manifest. |
| C7 | U2 Laptop mapping | External: project owner operating the robot | Existing ROS CLI and RViz surfaces | U2 |

## C1. Shared robot interface

U1 defines the interface, simulation adapter, and common conformance fixture. U3 implements the same observations, health, and gated drive semantics. U2 retains session authority and uses the selected profile's gate as the sole writer on its actuator path. Simulation keeps its existing manual entry point and bumper behavior. The physical controller applies its own local stopping checks.

```yaml
contract: robot-interface
version: 1.0
observations:
  envelope:
    sourceEpoch: opaque-id
    stream: lidar | wheel_feedback | imu | profile_module
    sequence: nonnegative-integer
    sampledAt: source-clock-timestamp
    frameId: string
    payload: typed-by-stream
  units: SI
  acceptance: current epoch, increasing per-stream sequence, valid frame and values, within profile freshness bounds
health:
  fields: [sourceEpoch, linkState, requiredStreams]
  requiredStreamFields: [stream, status, lastAcceptedSequence, cause]
  streamStatus: fresh | missing | stale | invalid
drive:
  commandFields: [sessionId, authorizationId, sequence, linearMps, angularRadps, validUntil]
  results: accepted-for-forwarding | rejected-invalid | rejected-stale | inhibited
  safeDefault: stopped
  expiryClock: local monotonic clock on the command producer and receiving gate
inhibition:
  eventFields: [gateEpoch, faultId, sessionId, cause, detectedAt]
  stateFields: [gateEpoch, motionState, activeCause, unresolvedEvents]
  ackFields: [gateEpoch, faultId]
  stateValues: stopped | authorized | inhibited
```

The gate stops on lost or invalid required input, locally invalid motion permission, or stale commands. It records a fault before notifying the coordinator and retains the unresolved event until the coordinator records observation and acknowledges its exact `(gateEpoch, faultId)`. IDs increase within an epoch. A repeated event or acknowledgement is idempotent. An acknowledgement from a different epoch has no effect. Consumers resynchronize from the current state and outstanding events after subscribing, reconnecting, or detecting a gap. An acknowledgement clears delivery state only. Fault detection, revocation, and stopping proceed independently of delivery, acknowledgement, or saving.

The coordinator latches explicit resume when it observes a data fault. A restored link or stream alone leaves motion inhibited. A resume must establish current health and valid localization before granting a fresh authorization. The gate rejects older authorizations and rechecks inputs at arming and while forwarding. A gate restart starts stopped with a fresh epoch. An unknown epoch or status timeout revokes the current permission and requires explicit resume. Velocity commands are never replayed after expiry.

Verification covers fresh, missing, stale, invalid, duplicate, and out-of-order samples, missed event delivery followed by resynchronization, stale acknowledgement, a fault clearing before observation, and recovery without automatic motion. Separate simulation regression checks cover the manual entry point and simulated bumpers.

## C2. Physical profile composition

U3 supplies the physical entry point and injects its adapter into the service through U2's launch interface. The adapter satisfies C1. This preserves U3's dependency on U2 and lets U2 build and run its simulation profile with U1 alone.

```yaml
contract: laptop-profile
version: 1.0
inputs:
  profileId: simulation | physical
  robotInterfaceVersion: semver
  adapter: explicit-implementation
  profileConfig: validated-profile-settings
startup:
  success: started-stopped
  failures: [missing-adapter, incompatible-version, invalid-config, adapter-unavailable]
  failureState: stopped
shutdown:
  actions: [revoke-motion, request-stop, close-adapter]
```

Physical startup fails closed on missing, incompatible, or unusable inputs. Initialization has a bounded timeout and reports the profile and failure. An operator may retry initialization after fixing the cause. Restart starts stopped and requires fresh runtime state. A current relocalization result must match the active attempt, session, and selected map before the mapping engine applies it and the gate considers motion. During a data fault the coordinator cancels active recovery. A late result cannot clear the resume latch. The physical-profile fixture exercises composition, startup failures, restart, and the fault-to-resume path without requiring the robot.

## C3. Laptop and ESP32-S3 transport

U3 owns both endpoints and translates transport into C1 observations, link health, and drive status. The link carries robot-local observations from the LD14, encoders, IMU, and other required modules. It returns bounded authorized motion commands. Exact framing and the authenticated peer-binding mechanism are deferred to U3 design.

```yaml
contract: physical-link
version: 1.0
header: [protocolVersion, connectionEpoch, sequence, messageKind]
messages:
  hello: [peerIdentity, supportedVersions, controllerEpoch]
  observation: [stream, sampledAt, frameId, payload]
  controllerHealth: [controllerEpoch, moduleHealth, driveState, cause]
  drivePermission: [sessionId, authorizationId, controllerIssuedWindowId]
  drive: [sessionId, authorizationId, controllerIssuedWindowId, linearMps, angularRadps]
  stop: [sessionId, authorizationId]
driveRules:
  acceptance: bound peer, current connection and authorization, increasing sequence, current unexpired controller-issued window
  clockAuthority: controller-local monotonic clock for windows and watchdog expiry
  faults: [incompatible-peer, malformed-message, stale-command, required-input-loss, command-timeout, controller-fault]
  safeDefault: stopped
```

Each controller-issued window has a controller-local deadline. The controller starts its local watchdog only on accepted fresh commands and caps actuation by the current window and authorization. Delayed or repeated commands cannot refresh the watchdog. Local input or controller faults invalidate motion independently of laptop state. Reconnection invalidates previous connection and authorization state and starts stopped. A stale or invalid frame never grants motion. Software fixtures verify loss, delay, duplication, and reconnection. Evidence from the listed robot is needed for WiFi behavior, sensor timing, and stopping performance.

## C4–C6. Build, verification, and release inputs

U4 consumes explicit versioned inputs from each provider. It builds from a recorded revision, runs required CI checks, and publishes identifiable artifacts and evidence. Each row below defines the provider-specific payload of the shared release input schema.

```yaml
contract: release-input
version: 1.0
required: [unit, sourceRevision, profile, toolchain, interfaceVersions, buildEntry, verificationEntries, outputs, evidence]
entries:
  C4:
    unit: U1
    profile: simulation
    outputs: [simulation-adapter, deterministic-test-adapter]
    verificationEntries: [shared-interface-conformance, manual-simulation-regression, simulated-bumper-regression]
  C5:
    unit: U2
    profile: simulation
    outputs: [laptop-service, simulation-entry-point, operator-instructions]
    verificationEntries: [integrated-mapping, application-python-coverage]
  C6:
    unit: U3
    profile: physical
    outputs: [physical-adapter, physical-entry-point, firmware, commissioning-instructions]
    verificationEntries: [physical-profile-fixture, physical-link-fixture]
evidenceFields: [check, profile, environment, sourceRevision, interfaceVersions, outcome]
outcomes: passed | failed | pending-physical-check
```

U4 rejects missing inputs, incompatible versions, failed required checks, and software verification timeouts. Retrying a transient CI failure uses the same revision and inputs. A failed run does not replace a published bundle. The release records manifest and artifact digests and keeps the 90% application Python coverage floor with branch measurement on the existing denominator. Hardware commissioning remains operator-controlled and is identified separately in release evidence.

## C7. Operator interface

The operator uses the existing command-line and map visualization tools. Session commands acknowledge request handling separately from the eventual session result. Map inspection is scoped to the selected map.

```yaml
contract: operator-tools
version: 1.0
commands: [create-map, select-map, start, resume, pause, stop, inspect-map, status]
request: [requestId, command, mapSelector]
acknowledgement: [requestId, disposition, reason]
disposition: accepted | rejected
sessionStatus: [sessionId, mapId, phase, motionState, resumeRequired, faultReason, lastCommittedVersionId]
outcomes: [running, paused, stopped, completed, localization-failed, communication-fault, sensor-fault, load-failed, save-failed]
visualization: [mapId, occupancy, frameId, pose, poseValidity]
```

Map creation and selection reject duplicate and unknown names respectively. A retry with the same request ID and payload within the current service instance returns the earlier disposition without repeating the operation. A conflicting reuse is rejected. After a timeout the operator checks status before resubmitting. Pause, stop, and exploration completion revoke motion before saving. A normal save or completion is successful only once the named map version is durable. A failed or interrupted save leaves the prior valid version recoverable. After a normal charging interruption, motion can resume automatically only on a current successful recovery and valid motion prerequisites. The explicit-resume requirement still applies after any data fault. The recovery episode, including retries, is bounded to 60 seconds from its start with fresh required data.

## Contract Ownership Rules

- U1 owns C1 and its fixture. U2 owns C2 and C7. U3 owns C3 and the physical composition consuming C2. U4 owns the shared release manifest with the named providers responsible for their entries.
- Compatible additions use a minor version and optional fields with safe defaults. Consumers may ignore unknown optional fields. Required field removal, changed meaning or units, and stricter mandatory behavior require a major version and agreement from the owner and affected consumers. Unknown command kinds and incompatible major versions fail closed.
- **Physical composition decision (Q1 A).** Explicit U3 composition keeps the U2 simulation independently buildable and makes profile selection visible to the operator. A U2-owned discovery plugin was considered. Discovery would centralize startup, with additional plugin selection and compatibility failure modes.
- **Inhibition reporting decision (Q2 A).** An event plus readable state gives timely notice and resynchronization. The acknowledgement path and retained state add implementation and test work. Health updates carrying a latched fault were considered. They would simplify the interface and couple notification latency to the health update schedule. Acknowledgement never grants motion.

## Open Questions

| Contract | Question | Blocks |
| --- | --- | --- |
| C1, C3 | Define per-stream freshness, event reporting and watchdog bounds, wire framing, peer authentication, and clock mapping for observation timestamps. Measure them under the combined workload. | U1/U3 profile conformance and physical commissioning |
| C2, C7 | Define current-pose acceptance criteria, representative layouts and fixtures, and the checkpoint cadence and commit budget for the 60-second durable progress-loss target. | U2 detailed design and integrated acceptance |
| C4–C6 | Select bundle format, toolchains and CI entry commands, and record outstanding hardware commissioning checks. | U4 delivery implementation |

## Requirements Traceability

| Requirement | Contract and verification |
| --- | --- |
| FR1, FR2, FR3, FR8 | C2 and C7 cover runtime composition, named-map commands, durable terminal outcomes, and operator status. |
| FR4, FR5, NFR4 | C1 supplies fresh observations and C5 carries integrated evidence. Verify avoidance independently from persisted clearing and verify fixed-wall agreement within 0.15 m after reload. |
| FR6, NFR5 | C1, C2, and C7 constrain recovery to current pose and inputs, with stopped behavior on failure and a 60-second episode bound. |
| FR7, FR9 | C1–C3 cover fault observation, explicit resume, transport and local stop. C6 carries fixture evidence, with robot stopping pending commissioning. |
| FR10, NFR6 | C4–C6 cover release evidence, existing regressions, TDD evidence, CI, and coverage. |
| NFR1, NFR2, NFR3 | C5 carries checks for the 100 m² and two-hour envelope, three save/restart/resume cycles, and interrupted-save recovery within the 60-second loss bound under the agreed workload. |
| NFR7 | C3 and C7 cover local operation and operator status. Verify integrated use with external service access disabled. |

## Sources

- [Confirmed Contract Design answers](contract-design-questions.md)
- [Units of Work](../units-generation/unit-of-work.md) and [dependency graph](../units-generation/unit-of-work-dependency.md)
- [Component catalogue](../domain-design/components.md) and [requirements](../requirements-analysis/requirements.md)
