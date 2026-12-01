# U2 Laptop Mapping Observability Requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| NFR7.6 | Expose local session and map identity, phase, motion state, resume requirement, exact failure reason, last committed version and durable watermark. Separate acknowledgement from eventual outcome and publish state transitions within a provisional one second of the coordinator committing them. | Observe status with the existing tools during start, waiting, expiry, failed save or load, ambiguous localization and successful recovery. Delay feedback and resynchronize active and pending inhibition state without clearing it. Use monotonic timestamps to verify the reporting interval. |
| NFR7.7 | Keep bounded diagnostics correlated by request, map, session, recovery attempt and gate event identities as applicable. Omit raw sensor payloads from normal logs. Retain the current authoritative inhibition separately from diagnostic history. | Induce an outage with more events than history capacity, verify exact active inhibition still queries and confirm offline status. Collect commit lag, localization duration, maximum fault-to-stop delay and outcomes as repeatable C5 evidence. |

## Sources

- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1, C2, C5, C7](../../../inception/contract-design/contract-summary.md)
- [Unit 2 decisions](nfr-requirements-questions.md) and [functional design](../functional-design/functional-spec.md)
