# U2 Laptop Mapping Security Design

## Local control and storage

NFR7.1 and NFR7.4. Use separate admission paths for operator commands, coordinator-to-gate authorization and read-only observations. Use OS-owned local endpoints in a private runtime directory, validate local peer credentials, and restrict coordinator and actuator access to the intended process identity or a private endpoint capability. A status client or ROS drive publisher cannot issue authorization. Validate opcodes, packet size, selected map identity and requested transitions before consuming state. Derive storage keys from internal IDs, reject unsafe paths and resolve generations only under the service-owned root. Keep read and write permissions scoped to the local account and approved local operators. Record denied operations without raw sensor payloads. Verify unprivileged access on each actual boundary.

## Single-owner transitions and gate enforcement

NFR7.2 and NFR7.3. Serialize operator commands, return-evidence admission, recovery results and arm preparation through one coordinator-owned generation. A Pause or Stop rotates that generation and invalidates all previously owned returns, recovery work and arm requests before acknowledgment. On gate-facing cancellation, revoke via the authoritative gate path and wait only for cancellation acknowledgement, never for mapping or storage. Gate grants and proposals are generation and session bound. Gate admission rechecks epoch, freshness, pose and authority locally. A lost gate or stale acknowledgement leaves the session inhibited. Gates stop independently and retain the first delivery event until exact acknowledgement. A resume capability also carries the current eligibility generation, which advances on a new required fault even if the original event ID stays the same. Gate reset, delayed grants, duplicate delivery, and resumed fresh traffic leave motion stopped until the required explicit resume and fresh grant. An expiry during active forwarding latches before later authorization is admitted. Race cases cover evidence queued before Stop and received afterward, expiry while the command remains valid, and faults at every resume phase.

NFR6.1. Write deterministic tests before implementation for the ordered transitions and boundary validation. Retain the existing verification and coverage floor. Include offline acceptance and direct boundary checks in C5.

## Sources

- [U2 performance](../nfr-requirements/performance-requirements.md), [security](../nfr-requirements/security-requirements.md), [scalability](../nfr-requirements/scalability-requirements.md), [reliability](../nfr-requirements/reliability-requirements.md), and [observability requirements](../nfr-requirements/observability-requirements.md)
- [Robot and operator contracts](../../../inception/contract-design/contract-summary.md)
