# U1 Simulation Adapters NFR Requirements Questions

The simulation will keep running during an explicit mode switch. The gate requests zero drive immediately and keeps output stopped until it observes current stationary feedback. The time below is the operator's wait for confirmation, measured on a monotonic clock, and does not change the existing command watchdog or simulated bumper settings.

## Q1. [Project owner] How long should a simulation mode switch wait for stationary feedback before reporting failure?

A. Allow up to 2 seconds for stationary confirmation on the target laptop. If confirmation is missing at the deadline, report a failed switch, keep the gate stopped, and allow a fresh request.
B. Allow up to 5 seconds for stationary confirmation on the target laptop, with the same stopped failure and retry behavior.
X. Other (please specify)

[Answer]: A

## Sources

- [Functional specification](../functional-design/functional-spec.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md)
