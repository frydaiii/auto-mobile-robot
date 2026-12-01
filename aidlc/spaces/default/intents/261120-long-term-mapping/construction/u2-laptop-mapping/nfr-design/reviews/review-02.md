## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-24T09:52:16Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, NFR5.3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/performance-design.md > Recovery and map acceptance | A single return observation starts matching, but the design does not invalidate an active attempt if support is lost again or placement evidence becomes stale before arming. LiDAR, wheel and IMU streams may still be fresh after a second lift. A result for the earlier placement can still authorize motion under the current generation. | Keep placement validity live from return acceptance through grant admission. Bind the pose and grant to the same support-valid episode and cancel or revoke on loss, staleness or invalidation of placement. Test a second lift during matching and between candidate validation and grant admission with required streams still fresh. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, NFR5.3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/observability-design.md > NFR7.6 | The provider observes handling only after the committed Pause or Stop installs the interruption token, while the C7 acknowledgement can precede that commit. The design does not expose when the operator may lift or how a move before commit affects eligibility. The normal charging flow can miss the lift or accept a capture taken during handling. | Define the durable stopped-and-ready signal and make it observable separately from command acknowledgement. Require the provider to verify initial support for this token and define the stopped recovery path when handling begins before eligibility. Test slow commits with lifting both before and after eligibility. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/performance-design.md > Recovery and map acceptance, NFR5.1 and NFR5.2 | The ground-truth acceptance limits are measurable, but the runtime gate receives no defined confidence evidence from the stationary matcher. The design says to reject plausible competing poses without specifying how support, competing candidates, or a change of pose before arming invalidate the estimate. The runtime could pass a score threshold on one symmetric candidate while the ground-truth fixture alone detects the mistake. | Specify the minimum evidence and comparison between distinct candidate poses used by the runtime to reject ambiguity, the freshness or motion changes that invalidate the estimate, and how the gate consumes the resulting pose validity through the current grant. Exercise symmetry and boundary cases without giving ground truth to the matcher. | Resolved (reviewer) |
| R-04 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, charging Pause or Stop | The charging-ready token assumes that a charging Pause or Stop is distinguishable from an ordinary operator stop. The operator request carries the same Pause or Stop command with no documented charging intent. A valid lift and return after a stop for inspection can look identical to a charging return and start motion even though the operator intended the robot to remain stopped. | Define how an authorized operator declares a charging interruption before lifting using a compatible request or explicit local mode. Ordinary Pause and Stop must leave automatic return disabled. Test the same lift and return after an ordinary Stop and after an opted-in charging interruption. | New |
| R-05 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/nfr-design/reliability-design.md > Placement and fault containment, support heartbeat freshness | A 250 ms gate-local heartbeat age is specified without defining whether it begins when support is sampled or delivered. An increasing heartbeat delayed in transit can refresh a valid revision even when the supporting observation is already old and a later support-loss report is still in flight. | Bind every support heartbeat to its profile epoch, token or support revision, monotonic sequence and sampling time. Expire it at the earlier of the source observation deadline and the local receipt deadline, and verify delayed in-order delivery during support loss. | New |

> R-01 Reviewer note: The recovery pose, grant admission, and subsequent forwarding now check the same live support revision. The design tests loss of support during matching and immediately before grant admission with other streams still fresh.

> R-02 Reviewer note: The operator has a distinct charging-ready status after durable save, stopped motion, initial support and token installation. The design specifies a stopped recovery path for premature handling and exercises both sides of readiness during a slow save.

> R-03 Reviewer note: The matcher now requires consistent distinct-candidate evidence across fresh stationary scans, with an explicit competition margin and geometric support. The gate rechecks the recovered pose context and the symmetry cases keep reference pose out of the matcher.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| NFR Design traceability sensor | PASS, zero findings | All declared design mappings validate. |
| Local link check across the six design documents | PASS, zero broken targets | All checked links resolve. |

### Summary

The earlier motion-admission and ambiguity findings are fixed. The charging flow still needs a way to distinguish operator intent before creating automatic return authority.
