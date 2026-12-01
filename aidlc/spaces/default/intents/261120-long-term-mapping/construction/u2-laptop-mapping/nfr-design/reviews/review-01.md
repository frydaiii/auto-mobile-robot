## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-24T09:50:10Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, NFR5.3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/performance-design.md > Recovery and map acceptance | A single return observation starts matching, but the design does not invalidate an active attempt if support is lost again or placement evidence becomes stale before arming. LiDAR, wheel and IMU streams may still be fresh after a second lift. A result for the earlier placement can still authorize motion under the current generation. | Keep placement validity live from return acceptance through grant admission. Bind the pose and grant to the same support-valid episode and cancel or revoke on loss, staleness or invalidation of placement. Test a second lift during matching and between candidate validation and grant admission with required streams still fresh. | New |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, NFR5.3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/observability-design.md > NFR7.6 | The provider observes handling only after the committed Pause or Stop installs the interruption token, while the C7 acknowledgement can precede that commit. The design does not expose when the operator may lift or how a move before commit affects eligibility. The normal charging flow can miss the lift or accept a capture taken during handling. | Define the durable stopped-and-ready signal and make it observable separately from command acknowledgement. Require the provider to verify initial support for this token and define the stopped recovery path when handling begins before eligibility. Test slow commits with lifting both before and after eligibility. | New |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/performance-design.md > Recovery and map acceptance, NFR5.1 and NFR5.2 | The ground-truth acceptance limits are measurable, but the runtime gate receives no defined confidence evidence from the stationary matcher. The design says to reject plausible competing poses without specifying how support, competing candidates, or a change of pose before arming invalidate the estimate. The runtime could pass a score threshold on one symmetric candidate while the ground-truth fixture alone detects the mistake. | Specify the minimum evidence and comparison between distinct candidate poses used by the runtime to reject ambiguity, the freshness or motion changes that invalidate the estimate, and how the gate consumes the resulting pose validity through the current grant. Exercise symmetry and boundary cases without giving ground truth to the matcher. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| NFR Design traceability sensor | PASS, zero findings | All declared design mappings validate. |
| Local links across the six design documents | PASS, zero broken targets | All document links resolve. |

### Summary

The design identifies the right recovery authority boundary, but placement can become invalid after the trigger has been consumed. Recovery must remain stopped through the resulting race even when ordinary sensor traffic stays fresh.
