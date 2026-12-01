# U1 Logical Components

| Component | Boundary and ownership | Failure behavior |
| --- | --- | --- |
| Simulation observation adapter | Converts simulator feedback to common observations. Owns frame validation and source-clock mapping. | Marks the stream invalid if timestamps cannot be mapped. Never extends deadlines from invalid or repeated input. |
| Mode-enabled drive gate | Owns drive admission, the steady watchdog, mode generation and actuator output. | Stops on expiry, bad required input, or uncertain handover. No application component can publish through its mode-enabled actuator boundary by default. |
| Simulation actuator receiver | Accepts the bound gate's current-epoch drive leases. Verifies steady expiry independently of the gate loop. | Stops at lease expiry or gate rebinding. A stale lease cannot restart movement. |
| Local operator control and coordinator channel | Local operator peer identity authorizes switch. A separate coordinator channel carries explicit operator resume and session authorization. | Missing channel or denied request cannot change drive permission. The gate can stop without either channel. |
| Fault event and current state | Keeps authoritative inhibition and pending acknowledgement separately from bounded diagnostic history. | Lost status delivery leaves the fault latched. Restart creates a new epoch and leaves the gate stopped. |
| Deterministic conformance fixture | Provides synthetic valid, stale, missing, and reordered input, a controllable clock, mode changes, and fault delivery controls. | No actuator or operator authority. Tests run in isolation from operator sessions. |

The mode-enabled profile is local to one simulator. It shares the existing bridge and supported observations with the standalone manual profile, which has its own unchanged launch. U2 continues to own the mapping session and its localization decisions.

[Design and failure bounds](security-design.md) · [Technology decisions](../nfr-requirements/tech-stack-decisions.md)
