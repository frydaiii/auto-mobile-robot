## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-23T13:10:43Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Gate transitions and Fault and rearming workflow | The transition table sends command expiry straight to Stopped, where a fresh command can start forwarding. The latch is described for data faults, and neither BR1.3 nor BR1.4 requires latching a control-stream timeout. An otherwise authorized session can therefore resume automatically when a lost or stale control stream returns, contrary to FR7. | Distinguish intentional stop or authorization revocation from unexpected stale or lost control. Route unexpected control loss through the same local fault latch and explicit resume requirements as required sensor loss. Verify that recovered commands alone leave motion stopped. | New |
| R-02 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Manual and autonomous handover steps 1–3 and aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/entities.md > GateState | The handover increments modeGeneration and clears queued commands, but defines no link between incoming commands and the committed generation. A command dispatched before a mode switch and delivered afterward can appear fresh, especially after switching away from a mode and back to it. The shared drive envelope has no mode generation for this purpose. | Define the admission boundary that binds every command source to the committed mode generation or proves production after that commit. Include delayed previous-generation commands reaching the gate after returning to the same mode in the fixture. | New |
| R-03 | Major | aidlc/spaces/default/intents/261120-long-term-mapping/construction/u1-simulation-adapters/functional-design/functional-spec.md > Gate transitions | Timeout goes to Inhibited, but the table's only exit from Inhibited requires an explicit resume for a current fault, which does not exist for a timeout alone. The prose promises a fresh switch request can recover, but the table has no such transition. The table also admits a fresh drive request from Stopped without making the autonomous fault latch explicit across a switch to manual and back. | Distinguish handover failure from an active autonomous fault and specify allowed retry, switch, and forwarding transitions for each. Show how a latched fault survives a successful mode switch and blocks autonomous drive until explicit resume. | New |

### Validation Tool Results

No stage validation command was supplied for this design review. I cross-checked the state transitions and rules against the accepted mode-switch choice, C1 and FR7.

### Summary

The design needs an explicit control-loss latch and an unambiguous handover admission boundary. Otherwise returning traffic can resume simulated motion through a path the approved requirements say to keep stopped.
