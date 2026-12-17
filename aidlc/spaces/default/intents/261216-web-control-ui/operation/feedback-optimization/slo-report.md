# Baseline SLO Compliance & Error Budget Report — `web-control-ui`

## Upstream Provenance

Synthesized from `operation/observability-setup/{dashboards,alarms,slo-config}.md`, `operation/deployment-execution/deployment-log.md`, `operation/performance-validation/test-results.md`, and `operation/incident-response/incident-plan.md`.

## Initial Release Baseline (Pre-Production Rollout)

| SLO ID | Target (30-Day Rolling Window) | Baseline Measured Result | Baseline Error Budget Burn | Status |
| --- | --- | --- | ---: | --- |
| `SLO-01` (Deadman Manual Cutoff `<= 350 ms`) | `>= 99.9%` | `100.0%` (`0.49 ms` p99 WS RTT; `180 ms` phys / `280 ms` sim cutoff; `DriveState::stopped`, `Fault::none`) | `0.0%` | **MEETING** |
| `SLO-02` (Gateway `/api/v1/health` Availability) | `>= 99.5%` | `100.0%` (`56.3 ms` startup, `HTTP 200`, `staticAssetsReady: true`, graceful `degraded` standalone) | `0.0%` | **MEETING** |
| `SLO-03` (Live Telemetry Cadence `>= 5 Hz`) | `>= 99.0%` | `100.0%` (`201.26 ms` p50 / `201.60 ms` p99 across `65` samples on `6` concurrent tabs) | `0.0%` | **MEETING** |
| `SLO-04` (Active Discovery Map Refresh `<= 1.0 s`) | `>= 99.0%` | `100.0%` (`4.53 ms` p50 / `5.92 ms` p99 `400x400` RLE encode; `1.46 ms` p99 Node.js rasterization) | `0.0%` | **MEETING** |
| `SLO-05` (Host Resource Envelope) | `>= 99.5%` (`<= 256 MiB`, `<= 10%` CPU) | `100.0%` (`27.61 MiB` max RSS, `0.40%` of 1 CPU core under `6` concurrent tabs) | `0.0%` | **MEETING** |
| `SLO-06` (Offline CSP & Zero Secret Leakage) | `100.0%` | `100.0%` (CSP `default-src 'self'`, `nosniff`, `0` external URLs, `0` secret matches) | `0.0%` | **MEETING** |

## Ongoing Tracking Cadence

- Review local gateway audit logs (`observability-setup/log-queries.md`) after each mapping or physical bench session.
- Track MTTD/MTTR and SLO error budget consumption inside any P1/P2 post-incident review (`incident-response/incident-plan.md`).
