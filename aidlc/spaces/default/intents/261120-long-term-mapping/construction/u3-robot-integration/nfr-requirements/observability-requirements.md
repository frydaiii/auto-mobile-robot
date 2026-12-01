# U3 Robot Integration Observability Requirements

## Requirements

| ID | Requirement | Target / Bound | Verification | Source |
| --- | --- | --- | --- | --- |
| NFR7.5 | Expose operator-visible link state, per-stream sensor health (`fresh | missing | stale | invalid`), active inhibition cause, and C6 commissioning evidence status locally with bounded, rate-limited diagnostic logs and no secret or raw sensor payload leaks. | Every C3 fault mapped deterministically to C1 cause; local diagnostic log rotated at 10 MiB x 3 files (30 MiB max); per-frame drop/malformed error logging rate-limited to <= 1 summary event per second; software-fixture vs `pending-physical-check` status reported separately | Physical-profile fixture status inspection and C6 evidence check | FR7, FR8, NFR7, BR3.1, [functional-spec.md](../functional-design/functional-spec.md) |

## Logging and Telemetry Standards

- Correlate diagnostic entries by `gateEpoch`, `connectionEpoch`, `controllerEpoch`, `sessionId`, `authorizationId`, `faultId`, and monotonic timestamp.
- Never log pre-shared authentication keys, derived session keys, or raw LiDAR/IMU frame arrays in error logs.

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
