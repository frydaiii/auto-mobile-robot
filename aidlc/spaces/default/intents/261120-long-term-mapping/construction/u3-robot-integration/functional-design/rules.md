# U3 Robot Integration Business Rules

```yaml
rules:
  - id: BR1.1
    statement: "Fail closed on physical profile startup and C2 adapter composition"
    category: "validation"
    applies_to: "RobotInterface"
    trigger: "physical profile launch, retry, or restart"
    logic: "IF the physical adapter is missing, C1/C2 version is incompatible, peer identity or profile configuration is invalid, or startup times out THEN fail closed in the stopped state, report the profile and cause, and grant no drive authority; operator may fix the cause and retry startup."
    violation: "Remain stopped with no active link session or motion permission."
    source: ["FR7", "FR9", "NFR7"]
  - id: BR1.2
    statement: "Acquire and forward all required baseline physical sensors over local WiFi with laptop-clock freshness validation"
    category: "policy"
    applies_to: "RobotController / RobotInterface"
    trigger: "active physical link session"
    logic: "IF the ESP32-S3 acquires required baseline streams (LD14 lidar, wheel_feedback encoders, MPU6050 imu) and any optional profile_module THEN stamp each frame with connectionEpoch, strictly increasing per-stream sequence, and controller monotonic sampledAt; the laptop adapter evaluates freshness on its own monotonic receive clock (and mapped source-age offset once calibrated within the epoch) without direct cross-clock comparison."
    violation: "Drop malformed, wrong-epoch, duplicate, or out-of-order frames and update requiredStreams[].status to invalid or stale."
    source: ["FR9", "NFR7"]
  - id: BR2.1
    statement: "Stop, inhibit, and emit monotonic C1 fault events on missing, stale, or invalid inputs or link loss"
    category: "constraint"
    applies_to: "RobotInterface / RobotController"
    trigger: "observation timeout, invalid sensor frame, WiFi link loss, or C3 controller fault"
    logic: "IF any required baseline stream or the WiFi link becomes missing, stale, or invalid, or a C3 fault arrives during motion THEN revoke active actuation, transition to inhibited, assign the next monotonic faultId within gateEpoch, retain the PhysicalInhibitionEvent in unresolvedEvents, and map C1 drive attempts to rejected-invalid, rejected-stale, or inhibited as applicable."
    violation: "Keep motor outputs at zero and retain unresolvedEvents until exact (gateEpoch, faultId) acknowledgement."
    source: ["FR7", "FR9"]
  - id: BR2.2
    statement: "Enforce independent controller-local stopping and bounded drive-window renewal"
    category: "constraint"
    applies_to: "RobotController / RobotInterface"
    trigger: "drivePermission renewal, drive command arrival, watchdog expiry, or local peripheral fault"
    logic: "IF an authorized session continues exploring THEN the laptop requests successor ControllerDriveWindow grants before the current relative window duration elapses; RobotController enforces its own monotonic clock, strictly increasing drive sequence per window, and local watchdog, commanding zero MKE-M18 output immediately on expiry, invalid sequence, or local fault independently of laptop state."
    violation: "Hardware drive stays stopped; delayed or repeated commands cannot refresh the watchdog or reactivate an expired window."
    source: ["FR7", "FR9"]
  - id: BR2.3
    statement: "Retain fault latch across link recovery with idempotent exact acknowledgement and explicit U2 resume"
    category: "authorization"
    applies_to: "RobotInterface / RobotController"
    trigger: "WiFi reconnect, consumer resynchronization, fault acknowledgement, or resume request"
    logic: "IF WiFi or sensor traffic recovers THEN mint a fresh connectionEpoch, invalidate all prior drive windows, and remain inhibited; treat repeated events and acknowledgements idempotently, ignore cross-epoch acknowledgements, support full state and unresolvedEvents resynchronization, and admit a fresh drivePermission only after exact (gateEpoch, faultId) acknowledgement and a fresh U2 authorization issued after U2 validates explicit resume, pose, and map state."
    violation: "Reject delayed, replayed, or prior-epoch commands and grants; restored traffic or acknowledgement alone never starts motion."
    source: ["FR7", "FR8"]
  - id: BR3.1
    statement: "Record C6 evidence with separate software-fixture and supervised physical-robot commissioning outcomes"
    category: "policy"
    applies_to: "RobotInterface / CommissioningRecord"
    trigger: "verification or release evidence recording"
    logic: "IF physical-profile and physical-link checks pass on software fixtures THEN record C6 fields (check, profile, environment=software-fixture, sourceRevision, interfaceVersions, outcome=passed) and mark hardware stopping, motor drive, and real-WiFi checks as pending-physical-check until verified during supervised commissioning on the listed robot."
    violation: "Block any claim of physical readiness that relies solely on simulation or software fixture evidence."
    source: ["FR7", "FR9", "FR10"]
```

| Rule | Behavior |
| --- | --- |
| BR1.1 | Fail closed on physical profile startup and C2 adapter composition |
| BR1.2 | Acquire and forward all required baseline physical sensors over local WiFi with laptop-clock freshness validation |
| BR2.1 | Stop, inhibit, and emit monotonic C1 fault events on missing, stale, or invalid inputs or link loss |
| BR2.2 | Enforce independent controller-local stopping and bounded drive-window renewal |
| BR2.3 | Retain fault latch across link recovery with idempotent exact acknowledgement and explicit U2 resume |
| BR3.1 | Record C6 evidence with separate software-fixture and supervised physical-robot commissioning outcomes |

## Sources

- [Requirements](../../../inception/requirements-analysis/requirements.md) and [user stories](../../../inception/user-stories/stories.md)
- [Unit of work](../../../inception/units-generation/unit-of-work.md) and [story map](../../../inception/units-generation/unit-of-work-story-map.md)
- [Contracts C1, C2, C3, and C6](../../../inception/contract-design/contract-summary.md)
