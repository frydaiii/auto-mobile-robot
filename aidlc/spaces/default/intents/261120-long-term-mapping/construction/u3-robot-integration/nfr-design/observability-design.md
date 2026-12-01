# U3 Robot Integration Observability Design

## Diagnostics, Correlation, and C6 Evidence Separation

- **NFR7.5 (local diagnostics & C6 evidence):**
  - Structured local diagnostic logs rotate at 10 MiB x 3 files (30 MiB max). Per-frame drop/malformed warnings are aggregated and rate-limited to <= 1 summary entry per second so WiFi noise cannot stall frame parsing.
  - Every log and inhibition snapshot carries `gateEpoch`, `connectionEpoch`, `controllerEpoch`, `sessionId`, `authorizationId`, `faultId`, and monotonic timestamp; pre-shared keys, derived `K_sess`, and raw sensor arrays are strictly excluded.
  - C1 health exposes per-stream status (`fresh | missing | stale | invalid`), `lastAcceptedSequence`, and deterministic C3-to-C1 cause mapping.
  - C6 `CommissioningRecord` output separates `environment=software-fixture` (`passed`) from `environment=physical-robot` (`pending-physical-check` until supervised hardware commissioning completes).

## Sources

- [U3 observability requirements](../nfr-requirements/observability-requirements.md), [security requirements](../nfr-requirements/security-requirements.md), [functional spec](../functional-design/functional-spec.md), and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
