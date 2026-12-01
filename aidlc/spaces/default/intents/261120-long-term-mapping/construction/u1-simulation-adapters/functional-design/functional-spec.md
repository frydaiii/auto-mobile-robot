# U1 Simulation Adapter Functional Specification

U1 implements the observation, health, and gated-drive contribution to US1.2 and US3.1. U2 owns exploration, route selection, session completion, and saving. The existing manual simulator remains runnable without U2. [Stories](../../../inception/user-stories/stories.md) · [Unit assignment](../../../inception/units-generation/unit-of-work-story-map.md)

## Feedback workflow

1. Start stopped and report every required stream as missing until it supplies valid feedback.
2. Validate the stream, payload, frame, current source epoch, increasing sequence, and freshness. An older or duplicate sample does not replace the accepted sample or refresh its age.
3. Forward accepted observations and report explicit per-stream health. Required data loss stops autonomous drive independently of session or storage progress.
4. On a source reset, invalidate prior freshness and require new data. A paused simulation must not extend a drive command's life. Use the gate's monotonic clock for drive expiry and use the profile's clock mapping to validate observation age.

## Manual and autonomous handover

1. On an explicit mode request, the gate serializes the handover, revokes the previous permission, clears pending drive, and issues stopped output. Reject competing switch requests while the handover is pending.
2. Wait for current stationary feedback following the stop request. Old, missing, or invalid feedback is insufficient. A timeout leaves the gate stopped and reports a failure. A new request can retry after feedback recovers.
3. Commit the target mode and a new generation only after stop confirmation. The selected source receives the committed epoch and generation and stamps each command before enqueueing it. The mode-enabled gate input requires that stamp at admission and never retroactively stamps queued commands. Reject old epochs, old generations, other modes, duplicate or decreasing sequence numbers, and expired commands. Enforce this on both producers in a mode-enabled launch. The existing standalone manual launch retains its current command path.
4. Keep existing simulated bumper behavior. Mode switching never clears an unresolved autonomous fault or accepts older authorizations.

## Fault and rearming workflow

1. When required sensor data fails or expected control traffic stops or expires unexpectedly, the gate stops, revokes forwarding, and latches the fault locally before asynchronous delivery. An intentional stop, explicit no-motion decision, or permission revocation stops normally. Reconnecting consumers read current state and unresolved events. Traffic recovery alone cannot unlatch a control fault.
2. Acknowledgement of the exact epoch and ID confirms delivery only. The gate serializes fault creation and arming so charging recovery cannot authorize drive across an unobserved or newer fault.
3. After a data fault, reject autonomous arming unless the coordinator observed the latest fault and submits explicit operator resume for that exact epoch and fault ID, with current inputs and valid U2 localization and authorization. Recheck these prerequisites at forwarding time. A fault detected before commit invalidates the request.

## Gate transitions

| From | Trigger | To |
| --- | --- | --- |
| Stopped or forwarding | Switch request | Transitioning, with stopped output |
| Transitioning | Fresh stationary confirmation | Stopped in the new mode, with any autonomous fault latch retained |
| Transitioning | Stop confirmation timeout | Switch failed, with stopped output and a reported error |
| Switch failed or inhibited | Fresh explicit switch request | Transitioning, with any autonomous fault latch retained |
| Stopped | Fresh selected-source drive and valid prerequisites, including a clear latch and current U2 authorization for autonomous mode | Forwarding |
| Forwarding | Intentional stop, authorization revocation, or explicit no viable proposal | Stopped |
| Autonomous operation | Required sensor fault or unexpected control loss or expiry | Inhibited, with a latched fault |
| Stopped or inhibited in autonomous mode | Current fault-aware explicit resume and valid inputs | Stopped with latch cleared and eligible for fresh authorized commands |

A transition timeout permits a fresh switch request, with forwarding disabled until confirmed stopped. A fault during handover cancels that request and keeps the output stopped. Manual mode retains its own safety checks. Switching back to autonomous cannot bypass a retained fault latch.

## Entity relationships

```mermaid
erDiagram
    GATE_STATE ||--o{ FAULT_EVENT : records
    GATE_STATE ||--o{ OBSERVATION : checks
```

Text fallback. The selected gate checks incoming observations and records zero or more fault events.

## Rules and evidence

BR1.1 validates observations, BR1.2 enforces handover, BR1.3 latches autonomous faults, and BR1.4 checks the selected drive source continuously. Use one deterministic fixture with controllable clock, feedback ordering, drive commands, and fault delivery. Exercise a stopped switch, a delayed command after switching away and back, stop confirmation timeout and retry, and a sensor or control fault that recovers before the coordinator reads it. Verify recovered commands and charging recovery keep the gate stopped until current explicit resume. U2 verifies two-hour endurance, session completion and persistence, and integrated obstacle avoidance. Freshness and stop-confirmation timing remain inputs from NFR design.

[U1 scope](../../../inception/units-generation/unit-of-work.md) · [Requirements](../../../inception/requirements-analysis/requirements.md) · [Component catalogue](../../../inception/domain-design/components.md) · [Contract summary](../../../inception/contract-design/contract-summary.md) · [Selected handover](functional-design-questions.md)
