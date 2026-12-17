# Performance Validation Results — `web-control-ui`

## Upstream Provenance

Executed against the local installed `ros2_ws/install/` overlay (`Ubuntu 26.04.1 LTS`, `Python 3.14.4`, `Node.js v26.15.0`) per `load-test-plan.md`, `u1`–`u3` `performance-requirements.md`, `scalability-requirements.md`, `performance-design.md`, `scalability-design.md`, and `operation/observability-setup/dashboards.md`.

## Empirical Benchmark Summary

| Scenario | Samples | Target | Measured p50 | Measured p95 | Measured p99 / Max | Error Rate | Result |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| `PERF-01`: Host `400x400` RLE Encode (`projector.py`) | `30` | `<= 25 ms` | **`4.53 ms`** | **`4.73 ms`** | **`5.92 ms`** (`6,716 B` wire) | `0.0%` | **PASS** |
| `PERF-02`: Frontend `400x400` RGBA Rasterizer (`renderer.js`) *(Node.js V8)* | `30` | `<= 16 ms` | **`0.54 ms`** | **`0.91 ms`** | **`1.46 ms`** | `0.0%` | **PASS** *(Node.js)* |
| `PERF-03a`: Live `6`-Tab `5 Hz` `status` Broadcast Interval | `65` | `~200 ms` (`>= 5 Hz`) | **`201.26 ms`** | **`201.60 ms`** | **`201.60 ms`** | `0.0%` | **PASS** |
| `PERF-03b`: Live `6`-Tab WS Command RTT (`take_control` -> `command_result`) | `8` | `<= 50 ms` | **`0.44 ms`** | **`0.49 ms`** | **`0.49 ms`** | `0.0%` | **PASS** |
| `PERF-03c`: Live `6`-Tab Gateway Memory (`VmRSS`) | `2.5 s` window | `<= 256 MiB` | — | — | **`27.61 MiB`** max | `0.0%` | **PASS** |
| `PERF-03d`: Live `6`-Tab Gateway CPU (`%` of 1 core) | `2.5 s` window | `<= 10.0%` | — | — | **`0.40%`** | `0.0%` | **PASS** |
| `PERF-04`: Deadman Cutoff & C3 `STOP` (`amr_release_checks.sh quick`) | `313` tests | `<= 350 ms` cutoff (`180 ms` phys / `280–300 ms` sim) | Verified | Verified | `<= 180 ms` / `<= 280 ms` (`DriveState::stopped`, `Fault::none`) | `0.0%` | **PASS** |
| `PERF-05`: 2-Hour Endurance (`c5` / `c6`) | Release CI | `>= 7200 s` stable | — | — | Scheduled in `.github/workflows/amr-release.yml` (`workflow_dispatch`) | — | **Deferred to Release CI** |

## Bottleneck Analysis

1. **Occupancy Grid Serialization**: `160,000` cells (`400x400`) compress to **`6,716` bytes** (`23.8x` reduction) in **`5.92 ms` p99** — well below the `25 ms` budget and `< 0.1%` of the `8 MiB` stream cap. Even at `1000x1000` (`1M` cells), linear scaling stays comfortably within `~40 ms` at `1 Hz` map cadence and is cached per `(mapId, mapRevision)` in `StreamedMapServer`.
2. **Gateway Event Loop & Concurrency**: Serving `6` concurrent WebSocket clients (`5` viewers + `1` active command sender) consumes **`0.40%` of one CPU core** and **`27.61 MiB` RSS** with **`0.49 ms` p99** command RTT — confirming `ThreadPoolExecutor(max_workers=4)` and bounded per-client queues eliminate event-loop stalls.
3. **Frontend Canvas Redraw**: Pre-allocated `Uint8ClampedArray` RGBA rasterization runs in **`1.46 ms` p99** in Node.js V8. Real-browser GPU compositing (`drawImage(offscreenMap, 0, -height)`) and touch-gesture responsiveness on mobile Chrome/Safari remain for live operator verification when launching `run.sh web`.

## Capacity & Scaling Validation

- **Local Bounded Capacity (Non-Cloud)**: Cloud auto-scaling does not apply (`\$0` cloud budget). Bounded fail-closed limits are verified: `6` concurrent operator tabs (`27.61 MiB` RSS -> linear headroom for `20+` tabs if ever raised), `4` concurrent `laptop_map.sock` peers with `1.0 s` slow-peer eviction, `<= 64 KiB` client frame cap, and `<= 4,000,000` cell OOM cap.
- **Physical Commissioning Boundary (`NFR9`)**: All software and loopback latency measurements prove laptop/host software performance only and do not substitute for supervised physical Wi-Fi LAN floor commissioning.
