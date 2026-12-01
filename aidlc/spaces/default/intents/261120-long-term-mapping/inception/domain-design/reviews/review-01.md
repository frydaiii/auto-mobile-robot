## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-21T15:34:54Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/inception/domain-design/components.md > SessionCoordinator and MotionGate | The coordinator owns the explicit-resume latch. The motion gate observes data and command faults, but its only declared handoff with the coordinator covers arming or revoking permission. A generic stopped status gives the coordinator no reliable way to distinguish a data fault from a normal stop or capture a transient fault before the stream recovers. | Add an explicit fault handoff to the coordinator. Keep motion inhibited across restored traffic until the coordinator processes the fault and authorizes an explicit operator resume. Trace this in a transient link or sensor fault scenario with delayed commands. | New |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/inception/domain-design/decisions.md > ADR-001 — Separate session and recovery ownership | The catalogue says the mapping engine applies a recovered pose only after session acceptance and the gate reads pose validity separately. It leaves the order between applying that pose and arming motion unspecified. The gate could see an earlier valid pose while the recovered estimate is still pending. | Record the recovery sequence from current-attempt result through confirmed application of the recovered pose to arming motion. Require the gate to use the pose for the current recovery. Verify that stale results or an application failure leave the robot stopped and preserve the map. | New |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/inception/domain-design/components.md > SessionCoordinator, MappingEngine and MapStore | Both checkpoint capture and durable commit are synchronous coordinator dependencies. Scheduling a periodic save alone does not bound the age of durably saved progress at the instant of a crash. A slow write can also hold up processing of pause or fault transitions if the coordinator waits on storage. | Define how checkpoint capture and durable commit fit within the 60-second progress-loss budget, including worst-case work in progress under the agreed workload. Keep motion revocation responsive during writes and specify the stopped and reported outcome if storage falls behind. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261120-long-term-mapping/inception/domain-design/components.md > Rationale | From MapStore onward, the table assigns each rationale to the wrong component and leaves ReleaseVerification blank. For example, RobotInterface is credited with independent local stopping and RobotController with release packaging. | Align each rationale with the matching catalogue entry and add the missing MapStore rationale. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Read-only catalogue and traceability check using Python, PyYAML and graphlib | PASS. 10 acyclic components, symmetric dependency edges, six declared entity owners, and 12 story mappings. | The declared structure resolves. The findings concern the behavior and handoffs described by that structure. |

### Summary

The selected recovery and storage boundaries are coherent. Specify the fault and pose handoffs before downstream contracts are drawn, and make the durability budget compatible with prompt stopping.
