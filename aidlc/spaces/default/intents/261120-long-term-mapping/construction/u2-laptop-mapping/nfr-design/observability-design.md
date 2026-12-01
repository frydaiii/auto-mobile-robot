# U2 Laptop Mapping Observability Design

NFR7.6. Expose one local current snapshot through the existing CLI and map visualization. Include map and session IDs, phase, motion, resume latch, current cause, durable version and progress watermark. Use snapshot revisions so clients can recognize delayed responses. Acknowledge a request independently of the eventual terminal outcome. For charging, expose a separate charging-ready status only after durable save, stopped motion, valid initial support and token installation. Report premature handling as a stopped session requiring explicit recovery. Publish each committed control transition within the one-second reporting budget. Safety work has priority over optional logs and metrics.

NFR7.7. Emit bounded local event history with monotonic time and applicable request, map, session, recovery, current generation and gate-event IDs. Retain authoritative outstanding events outside the history. Publish checkpoint lag, relocalization durations, fault-to-stop timing and reporting lag. Report safety and persistence faults visibly through CLI status. Avoid raw sensor content in normal logs. During a coordinator outage, preserve active inhibition and resynchronize by reading gate state and outstanding IDs. Compare source and observed timing and include environment, interface revisions and result in C5 evidence.

## Sources

- [U2 performance](../nfr-requirements/performance-requirements.md), [security](../nfr-requirements/security-requirements.md), [scalability](../nfr-requirements/scalability-requirements.md), [reliability](../nfr-requirements/reliability-requirements.md), and [observability requirements](../nfr-requirements/observability-requirements.md)
- [Robot and operator contracts](../../../inception/contract-design/contract-summary.md)
