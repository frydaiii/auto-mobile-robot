# U1 Simulation Adapters Functional Design Questions

U1 supplies the shared robot interface, simulation adapter, and deterministic test fixture. Both choices preserve the existing manual launch, simulated bumper behavior, and a single gate as the only writer to the simulated actuator path. U2 owns autonomous session authorization.

## Q1. [Project owner] How should an operator switch between manual and autonomous simulation?

A. Use separate launches. Stop the current simulation profile before starting the other. Switching starts stopped and autonomous motion requires a fresh session authorization.
B. Keep the simulator running and add an explicit mode switch. Require the gate to confirm stopped motion and revoke the previous mode's permissions before admitting commands from the new mode.
X. Other (please specify)

[Answer]:B

## Sources

- [U1 scope](../../../inception/units-generation/unit-of-work.md) and [U1 story contributions](../../../inception/units-generation/unit-of-work-story-map.md)
- [Shared robot interface and physical composition](../../../inception/contract-design/contract-summary.md)
