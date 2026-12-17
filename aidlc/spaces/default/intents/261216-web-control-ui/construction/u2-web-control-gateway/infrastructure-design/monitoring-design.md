# Monitoring & Diagnostics Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Local Health & Audit Surfaces

- **Shallow/Deep Health Probe (`GET /api/v1/health`)**: Returns HTTP `200` JSON with `status` (`ok` vs. `degraded`), `apiVersion: "1.0.0"`, `profile`, `mappingConnected`, `gateConnected`, `staticAssetsReady`, `activeViewers`, and `hasController` (`Cache-Control: no-store`).
- **Structured Audit Stream**: Emits redacted single-line JSON events (`ts` ISO 8601 UTC, `monotonicNs`, `event`, `level`, `profile`, `controlEpoch`, `clientSessionId`, `details`) to stderr/configured log sink for startup URLs, tab connect/disconnect, control lease transitions, mode switches, pause/resume, deadman cutoffs, rejected frames, and backend IPC failures.
- **Startup URL Banner (`C-RUN-01`)**: Prints exact clickable `AMR Web Control UI (local): http://localhost:<port>/` and LAN IPv4 URLs to stdout immediately after socket bind.
