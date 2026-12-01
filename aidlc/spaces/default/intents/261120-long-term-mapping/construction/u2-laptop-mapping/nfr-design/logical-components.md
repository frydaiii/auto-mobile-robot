# U2 Laptop Mapping Logical Components

| Owner | Component | Boundary and failure behavior |
| --- | --- | --- |
| U2 | Operator tools | Credential-checked local request path and read-only status projection. An unavailable client cannot maintain motion permission. |
| U2 | Session coordinator | Owns transition ordering, scoped generation and cancellation. Gate stops independently if this coordinator stalls. |
| U2 | Laptop profile composition | Checks optional return-evidence provider compatibility and qualification. Holds the robot stopped by default on legacy profiles and does not extend C1. |
| U2 | Recovery controller | One bounded stationary attempt per eligible context. Late results cannot mutate map state or arm the gate. |
| U2 | Mapping backend and planner | Produce selected-map state and proposals. The gate remains the admission boundary. |
| U2 | Map store and commit worker | Own immutable version pairs and crash resilience. Revocation and status remain independent of disk operations. |
| U1 / U2 | Simulation adapter / motion authorization | U1 owns the existing manual and simulation boundary. U2 owns session authority and augments the simulation fault integration under C1. |
| U3 | Physical profile and controller | Supplies a C1 implementation and local stopping. Its optional return capability stays disabled until qualified. |
| U4 | Release evidence | Consumes C5 build and verification metadata. Remains separate from service startup and motion. |

The U2 profile component resolves the NFR Requirements review concern about placement ownership and backward compatibility. The return flow in [Reliability Design](reliability-design.md) supersedes the normal operator-triggered return in the earlier [functional design](../functional-design/functional-spec.md).

## Sources

- [U2 performance](../nfr-requirements/performance-requirements.md), [security](../nfr-requirements/security-requirements.md), [scalability](../nfr-requirements/scalability-requirements.md), [reliability](../nfr-requirements/reliability-requirements.md), and [observability requirements](../nfr-requirements/observability-requirements.md)
- [Robot and operator contracts](../../../inception/contract-design/contract-summary.md)
