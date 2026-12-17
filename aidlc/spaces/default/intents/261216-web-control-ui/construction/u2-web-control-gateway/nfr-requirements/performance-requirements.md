# Performance Requirements — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Target & Measurement |
| --- | --- |
| `NFR1.1` | **Deadman Cutoff Latency**: Host `ManualDriveLease` cutoff executes within `<= 180 ms` (`physical`, well below `200 ms` contract / `250 ms` ESP32-S3 watchdog) and `<= 280 ms` (`simulation`, below `300 ms` contract) via non-blocking `50 ms` coordinator ticks (`BR1.5`). |
| `NFR1.2` | **Explicit `drive_stop` & Control Action Latency**: `drive_stop` from active controller dispatches `{"op": "stop"}` to `U1` within `<= 25 ms` p95 on the host (keeping end-to-end LAN stop `<= 50 ms`) without waiting on slow `pause`/`resume` or `switch_mode` polls (`BR1.6`). |
| `NFR2.1` | **Telemetry Push Cadence**: `status` broadcasts to all connected WebSocket clients at `>= 5 Hz` (`<= 200 ms`) plus immediate push on any ownership, mode, mapping-phase, or inhibit transition (`BR1.9`, `BR1.10`). |
| `NFR2.2` | **Occupancy Map Projection Latency**: `zlib` decompression + `rle-u16le-i8-base64` encoding of a `400x400` (`160,000`-cell) occupancy grid completes in `<= 25 ms` on host CPU and pushes on `mapRevision` change at `>= 1 Hz` (`BR1.8`). |
