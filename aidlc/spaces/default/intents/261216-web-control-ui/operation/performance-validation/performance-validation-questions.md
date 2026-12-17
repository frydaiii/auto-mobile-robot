# Performance Validation Clarifying Questions — `web-control-ui`

All four performance validation decisions are grounded in `requirements.md` (`NFR1`, `NFR2`, `NFR4`), `u1`–`u3` `performance-requirements.md`, `scalability-requirements.md`, `performance-design.md`, `scalability-design.md`, and `operation/observability-setup/dashboards.md`.

## Q1: Expected Traffic Patterns (Steady State, Peak, Burst)
- **Status**: Pre-affirmed (`requirements.md` `NFR1`, `NFR2`, `NFR4`)
- **Answer**:
  - **Steady state**: `1` exclusive `Controlling` tab + up to `5` concurrent `Read-Only Viewing` tabs (`6` total WS sessions) receiving `5 Hz` `status_snapshot` broadcasts (`30` outbound WS frames/s) and `1 Hz` incremental `map_update` frames (`400x400` occupancy grid).
  - **Active manual drive peak**: `10 Hz` (`100 ms`) inbound `drive_hold` + `1.25 Hz` (`800 ms`) `session_heartbeat` from the `Controlling` tab alongside `5 Hz` broadcasts to all `6` tabs.
  - **Burst**: Simultaneous reconnect resync of all `6` tabs plus rapid `Take Control` / `Stop Mapping` / `Switch to Manual` / `STOP` transitions.

## Q2: Target Latency Percentiles (p50, p95, p99)
- **Status**: Pre-affirmed (`NFR1`, `NFR2`, `slo-config.md`)
- **Answer**:
  - Deadman stop cutoff (browser release / disconnect -> motion gate zero velocity): `<= 350 ms` p99 (`180 ms` physical / `280–300 ms` simulation host lease).
  - `5 Hz` `status_snapshot` cadence: `<= 200 ms` p50 / `<= 220 ms` p99.
  - `400x400` occupancy RLE encode (host `projector.py`): `<= 25 ms` p99.
  - `400x400` RGBA rasterization (frontend `renderer.js`): `<= 16 ms` p99.
  - Control command RTT (`take_control`, `drive_stop`): `<= 50 ms` p99 on local LAN.

## Q3: Sustained Throughput & Concurrency
- **Status**: Pre-affirmed (`NFR4`)
- **Answer**: Sustain `6` concurrent WebSocket sessions (`1` controller + `5` viewers) at `5 Hz` status + `1 Hz` map + `10 Hz` manual hold input within `<= 10.0%` of one CPU core and `<= 256 MiB` RSS on the Ubuntu 26.04 LTS operator laptop (`Ryzen 7 8745HS`).

## Q4: Likely Bottlenecks
- **Status**: Identified in `performance-design.md` & `scalability-design.md`
- **Answer**: (1) Host RLE encoding of large occupancy grids (`400x400`+) on the `asyncio` event loop, (2) slow mobile WebSocket receivers causing send-queue backpressure, (3) synchronous Unix socket IPC blocking the `50 ms` deadman timer, and (4) frontend main-thread canvas redraws competing with touch/pointer input. All four are mitigated by `zlib` level-1 caching, bounded per-client send queues, `ThreadPoolExecutor(max_workers=4)`, and reusable offscreen RGBA buffers.
