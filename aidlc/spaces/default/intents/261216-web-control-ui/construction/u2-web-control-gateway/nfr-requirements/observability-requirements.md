# Observability Requirements — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Target & Contract |
| --- | --- |
| `NFR8.1` | **Structured Audit Logging & Health Diagnostics**: Emit redacted single-line JSON audit logs (`ts` ISO 8601 UTC, `monotonicNs`, `event`, `level`, `profile`, `controlEpoch`, `clientSessionId`, `details`) for startup/bound URLs, client connect/disconnect, lease transitions, mode switches, stop/resume, deadman cutoffs, rejected payloads, and backend errors; expose live link/viewer/controller status on `GET /api/v1/health` (`BR1.10`, `BR1.11`, `BR1.12`). |
