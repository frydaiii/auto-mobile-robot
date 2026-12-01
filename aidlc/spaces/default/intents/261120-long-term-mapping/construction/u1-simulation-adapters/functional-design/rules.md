# U1 Simulation Adapter Rules

```yaml
rules:
  - id: BR1.1
    category: validation
    applies_to: Observation
    trigger: Feedback arrives or an input deadline elapses
    statement: Consumers receive only accepted observations and authoritative stream health.
    logic: If epoch, sequence, frame, payload, or freshness validation fails, discard the sample. If required input is missing, stale, or invalid, report its health and inhibit autonomous forwarding.
    violation: Report the affected stream and cause without treating the input as fresh.
    source: [FR4, FR7]
  - id: BR1.2
    category: authorization
    applies_to: GateState
    trigger: Mode switch or drive request
    statement: The gate is the sole actuator writer and allows one selected command source.
    logic: If a switch starts, revoke forwarding, discard queued commands and request stop. Commit the new generation only after stopped motion is confirmed. Accept only commands stamped at production with the current epoch, generation and selected source. Require U2 authorization for autonomous mode.
    violation: Keep stopped on timeout or uncertain feedback. Reject overlap and stale commands.
    source: [FR1, FR7]
  - id: BR1.3
    category: policy
    applies_to: FaultEvent
    trigger: Inhibition, recovery, or acknowledgement
    statement: An autonomous fault stays latched through data recovery.
    logic: If sensor loss or unexpected control loss invalidates autonomous motion, advance the fault ID, revoke permission and retain the event before notifying the coordinator. Require explicit resume bound to the current gate epoch and latest fault, plus current inputs and U2 authorization. Treat acknowledgement as delivery only.
    violation: Reject old or unobserved fault authorizations and stay stopped after data recovers.
    source: [FR7]
  - id: BR1.4
    category: authorization
    applies_to: GateState
    trigger: Autonomous forwarding check
    statement: A route proposal alone cannot authorize motion.
    logic: If U2 withdraws authorization or explicitly reports no viable motion, stop normally. If expected control traffic expires or becomes unavailable without an intentional stop, apply BR1.3. Keep current simulated bumper behavior active.
    violation: Stop the actuator path and expose the reason.
    source: [FR1, FR4, FR7]
```

| Rule | Verification focus |
| --- | --- |
| BR1.1 | Valid, missing, stale, malformed, and out-of-order feedback |
| BR1.2 | Mode transition with concurrent commands, old input, and stop confirmation timeout |
| BR1.3 | A delayed or missed fault followed by charging recovery and deliberate explicit resume |
| BR1.4 | Stop when a proposal is blocked, revoked, or expired |
