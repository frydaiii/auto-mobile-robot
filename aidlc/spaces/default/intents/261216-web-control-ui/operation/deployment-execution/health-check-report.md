# Health Check Validation Report — `web-control-ui`

## Upstream Provenance

Consolidates live health endpoint, runtime resource, and security health validation across `deployment-log.md`, `smoke-test-results.md`, `environment-inventory.md`, and `construction/build-and-test/test-results.md`.

## Service Health Endpoints & Signals

| Component | Health Probe | Expected Healthy State | Verified State |
| --- | --- | --- | --- |
| `amr_web_gateway` HTTP & Static Assets | `GET /api/v1/health` (`Cache-Control: no-store`) | `HTTP 200`, `apiVersion: "1.0.0"`, `staticAssetsReady: true`, `status: "ok"` (when mapping & motion-gate sockets connected) or `"degraded"` (when standalone) | **VERIFIED** (`HTTP 200`, `staticAssetsReady: true`, graceful `"degraded"` standalone) |
| `amr_web_gateway` WebSocket Session | `WS /ws/v1/session` | `101 Switching Protocols` + immediate `welcome` (`apiVersion: "1.0.0"`) + `5 Hz` `status_snapshot` | **VERIFIED** (`welcome` + `6`-client concurrent `5 Hz` broadcast) |
| `amr_web_gateway` Resource Footprint | `/proc/<pid>/status` (`VmRSS`) & `/proc/<pid>/stat` under `6` concurrent WS clients | `<= 256 MiB` RSS and `<= 10.0%` of one CPU core (`NFR4`) | **VERIFIED** (`26.70 MiB` RSS, `0.48%` of one CPU core) |
| `LaptopMappingService` IPC (`U1`) | `laptop_status.sock` (`status`) + `laptop_map.sock` (`get_map`) | `0700` dir, `SO_PEERCRED` UID match, non-blocking `<= 8 MiB` stream | **VERIFIED** (`test_u1_runtime_bridges.py`, `test_u2_web_control_server.py`) |
| `SimulationProfile` & `PhysicalRuntime` Motion Gates (`U1`) | `operator.sock` / `physical_operator.sock` (`state`) | Normalized `C-IPC-02` velocity/stationarity/inhibit state, `180 ms` physical / `280–300 ms` sim deadman stop | **VERIFIED** (software + native C++ `u3_robot_fixture` loopback; physical hardware remains `pending-physical-check` per `NFR9`) |

## Operational Sign-Off

- Local software and simulation deployment health checks are **GREEN**.
- Physical robot production health checks remain explicitly separated under supervised hardware commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`, `NFR9`).
