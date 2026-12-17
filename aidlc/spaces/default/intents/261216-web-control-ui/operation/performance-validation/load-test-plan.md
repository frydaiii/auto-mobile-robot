# Local Load & Performance Validation Plan — `web-control-ui`

## Upstream Provenance

Derived from `u1`–`u3` `performance-requirements.md`, `scalability-requirements.md`, `performance-design.md`, `scalability-design.md`, `operation/observability-setup/dashboards.md`, and `slo-config.md`. All benchmarks execute **100% locally and offline** on the Ubuntu 26.04.1 LTS target host against the installed `ros2_ws/install/` overlay.

## Workload Scenarios

| Scenario ID | Target | Workload Profile | Measured Metrics | Pass Criteria |
| --- | --- | --- | --- | --- |
| `PERF-01` | Host RLE Encoder (`projector.py`) | `30` iterations encoding a realistic `400x400` (`160,000`-cell) mixed wall/free/unknown occupancy grid to `rle-u16le-i8` | `p50`, `p95`, `p99` encode latency (`ms`) and wire size (`bytes`) | `p99 <= 25 ms`, wire size well under `8 MiB` cap |
| `PERF-02` | Frontend Occupancy Rasterizer (`renderer.js`) *(Node.js V8)* | `30` iterations rasterizing a `400x400` `Int8Array` into a pre-allocated `Uint8ClampedArray` RGBA buffer | `p50`, `p95`, `p99` rasterization time (`ms`) | `p99 <= 16 ms` (real-browser FPS check noted separately) |
| `PERF-03` | Live Installed `amr_web_gateway` (`6`-Tab Fan-Out) | `6` concurrent RFC 6455 WebSocket clients (`5` viewers + `1` controller issuing `take_control` commands) over `127.0.0.1` | `status_snapshot` inter-arrival `p50`/`p95`/`p99` (`ms`), WS command RTT `p50`/`p95`/`p99` (`ms`), `/proc/<pid>` max RSS (`MiB`) and CPU (`%` of 1 core) | `p50 ~ 200 ms`, command RTT `p99 <= 50 ms`, RSS `<= 256 MiB`, CPU `<= 10.0%` |
| `PERF-04` | Deadman & C3 Stop Safety Timing (`U1` + `U2` + `U3`) | Deterministic clock + live `asyncio` loopback + native C++ `u3_robot_fixture` C3 UDP verification (`amr_release_checks.sh quick`) | Host lease cutoff (`180 ms` physical / `280–300 ms` sim), explicit browser stop (`<= 50 ms`), C3 `DriveState::stopped` (`Fault::none`) | End-to-end cutoff `<= 350 ms`, `0` C3 watchdog inhibits on normal release |
| `PERF-05` | Long-Duration Endurance (`CI c5` / `c6`) | `2`-hour `unshare --net` live mapping (`c5`) + `2`-hour C3 UDP loopback endurance (`c6`) on self-hosted `amr-qualification` runner | Sustained RSS stability, zero deadlocks, zero dropped safety stops | Owned by `.github/workflows/amr-release.yml` release qualification (`workflow_dispatch`) |

## Scaling & Capacity Scope Note

This single-robot local workstation deployment does **not** use cloud horizontal auto-scaling (no AWS ASG/ECS). Instead, capacity is strictly bounded fail-closed on one laptop: `<= 6` concurrent operator tabs (with bounded per-client send queues preventing slow viewers from stalling the `Controlling` tab), `<= 4` concurrent `laptop_map.sock` IPC peers (`1.0 s` eviction deadline), and `<= 4,000,000` occupancy grid cells (`<= 8 MiB` cap).
