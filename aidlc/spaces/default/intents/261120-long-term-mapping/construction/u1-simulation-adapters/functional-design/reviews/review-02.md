## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-23T13:12:55Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Gate transitions and Fault and rearming workflow | The transition table sends command expiry straight to Stopped, where a fresh command can start forwarding. The latch is described for data faults, and neither BR1.3 nor BR1.4 requires latching a control-stream timeout. An otherwise authorized session can therefore resume automatically when a lost or stale control stream returns, contrary to FR7. | Distinguish intentional stop or authorization revocation from unexpected stale or lost control. Route unexpected control loss through the same local fault latch and explicit resume requirements as required sensor loss. Verify that recovered commands alone leave motion stopped. | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Manual and autonomous handover steps 1–3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/entities.md > GateState | The handover increments modeGeneration and clears queued commands, but defines no link between incoming commands and the committed generation. A command dispatched before a mode switch and delivered afterward can appear fresh, especially after switching away from a mode and back to it. The shared drive envelope has no mode generation for this purpose. | Define the admission boundary that binds every command source to the committed mode generation or proves production after that commit. Include delayed previous-generation commands reaching the gate after returning to the same mode in the fixture. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Gate transitions | Timeout goes to Inhibited, but the table's only exit from Inhibited requires an explicit resume for a current fault, which does not exist for a timeout alone. The prose promises a fresh switch request can recover, but the table has no such transition. The table also admits a fresh drive request from Stopped without making the autonomous fault latch explicit across a switch to manual and back. | Distinguish handover failure from an active autonomous fault and specify allowed retry, switch, and forwarding transitions for each. Show how a latched fault survives a successful mode switch and blocks autonomous drive until explicit resume. | Resolved (reviewer) |
| R-04 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Fault and rearming workflow | The simulation gate now requires an explicit resume tied to the current fault, but C1 defines fields for the fault acknowledgement only. U2 cannot tell from C1 which request carries the operator's resume, current fault ID and new authorization, or obtain its outcome. Independent U1 and U2 implementations could disagree at this boundary. | Specify the resume request and response on the gate interface and use the same exchange in the conformance fixture. Keep fault acknowledgement separate. | New |
| R-05 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/entities.md > GateState | A new gate epoch defaults the latch to false. The state machine covers switching while running but leaves startup after an interrupted fault unspecified. C1 requires explicit resume after an unknown epoch. An implementer has to infer how startup distinguishes first use from loss of live gate state. | Specify how a change of gate epoch prevents autonomous rearming until an operator resume, and add a fixture case where the gate restarts with a fault outstanding. | New |

> R-01 Reviewer note: Unexpected control expiry now takes the same latched fault path as sensor loss. Intentionally stopping remains distinct, and resumed traffic alone cannot arm motion.

> R-02 Reviewer note: Both command sources stamp the committed epoch and generation before enqueueing. Admission checks that stamp and the fixture covers delayed commands after switching away and back.

> R-03 Reviewer note: Switch failure now allows an explicit retry. The autonomous fault latch is separate from switch status and survives entering and leaving manual mode.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Local YAML and JSON consistency check | PASS | Four entities, four valid rule scopes, and six traced criteria. |

### Summary

The three prior findings are fixed. Two implementation details remain open at the gate boundary: the resume exchange with U2 and rearming after gate restart.
