## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-24T09:36:32Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 step 4 and State transitions | A successful recovery can arm motion, but a pause or stop while recovering has no command transition or ordering against pose application and arming. The only explicit pause and stop transition starts in Running. If an operator stops while a matching result is in flight, the result can still appear current and rearm the robot after the stop. | Define pause and stop in Recovering. Invalidate the pending attempt and its arm authority as part of handling the command, serialize this with result acceptance and gate arming, and specify the behavior when each event wins the race. Verify a late success after an accepted stop cannot restore motion. | New |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 step 1 | The design requires an operator-declared charging return but names no usable operation. C7 has no return command or intent argument, and an ordinary pause or stop also has fresh observations. Implementers cannot distinguish the charging return that triggers AC4.1.1 from an idle stopped robot. | Specify the supported C7 operator action and its inputs, when the episode starts, and which state authorizes automatic continuation. Preserve an ordinary stop and the explicit-resume latch after a fault. | New |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > State transitions | A successful exhaustion enters Completed, but the start, resume and select rows do not admit Completed. The authoritative state table has no route from a completed session to the next operator-started or resumed session required by FR1 and AC1.2.3. | Specify the explicit restart or resume transition after completion and the validity checks for the selected committed map, with no automatic continuation from Completed. | New |
| R-04 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflows 1, 2 and 6 and State transitions | Storage failures inhibit resume until resolved, but the state machine lists only explicit resume as a route out of Faulted. It never says which operation can retry the failed save or reload while stopped, or what success clears the corresponding failure. Retrying the same request ID returns its prior disposition. | Define stopped retry or recovery actions for each storage failure, with new request IDs as needed, and require a verified result before lifting storage inhibition. Preserve the last valid version and any separate data-fault latch. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| aidlc engine sensor-traceability --stage functional-design --output-path aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/traceability.json | PASS, zero gaps, orphans, invalid targets or missing IDs | The acceptance criteria map structurally to rules. The workflow and transition findings address behavior those IDs alone cannot validate. |

### Summary

Resolve the operator command lifecycle before implementation. The highest priority is that an accepted stop cannot be undone by a late recovery result.
