## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-24T09:58:13Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/infrastructure-specification.md > Deployment, Compute and Networking, and Infrastructure Services, Local runtime transport | The service runs as native per-user processes and splits the control sockets by directory and purpose. The infrastructure does not specify how a coordinator or actuator socket distinguishes the intended process from the same user's operator or status client. Separate socket names in one user-owned directory provide no distinct admission role if both clients have the same credential. | Specify how launch assigns distinct service credentials or private process capabilities on the coordinator and actuator paths. Keep operator and status permissions separate. Verify direct grant and actuator attempts from the operator and status roles fail. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/infrastructure-specification.md > Deployment, Storage and Resource sizing, and Infrastructure Services, Map store | The persistent root is configurable and the topology says one writer, but only the automated environments are assigned distinct roots. The design leaves startup behavior open when a second local instance selects the same root. Two instances could independently pass startup checks, then compete over committing a generation or cleaning interrupted staging. | Enforce exclusive ownership of the persistent store or each writable map across process instances and require an unsuccessful contender to start stopped. Specify that cleanup and deletion of superseded or staged generations happen under the same ownership, retaining the previous durable generation until the replacement is durable. Exercise overlapping launches and restart after interrupted publication. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/cicd-pipeline.md > Verification sequence, steps 5 and 6 | Target-laptop measurements may be reported as pending in C5 evidence, and promotion only says that required software verification must pass. The plan does not say which C5 result blocks release when target-laptop checks are missing or their revision differs. The C5 contract supplies a pending outcome for physical checks only. | Make target-laptop endurance and independent reference pose evidence explicit release inputs. State how absence, incomplete runs, or a different revision block the software release and keep the physical-only pending status separate. | Resolved (reviewer) |
| R-04 | Minor | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/traceability.json > coverage of NFR7.2, NFR7.3 and NFR7.4 | The three rows refer to the wrong concerns. NFR7.2 defines generation-ordered cancellation and gate admission, NFR7.3 defines inhibition retention and resume eligibility, and NFR7.4 defines boundary and storage validation. The traceability file uses targets for those topics under different IDs. | Match each of the three targets to the corresponding entry in the NFR security design, including the infrastructure or verification fixture that implements it. | Resolved (reviewer) |
| R-05 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/infrastructure-specification.md > Infrastructure Services, Simulation return provider, and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/monitoring-design.md > Alerts, Charging ready | Charging mode adds a Pause/Stop request field and a readiness signal. The shared operator interface enumerates neither, and the design leaves version negotiation and old-peer behavior undefined. A newer CLI can send a charging request to an older service that ignores the option and reports ordinary stopped status. The operator then has no reliable indication that automatic return is unavailable. | Define the additive C7 minor-version request and status fields. Require the CLI to distinguish unsupported charging, accepted intent and confirmed charging-ready. Verify that a legacy client or service never creates a charging token accidentally and that an unsupported charging request leaves the robot stopped. | New |
| R-06 | Minor | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u2-laptop-mapping/infrastructure-design/cicd-pipeline.md > Verification sequence, steps 5 and 6 | Step 5 still mentions pending checks in the software evidence row. The shared C5 outcome allows pending only for physical checks. The plan also leaves the two laptop checks unnamed within the existing integrated-mapping entry, making their release gate harder to implement consistently. | Name both laptop results as required integrated-mapping checks and record missing software evidence as incomplete and release-blocking. Use the physical-only pending outcome solely for commissioning. | New |

> R-01 Reviewer note: The supervisor grants separate inherited endpoint capabilities to the coordinator and actuator peers. Operator, status and mapping clients lack them. The security design also requires direct unauthorized boundary checks.

> R-02 Reviewer note: The service acquires exclusive ownership of the canonical root before validation and cleanup and keeps it through shutdown. A competing process cannot touch the store. The design retains the previous valid generation and checks interrupted publication and process termination.

> R-03 Reviewer note: Steps 5 and 6 require both target-laptop software results on the same revision and block publication on missing, failed or mismatched evidence. Physical commissioning has a separate pending status.

> R-04 Reviewer note: The three rows now point to cancellation and admission, retained inhibition and resume, and private-store and boundary validation respectively.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Infrastructure traceability sensor | PASS, zero findings | Every declared upstream ID has a structurally valid mapping. The three previously misaligned security rows also match their design topics on inspection. |
| Local document-link check | PASS, 17 links and zero broken targets | Referenced design and contract documents are present. |

### Summary

The revised design isolates control roles, serializes store ownership and requires same-revision laptop tests before publication. Carry the charging interface version and the C5 laptop check identities into the implementation plan.
