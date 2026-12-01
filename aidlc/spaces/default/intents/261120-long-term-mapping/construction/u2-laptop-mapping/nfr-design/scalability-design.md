# U2 Laptop Mapping Scalability Design

## Bound work per laptop and map

NFR1.3. Run one coordinator, one active map and one active matching attempt. Use bounded latest-value publication for display and coalescing telemetry. Use separate bounded admission for control and an independent gate health path that fails stopped under overload. Keep authoritative inhibition separate from an evictable diagnostic ring. Use one commit worker with one in-flight capture and one pending terminal request. Periodic requests coalesce without replacing a terminal request. Cancel or drain matching and capture for the previous generation before activating another map. Record queue and resource high-water marks during the 100 m², two-hour run. The durability cutoff handles storage overload.

NFR2.1. Partition the local store by stable map identity. Load the selected map and maintain a lightweight catalogue for the others. Guard each map's current-generation publication with a single writer. Reproduce three save/restart/resume cycles with at least two maps and compare the inactive map's committed generation and digest. Reject storage exhaustion while preserving the previous durable generation.

## Sources

- [U2 performance](../nfr-requirements/performance-requirements.md), [security](../nfr-requirements/security-requirements.md), [scalability](../nfr-requirements/scalability-requirements.md), [reliability](../nfr-requirements/reliability-requirements.md), and [observability requirements](../nfr-requirements/observability-requirements.md)
- [Robot and operator contracts](../../../inception/contract-design/contract-summary.md)
