# U1 Simulation Infrastructure Design Question

U1 runs locally on the target Ubuntu laptop. Both choices run automated build, regression, and coverage checks and require separate timing evidence on the target laptop before accepting U1. The timing check includes stopping at the simulation actuator receiver after the gate stalls.

## Q1. [Project owner] How should we collect target-laptop timing evidence?

A. Run the standard repository checks in CI. Run the timing and gate-stall checks locally on the target laptop and record the results against the same revision. This needs no dedicated CI runner.
B. Run the standard repository checks in CI and use a dedicated target-laptop runner for timing and gate-stall checks. This requires the laptop to be available to CI. If that runner is unavailable, the timing check stays pending until it runs.
X. Other (please specify)

[Answer]:A

## Sources

- [Simulation timing and recovery design](../nfr-design/security-design.md)
- [Delivery dependencies](../../../inception/delivery-planning/external-dependency-map.md)
