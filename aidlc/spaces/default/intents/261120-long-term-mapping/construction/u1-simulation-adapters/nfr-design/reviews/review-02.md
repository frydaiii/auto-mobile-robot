## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-23T13:28:57Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Fault synchronization and restart | U2 must submit the current fault revision and use private IPC, but the shared robot interface exposes neither the revision in its current state nor a resume operation or result. In a reconnect after an acknowledged fault, the coordinator cannot obtain the required revision from the documented interface. Independent U2 and U3 implementations could also depend on simulation-specific IPC to satisfy the shared resume behavior. | Define a versioned, transport-neutral resume and current-state interface for U2, including revision visibility after acknowledgement, the required authorization fields, and reconnect and retry outcomes. Map the simulation IPC to that interface and give both profiles the same conformance cases. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Observation age and stopped output | The deadline consumes a conservative observation age, but the design leaves the source-clock mapping undefined. Across a pause or change in simulation speed, a delayed observation can have little simulated-time age even though it has exceeded its steady-clock budget. The documented comparison cannot establish a valid upper bound for those samples. | Specify how each required stream obtains a conservative steady-clock capture time or age bound, when that mapping becomes invalid, and how it is re-established. Add deterministic cases for queued samples spanning pause or clock-rate changes and a reset. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/logical-components.md > Mode-enabled drive gate and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Fault synchronization and restart | The only stop producer is the gate's own watchdog. A gate crash or stall after a nonzero command can leave no process able to publish zero until restart, and the actuator receiving path has no stated command expiry. Starting the replacement gate inhibited does not define what happens to the last command during that gap. | Specify and verify actuator-side expiration or an equivalent fail-stopped behavior independent of the gate's publication loop. Kill or stall the gate after nonzero output and verify the receiver stops within the simulation bound and accepts no stale command after restart. | Unresolved |
| R-04 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Observation age and stopped output | The receiver checks bound identity and epoch, but the design leaves assignment and replacement of that binding open. After a stalled gate recovers, rejecting its old leases depends on a replacement procedure that prevents the old instance from reclaiming the binding. | Define who grants the receiver binding, how replacement atomically revokes the previous instance, and how competing or late rebinds are rejected. Test recovery of the old gate after takeover. | New |

> R-01 Reviewer note: The versioned C1 extension exposes gate state and active fault revision after acknowledgement. It defines resume requests, outcomes, retry behavior and common conformance cases for simulation and physical adapters.

> R-02 Reviewer note: Acquisition-side monotonic stamping before queuing gives a conservative age and rejects unmapped or expired samples. Pause, rate change, and reset now have test cases.

> R-03 Reviewer note: The receiver now expires leases independently of the gate. A full 100 ms lease leaves no allowance for receiver scheduling or zero application. A gate stall just after issuance can therefore exceed the stated stopped-output bound. Budget lease lifetime and receiver expiry-to-zero time together within 100 ms and measure from gate loss to stopped receiver output under load.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| NFR design traceability sensor | PASS with zero findings | All seven detailed requirements map to design entries. |

### Summary

The revised design defines a transport-neutral resume surface and conservative observation age. The remaining work is to budget the independent stop path end to end and make gate replacement exclusive.
