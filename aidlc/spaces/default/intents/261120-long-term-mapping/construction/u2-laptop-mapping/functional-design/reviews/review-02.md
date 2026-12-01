## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-24T09:39:01Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 step 4 and State transitions | A successful recovery can arm motion, but a pause or stop while recovering has no command transition or ordering against pose application and arming. The only explicit pause and stop transition starts in Running. If an operator stops while a matching result is in flight, the result can still appear current and rearm the robot after the stop. | Define pause and stop in Recovering. Invalidate the pending attempt and its arm authority as part of handling the command, serialize this with result acceptance and gate arming, and specify the behavior when each event wins the race. Verify a late success after an accepted stop cannot restore motion. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 step 1 | The design requires an operator-declared charging return but names no usable operation. C7 has no return command or intent argument, and an ordinary pause or stop also has fresh observations. Implementers cannot distinguish the charging return that triggers AC4.1.1 from an idle stopped robot. | Specify the supported C7 operator action and its inputs, when the episode starts, and which state authorizes automatic continuation. Preserve an ordinary stop and the explicit-resume latch after a fault. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > State transitions | A successful exhaustion enters Completed, but the start, resume and select rows do not admit Completed. The authoritative state table has no route from a completed session to the next operator-started or resumed session required by FR1 and AC1.2.3. | Specify the explicit restart or resume transition after completion and the validity checks for the selected committed map, with no automatic continuation from Completed. | Resolved (reviewer) |
| R-04 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflows 1, 2 and 6 and State transitions | Storage failures inhibit resume until resolved, but the state machine lists only explicit resume as a route out of Faulted. It never says which operation can retry the failed save or reload while stopped, or what success clears the corresponding failure. Retrying the same request ID returns its prior disposition. | Define stopped retry or recovery actions for each storage failure, with new request IDs as needed, and require a verified result before lifting storage inhibition. Preserve the last valid version and any separate data-fault latch. | Resolved (reviewer) |
| R-05 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 steps 1 and 4 and State transitions | A charging-return Resume can arrive before required observations are fresh. The episode waits for both conditions, so the request can be outstanding while the session is still Paused or Stopped. The cancellation rule starts only after entry to Recovering. An operator can issue a subsequent Stop while the episode is waiting, then fresh data can start recovery using the older request and eventually rearm. | Either reject and discard a Resume that cannot start immediately, or define a stopped waiting state whose intent is invalidated by a subsequent Pause or Stop before acknowledgment. Verify a pre-recovery Stop followed by fresh observations and a usable pose cannot start motion. | New |
| R-06 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/functional-design/functional-spec.md > Workflow 5 step 1 | AC4.1.1 describes a normal return to a mapped area with fresh data starting localization. Requiring an extra operator Resume after placement means the stated acceptance sequence remains stopped indefinitely. FR7 separately calls for an explicit Resume after a data fault. | Specify how a normal return starts the episode without an extra command, or surface the extra operator action as a proposed change to the normal-return acceptance sequence for the owner to decide. Retain stopped behavior for ordinary Stop and for every data fault. | New |

> R-01 Reviewer note: In Recovering, Pause or Stop cancels the attempt and advances the generation before acknowledgment. Pose application and grant admission recheck that generation. The specification covers either ordering of stop and recovery success.

> R-02 Reviewer note: Workflow 5 identifies the existing Resume operation without a pose, the start condition for the episode, and the separate data-fault latch. The new finding below records its effect on the normal-return acceptance scenario.

> R-03 Reviewer note: Completed admits an explicit Start or Resume on the eligible selected map and allocates a new session. A stale pose goes through stationary recovery before any motion.

> R-04 Reviewer note: A new request retries a terminal save or the selected map load while stopped. Verified success clears the corresponding storage failure, and any independent motion latch remains.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Functional Design traceability sensor | PASS, zero findings | Declared criterion IDs resolve to existing business rules. The check does not exercise state ordering or validate the semantics of the charging-return trigger. |

### Summary

The revised specification orders Stop correctly once recovery is active. It still needs to define what happens when the operator stops before the first fresh recovery observations arrive and settle the extra Resume step against the approved normal-return scenario.
