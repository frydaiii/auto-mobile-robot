# Scalability Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Fan-Out & Backpressure (`NFR4.1`, `NFR4.2`)

- **Bounded Per-Client Queues**: Each connected `BrowserClientSession` owns an `asyncio.Queue(maxsize=32)` drained by its dedicated writer task. If a read-only viewer's queue fills (slow/stalled LAN device), oldest telemetry frames are dropped or the stalled read-only viewer is closed cleanly without delaying the controlling tab or leaking RAM (`<= 256 MiB` RSS, `<= 10%` of one CPU core for `5+` viewers + `1` controller).
- **Shared Map & Status Snapshots**: `LiveMapTelemetryProjector` caches one immutable `MapViewSnapshot` per `mapRevision` shared across all connected tabs.
