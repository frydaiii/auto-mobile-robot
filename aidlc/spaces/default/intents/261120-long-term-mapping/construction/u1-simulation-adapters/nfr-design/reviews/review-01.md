## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-23T13:25:52Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Fault synchronization and restart | U2 must submit the current fault revision and use private IPC, but the shared robot interface exposes neither the revision in its current state nor a resume operation or result. In a reconnect after an acknowledged fault, the coordinator cannot obtain the required revision from the documented interface. Independent U2 and U3 implementations could also depend on simulation-specific IPC to satisfy the shared resume behavior. | Define a versioned, transport-neutral resume and current-state interface for U2, including revision visibility after acknowledgement, the required authorization fields, and reconnect and retry outcomes. Map the simulation IPC to that interface and give both profiles the same conformance cases. | New |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Observation age and stopped output | The deadline consumes a conservative observation age, but the design leaves the source-clock mapping undefined. Across a pause or change in simulation speed, a delayed observation can have little simulated-time age even though it has exceeded its steady-clock budget. The documented comparison cannot establish a valid upper bound for those samples. | Specify how each required stream obtains a conservative steady-clock capture time or age bound, when that mapping becomes invalid, and how it is re-established. Add deterministic cases for queued samples spanning pause or clock-rate changes and a reset. | New |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/logical-components.md > Mode-enabled drive gate and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/nfr-design/security-design.md > Fault synchronization and restart | The only stop producer is the gate's own watchdog. A gate crash or stall after a nonzero command can leave no process able to publish zero until restart, and the actuator receiving path has no stated command expiry. Starting the replacement gate inhibited does not define what happens to the last command during that gap. | Specify and verify actuator-side expiration or an equivalent fail-stopped behavior independent of the gate's publication loop. Kill or stall the gate after nonzero output and verify the receiver stops within the simulation bound and accepts no stale command after restart. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| NFR design traceability sensor | PASS with zero findings | All seven detailed NFR IDs map to design entries. |

### Summary

The same-fault-ID comparison is checkable within the gate. Implementation still needs an interoperable resume boundary, an explicit conservative clock mapping, and a stop behavior that survives gate failure.
