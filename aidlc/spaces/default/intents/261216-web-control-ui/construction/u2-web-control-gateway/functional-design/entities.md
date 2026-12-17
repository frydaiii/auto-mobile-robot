# Domain Entities & State Models — `u2-web-control-gateway`

## Upstream Provenance

Derived from `unit-of-work.md`, `unit-of-work-story-map.md`, `stories.md`, `requirements.md`, `components.md`, `contract-summary.md`, `mockups.md`, `mockups-preview.html`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## 1. Pure-Python Entities (`ros2_ws/src/amr_bringup/amr_bringup/web_control/`)

All core domain entities use frozen dataclasses (`@dataclass(frozen=True)`) with fail-closed `__post_init__` validation and injected integer monotonic nanosecond clocks (`time.monotonic_ns`). Internal Python attributes use `snake_case` and serialize explicitly to `C-UI-01` / `C-UI-02` `camelCase` wire JSON via dedicated `.to_wire()` methods.

| Entity | Module | Identifier | Fields & Invariants |
| --- | --- | --- | --- |
| `ControlLease` | `coordinator.py` | `control_epoch: int` | `holder_session_id: str \| None`, `control_epoch: int >= 0`, `acquired_ns: int`, `last_heartbeat_ns: int`, `expires_at_ns: int`. Monotonic `control_epoch` increments on every acquisition, takeover, release, disconnect, or `3.0 s` stale-tab expiration. |
| `CoordinatorSessionState` | `coordinator.py` | `control_epoch: int` | Persistent coordinator state holding `speed_preset: str` (`'slow' \| 'normal'`, defaulting to `'slow'` and resetting to `'slow'` on every transition into `manual`), `last_client_seq: int >= 0` (reset to `0` on every `control_epoch` change), `ipc_drive_seq: int >= 0` (independent host-owned counter reset only when `(gate_epoch, mode_generation)` changes), and `in_flight_mode_target: str \| None`. |
| `ManualDriveLease` | `coordinator.py` | `last_applied_seq: int` | `holder_session_id: str \| None`, `control_epoch: int`, `last_applied_seq: int >= 0`, `linear_mps: float`, `angular_radps: float`, `speed_preset: str` (`'slow' \| 'normal'`), `expires_at_ns: int`, `active: bool`, `waiting_for_permission: bool`. Clamped deterministically to active preset bounds then passed through `CommandGate(require_bumpers=False)` (`±0.15 m/s`, `±0.60 rad/s`, `60 RPM` wheel cap); host lease expiry is `180 ms` (`physical`) / `280 ms` (`simulation`). |
| `MapViewSnapshot` | `projector.py` | `map_revision: int` | Valid non-empty map grid: `map_revision: int >= 0`, `map_id: str`, `map_classification: str` (`'known' \| 'discovering'`), `frame_id: str`, `width: int > 0`, `height: int > 0`, `resolution: float > 0`, `origin_x/y/yaw: float` (all finite), `occupancy_rle_base64: str`, `updated_monotonic_ns: int`. When `map_id == 'none'` or `hasMap == False`, the cached `MapViewSnapshot` is `None`. |
| `OperatorStatusSnapshot` | `projector.py` | `snapshot_seq: int` | Complete `C-UI-01` fields: `snapshotSeq`, `profile`, `robotMode`, `gateTransitionState`, `mappingPhase`, `mapClassification`, `canResumeMapping`, `ownershipState` (personalized per WS tab; NEVER `'controlling'` on HTTP `GET /api/v1/snapshot`), `controlEpoch`, `holderSessionId`, `pose` (`{x, y, yaw} \| None`), `poseValid`, `linearVelocityMps`, `angularVelocityRadps`, `stationary`, `speedPreset`, `poseAgeMs` (`int \| None`), `mapAgeMs` (`int \| None`), `driveInhibited`, `activeInhibitCode`, `activeInhibitMessage`. Global inhibits reflect persistent backend/gate/mapping health only (never per-tab command rejections). |
| `BrowserClientSession` | `server.py` | `client_session_id: str` | `client_session_id: str`, `remote_address: str`, `protocol_version: str` (`'1.0.0'`), `connected_at_ns: int`, `last_heartbeat_ns: int`, `last_sent_map_revision: int` (initialized to `-1` so connect/reconnect always resyncs full state), `outbound_queue` (bounded max `32` frames). |

## 2. Entity Ownership Diagram

```mermaid
flowchart LR
    WS["WebControlGateway (server.py)"] --> Coord["OperatorControlCoordinator (coordinator.py)"]
    WS --> Proj["LiveMapTelemetryProjector (projector.py)"]
    Coord --> IPC["LocalUnixIpcClients (ipc_clients.py)"]
    Proj --> IPC
    Coord -.->|"ControlLease & speedPreset only"| Proj
    IPC -->|"C-IPC-01 (0700 AF_UNIX)"| MapNode["laptop_mapping_node"]
    IPC -->|"C-IPC-02 (0700 AF_UNIX)"| GateNode["simulation_profile / physical_mapping"]
```
<!-- Text fallback: WebControlGateway in server.py delegates commands to OperatorControlCoordinator in coordinator.py and reads projections from LiveMapTelemetryProjector in projector.py. Coordinator supplies ControlLease ownership and speedPreset to Projector (never per-tab command rejections). Both domain components call LocalUnixIpcClients in ipc_clients.py off the asyncio loop over 0700 AF_UNIX sockets for C-IPC-01 and C-IPC-02. -->
