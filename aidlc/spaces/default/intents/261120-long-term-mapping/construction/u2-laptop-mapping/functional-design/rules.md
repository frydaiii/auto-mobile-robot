# U2 Laptop Mapping Rules

```yaml
rules:
  - id: BR1.1
    statement: "Select or create exactly one named map"
    category: "validation"
    applies_to: "OperatorTools / MapStore"
    trigger: "create or select"
    logic: "If the request repeats its ID and payload in the same runtime, return its prior disposition. If a create name exists or a selection is unknown, reject without switching or writing any map. Serialize selection against saves and invalidate old session work before switching."
    violation: "Report the affected map and reason. Preserve the previous selection and catalogue."
    source: ["FR2","FR8"]
  - id: BR1.2
    statement: "Explore reachable unknown indoor space when enabled"
    category: "policy"
    applies_to: "SessionCoordinator / ExplorationPlanner"
    trigger: "start or active exploration"
    logic: "If the current map and motion prerequisites are valid, explore reachable frontiers. If fresh consistent evidence establishes exhaustion, initiate stopped completion. A temporarily blocked route alone calls for waiting or replanning."
    violation: "Stay stopped when no safe proposal can be produced. Distinguish waiting from exhaustion."
    source: ["FR1","FR4","NFR1"]
  - id: BR1.3
    statement: "Revoke motion before terminal save"
    category: "constraint"
    applies_to: "SessionCoordinator / MotionGate"
    trigger: "pause, stop or exhaustion"
    logic: "If a terminal transition starts, cancel proposals and revoke permission before capturing or waiting for storage. Publish successful paused, stopped or completed status when the corresponding latest snapshot is durable."
    violation: "Remain stopped and report save-failed with map and prior committed version."
    source: ["FR1","FR3","FR8"]
  - id: BR2.1
    statement: "Commit and reload a matched map version"
    category: "validation"
    applies_to: "MappingEngine / MapStore"
    trigger: "capture, commit or load"
    logic: "If the capture pair covers the same map and watermark, publish it as one durable generation. Reload only a validated committed pair for the selected identity. Preserve prior coverage and publish the selected live view after validation."
    violation: "Retain the prior valid committed generation. Report load-failed or save-failed while stopped."
    source: ["FR2","FR3","FR8","NFR2"]
  - id: BR2.2
    statement: "Bound progress loss using the durable watermark"
    category: "constraint"
    applies_to: "SessionCoordinator / MapStore"
    trigger: "periodic checkpoint or restart"
    logic: "If mapping accepts progress, schedule commits with headroom for capture and durable publication within the 60-second loss budget. Measure against the last durable capture watermark. Stop advancing mapping before the budget is exhausted if persistence falls behind."
    violation: "Revoke motion and surface checkpoint failure. Preserve the last valid commit."
    source: ["FR3","FR7","NFR3"]
  - id: BR3.1
    statement: "Avoid current route obstructions"
    category: "policy"
    applies_to: "ExplorationPlanner / MotionGate"
    trigger: "fresh obstacle observation or blocked route"
    logic: "If an obstacle obstructs the proposed path, withdraw the proposal. Admit only a clear alternative using fresh data, or wait stopped and reassess when conditions change."
    violation: "Inhibit the obstructed proposal and show waiting or input fault as applicable."
    source: ["FR4","FR7"]
  - id: BR3.2
    statement: "Persist observed clearing while preserving fixed walls"
    category: "calculation"
    applies_to: "MappingEngine / ExplorationPlanner"
    trigger: "clear reobservation of a previously blocked footprint"
    logic: "If reliable observations support free space with valid pose and consistent fixed geometry, update persistent occupancy. Derive usable routes from that occupancy and current obstacles. Verify the cleaned footprint survives reload and overlapping walls agree within 0.15 m."
    violation: "Keep unsupported cells unknown or occupied. Fail acceptance if the loaded state regenerates the temporary occupancy or wall alignment exceeds tolerance."
    source: ["FR5","NFR4"]
  - id: BR4.1
    statement: "Recover while stationary within one deadline"
    category: "constraint"
    applies_to: "RecoveryController / MappingEngine"
    trigger: "return with fresh required observations"
    logic: "If an attempt is active, examine fresh observations on the selected map. Accept only an unambiguous, current, reliable result before deadline and apply that pose before any new permission. Keep checking ambiguous poses within the original window."
    violation: "Cancel on invalidation or a data fault. Report localization-failed at deadline and preserve the map."
    source: ["FR6","FR7","FR8","NFR5"]
  - id: BR4.2
    statement: "Latch unexpected motion inhibition until explicit resume"
    category: "authorization"
    applies_to: "MotionGate / SessionCoordinator"
    trigger: "unhealthy data, lost control, or unexpected expiry"
    logic: "If current required data, control, or permission becomes invalid during autonomous forwarding, stop and latch. Resynchronize unresolved faults and acknowledge only the recorded exact event. Require explicit resume, cleared faults, fresh required data, valid localization and fresh authorization before moving."
    violation: "Reject stale commands or grants. Fresh traffic and acknowledgements alone cannot restore motion."
    source: ["FR7","FR8"]
  - id: BR4.3
    statement: "Expose scoped status and recoverable failures"
    category: "policy"
    applies_to: "OperatorTools / SessionCoordinator"
    trigger: "command acknowledgement, status or visualization"
    logic: "If a command arrives, acknowledge the request separately from the eventual result. Expose the selected map, phase, motion state, resume latch, fault and last commit. Block resume while a relevant load or save failure remains unresolved."
    violation: "Report the current stop reason and keep motion inhibited."
    source: ["FR3","FR7","FR8","NFR7"]
```

| Rule | Behavior |
| --- | --- |
| BR1.1 | Select or create exactly one named map |
| BR1.2 | Explore reachable unknown indoor space when enabled |
| BR1.3 | Revoke motion before terminal save |
| BR2.1 | Commit and reload a matched map version |
| BR2.2 | Bound progress loss using the durable watermark |
| BR3.1 | Avoid current route obstructions |
| BR3.2 | Persist observed clearing while preserving fixed walls |
| BR4.1 | Recover while stationary within one deadline |
| BR4.2 | Latch unexpected motion inhibition until explicit resume |
| BR4.3 | Expose scoped status and recoverable failures |

## Sources

- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [acceptance criteria](../../../inception/user-stories/stories.md)
- [Robot and operator contracts](../../../inception/contract-design/contract-summary.md) and [U2 decisions](functional-design-questions.md)
