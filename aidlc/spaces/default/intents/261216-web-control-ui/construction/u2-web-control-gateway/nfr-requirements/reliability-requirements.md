# Reliability Requirements — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Target & Fault Behavior |
| --- | --- |
| `NFR5.1` | **Fail-Closed Deadman & Backend Unavailability**: Any controller disconnect, `3.0 s` missed `session_heartbeat`, or `180 ms`/`280 ms` missed `drive_hold` unconditionally issues `{"op": "stop"}` to the motion gate. Unreachable `U1` sockets degrade gracefully (`GET /api/v1/health` -> `degraded`, `GET /api/v1/snapshot` -> `503`, WS status -> `BACKEND_UNAVAILABLE` inhibit) and recover automatically when sockets return (`BR1.2`, `BR1.5`, `BR1.9`, `BR1.10`). |
| `NFR5.2` | **Clean Lifecycle & Determinism**: Deterministic exit codes (`0` clean `SIGINT`/`SIGTERM`, `2` invalid CLI/dir/assets, `3` bind failure), deferred `--startup-mode` retry, and corrupt-map frame retention (`BR1.8`, `BR1.11`). |
| `NFR9.1` | **Test Coverage & Hardware Evidence Boundary**: Enforce `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`, `branch = True`) across all `amr_bringup/web_control/*.py` modules via fail-first TDD; software/gateway tests never claim physical hardware commissioning readiness. |
