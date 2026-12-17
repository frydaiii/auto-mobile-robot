# Scalability Requirements — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Target & Bounds |
| --- | --- |
| `NFR4.1` | **Concurrent Local LAN Viewers**: Support `>= 5` concurrent read-only WebSocket tabs plus `1` controlling tab simultaneously with bounded per-client outbound queues (`32` frames) and slow-viewer eviction so stalled read-only tabs never block the controlling tab or exhaust memory (`BR1.10`). |
| `NFR4.2` | **Host Resource Envelope**: Maintain `<= 10%` of one CPU core and `<= 256 MiB` RSS under `6` concurrent tabs with `5 Hz` status and `1 Hz` map broadcasts (`BR1.8`, `BR1.10`). |
