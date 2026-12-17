# Observability Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Structured Logging & Health (`NFR8.1`)

- **Redacted JSON Audit Emitter (`AuditLogger`)**: Formats every safety and lifecycle event as single-line UTF-8 JSON (`{"ts": "<ISO-8601-UTC>", "monotonicNs": <int>, "event": "<name>", "level": "INFO|WARN|ERROR", "profile": "...", "controlEpoch": <int>, "clientSessionId": "<id|null>", "details": {...}}`), recursively replacing values under keys matching `psk|key|secret|token` with `"[REDACTED]"`.
- **Health Endpoint (`GET /api/v1/health`)**: Reports `{status: "ok"|"degraded", apiVersion: "1.0.0", profile, mappingConnected, gateConnected, staticAssetsReady, activeViewers, hasController}` for offline `unshare --net` smoke checks and operator diagnostics.
