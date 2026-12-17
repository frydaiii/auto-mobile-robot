# Technology Stack Decisions — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

## Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| HTTP/1.1 & RFC 6455 WebSocket Runtime | **100% Python 3.14 Standard Library (`asyncio`, `hashlib`, `base64`, `struct`, `json`, `mimetypes`, `socket`, `zlib`, `concurrent.futures`)** | Zero third-party Python HTTP/WS libraries (`aiohttp`/`fastapi`/`websockets`) are installed in the target offline `ros-lyrical` Python environment; pure stdlib guarantees `$0` permissive licensing, zero supply-chain/network install friction, tiny relocatable release archives, and full control over `64 KiB` pre-allocation framing and strict CSP headers. |
| Velocity Safety Limiter | **Existing `amr_bringup.command_gate.CommandGate(require_bumpers=False)`** | Reuses the proven, `100%`-covered differential-drive speed limiter (`0.15 m/s`, `0.60 rad/s`, `60 RPM` wheel cap) directly inside `OperatorControlCoordinator`. |
| Concurrency Boundary | **`asyncio` single event loop + `ThreadPoolExecutor(max_workers=4)` for blocking `AF_UNIX` IPC** | Guarantees `50 ms` deadman ticks, `drive_stop`, and `>= 5 Hz` status fan-out are never blocked by `2.0 s` pause/resume or `2.5 s` mode-switch polling. |
| Test & Coverage Tooling | **`pytest` + `coverage` (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`)** | Native fit with `scripts/amr_release_checks.sh quick` and team `>= 90%` branch-coverage mandate. |
