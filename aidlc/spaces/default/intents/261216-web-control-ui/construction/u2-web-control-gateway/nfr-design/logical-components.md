# Logical Components — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Package Layout (`ros2_ws/src/amr_bringup/amr_bringup/web_control/`)

```mermaid
flowchart TD
    Main["server.py (CLI + asyncio HTTP/1.1 + RFC 6455 WS)"] --> Coord["coordinator.py (OperatorControlCoordinator + AuditLogger)"]
    Main --> Proj["projector.py (LiveMapTelemetryProjector + RLE)"]
    Main --> Pool["ThreadPoolExecutor(max_workers=4)"]
    Pool --> IPC["ipc_clients.py (C-IPC-01 & C-IPC-02 AF_UNIX)"]
    Coord --> Gate["amr_bringup.command_gate.CommandGate"]
```
<!-- Text fallback: server.py runs the CLI and asyncio HTTP/1.1 plus RFC 6455 WebSocket server, calling OperatorControlCoordinator in coordinator.py, LiveMapTelemetryProjector in projector.py, and executing blocking AF_UNIX IPC from ipc_clients.py on a 4-worker ThreadPoolExecutor. coordinator.py delegates hard velocity clamping to amr_bringup.command_gate.CommandGate. -->

- `ros2_ws/src/amr_bringup/amr_bringup/web_control/__init__.py`
- `ros2_ws/src/amr_bringup/amr_bringup/web_control/ipc_clients.py`
- `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py`
- `ros2_ws/src/amr_bringup/amr_bringup/web_control/projector.py`
- `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`
- `ros2_ws/src/amr_bringup/setup.py`: registers `amr_bringup.web_control` package and `amr_web_gateway = amr_bringup.web_control.server:main` console script.
