# Code Summary — `u2-web-control-gateway`

## Upstream Provenance

Implemented against `code-generation-plan.md`, `unit-test-instructions.md`, `functional-spec.md`, `rules.md`, `entities.md`, `performance-design.md`, `security-design.md`, `infrastructure-specification.md`, `contract-summary.md`, `unit-of-work.md`, and `requirements.md`.

## Files Created & Modified

| File | Responsibility |
| --- | --- |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/__init__.py` | Package marker for local offline web control gateway. |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/ipc_clients.py` | Owner-only `0700` `--runtime-dir` validation plus `C-IPC-01` (`laptop_status.sock`, `laptop_operator.sock`, length-prefixed `SOCK_STREAM` `laptop_map.sock`) and `C-IPC-02` (`operator.sock` / `physical_operator.sock` with `"protocol": "c-ipc-02"`, `gateEpoch: str`, `modeGeneration`) adapters with graceful unavailability degradation. |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/projector.py` | Pure-Python `LiveMapTelemetryProjector` implementing total ordered `Known`/`Discovering`/`No Map Loaded` classification, `zlib-i8-base64` -> `rle-u16le-i8-base64` encoding (splitting runs `> 65535`, `400x400 <= 25 ms`), corrupt-grid retention, `No Map Loaded` cache clearing, `poseValid` non-`(0, 0)` normalization, independent `poseAgeMs`/`mapAgeMs`, persistent inhibit precedence (`BACKEND_UNAVAILABLE > HARDWARE_INHIBITED > MAPPING_SAVING > MAPPING_RUNNING`), and per-client `ownershipState` (never `'controlling'` on HTTP snapshot). |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py` | Pure-Python `OperatorControlCoordinator` & redacted `AuditLogger` owning exclusive `ControlLease` + stationary takeover (`stationary and not drive_lease.active`), `release_control` stop dispatch, `3.0 s` stale-tab revocation, `Stop Mapping`/`Resume`, fail-fast stationary `Switch to Manual`/`Switch to Auto` + `SpeedPreset` `slow` reset + `set_speed_preset`, dual-domain `last_client_seq` vs. host-owned `ipc_drive_seq`, preset clamping + `CommandGate(require_bumpers=False)`, `180 ms`/`280 ms` deadman cutoff, and unconditional `drive_stop`. |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py` | Zero-dependency Python stdlib `asyncio` HTTP/1.1 + RFC 6455 WebSocket server (`WebControlGatewayServer`) & `amr_web_gateway` CLI (`C-RUN-01`) with `ThreadPoolExecutor(max_workers=4)` non-blocking IPC, strict CSP `default-src 'self'`, `nosniff`, `no-store`, `64 KiB` pre-read frame cap, fragmentation/masking/`PING`/`PONG`/`CLOSE`, bounded per-client send queues, `6`-tab fan-out, and deterministic exit codes (`0`/`2`/`3`). |
| `ros2_ws/src/amr_bringup/setup.py` | Registers `amr_bringup.web_control` package and `amr_web_gateway = amr_bringup.web_control.server:main` console script. |
| `ros2_ws/src/amr_bringup/test/test_u2_web_control_{ipc,projector,coordinator,server}.py` | Fail-first TDD unit & live `U1` AF_UNIX integration tests covering all `U2` rules and `>= 90%` Python branch coverage (`21/21` passing: `coordinator.py` `97.08%`, `ipc_clients.py` `93.10%`, `projector.py` `90.84%`, `server.py` `91.38%`, total `web_control` `93.11%`). |
