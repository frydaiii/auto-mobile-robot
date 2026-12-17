# Functional Specification — `u2-web-control-gateway`

## Upstream Provenance

Derived from `unit-of-work.md`, `unit-of-work-story-map.md`, `stories.md`, `requirements.md`, `components.md`, `contract-summary.md`, `mockups.md`, `mockups-preview.html`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## 1. Module Architecture & Non-Blocking Concurrency Model

All `U2` production code resides under `ros2_ws/src/amr_bringup/amr_bringup/web_control/` with zero third-party HTTP/WebSocket dependencies (100% Python 3.14 standard library + existing `amr_bringup.command_gate.CommandGate`):

1. **`ipc_clients.py`** — Owner-only `0700` `AF_UNIX` IPC adapters implementing `C-IPC-01` (`laptop_status.sock` `SOCK_SEQPACKET` `150 ms`, `laptop_operator.sock` `SOCK_SEQPACKET` `2000 ms`, `laptop_map.sock` `[uint32_be][json]` `SOCK_STREAM` `500 ms`) and `C-IPC-02` (`operator.sock` for `simulation` / `physical_operator.sock` for `physical`, passing `"protocol": "c-ipc-02"` on `mode` requests and `gateEpoch: str` + `modeGeneration: int` on `drive`). All timeouts/disconnects return structured unavailable dicts without raising unhandled exceptions.
2. **`coordinator.py`** — Pure-Python `OperatorControlCoordinator` using `CommandGate(require_bumpers=False)` and injected `clock_ns` (`time.monotonic_ns`). Owns `ControlLease`, `CoordinatorSessionState` (`speed_preset`, per-epoch `last_client_seq`, host-owned `ipc_drive_seq`, `in_flight_mode_target`), `ManualDriveLease`, `take_control`/`release_control`/`set_speed_preset`/`stop_mapping`/`resume_mapping`/`switch_mode`/`drive_hold`/`drive_stop`, `180 ms` (`physical`) / `280 ms` (`simulation`) drive-lease cutoff, `3.0 s` stale-tab revocation, and redacted JSON audit logging. All in-memory state transitions are short and lock-safe; blocking `AF_UNIX` IPC executes **outside** the state lock via an injected async/executor boundary so `50 ms` deadman ticks, `drive_stop`, and `>= 5 Hz` status fan-out are NEVER blocked by a `2.0 s` pause or `2.5 s` mode-switch poll.
3. **`projector.py`** — Pure-Python `LiveMapTelemetryProjector` implementing total ordered `Known`/`Discovering`/`No Map Loaded` classification, `zlib-i8-base64` -> `rle-u16le-i8-base64` encoding (splitting runs `> 65535`), grid validation with corrupt-frame retention, `No Map Loaded` cache clearing, `poseValid` normalization, independent `poseAgeMs`/`mapAgeMs` (`int | None`), persistent host-inhibit projection (`BACKEND_UNAVAILABLE > HARDWARE_INHIBITED > MAPPING_SAVING > MAPPING_RUNNING`), and per-tab `ownershipState` personalization.
4. **`server.py`** — Zero-dependency Python stdlib `asyncio` HTTP/1.1 + RFC 6455 WebSocket server (`WebControlGatewayServer`) + `amr_web_gateway` CLI entrypoint (`C-RUN-01`), offloading blocking `AF_UNIX` calls to a bounded `ThreadPoolExecutor(max_workers=4)` while running the `50 ms` coordinator tick, `200 ms` (`5 Hz`) status broadcaster, `1000 ms` (`1 Hz`) / on-change map poller, and bounded per-client send queues (`32` frames) on the event loop.

## 2. Command & Non-Blocking Async Fan-Out Flow

```mermaid
sequenceDiagram
    participant Tab as Browser Tab (U3)
    participant GW as WebControlGateway (asyncio loop)
    participant Coord as OperatorControlCoordinator
    participant Pool as Bounded IPC Executor
    participant IPC as U1 Unix Sockets

    Tab->>GW: WS connect (/ws/v1/session)
    GW-->>Tab: welcome (apiVersion=1.0.0) + read-only status (+ map if loaded)
    Tab->>GW: switch_mode (manual)
    GW->>Coord: precheck stationary & not holding (in-memory)
    GW->>Pool: op=mode(manual, protocol=c-ipc-02) [non-blocking]
    Pool->>IPC: SOCK_SEQPACKET mode
    IPC-->>Pool: transitionState=transitioning
    loop Every 50 ms up to 2.5 s (event loop stays free!)
        GW-->>Tab: status (gateTransitionState=transitioning)
        GW->>Pool: op=state
    end
    Pool-->>GW: mode=manual, transitionState=idle
    GW->>Coord: finish_mode_switch (reset speed_preset=slow)
    GW-->>Tab: command_result(accepted=true) + immediate status
```
<!-- Text fallback: Browser tab connects over WebSocket and receives welcome, read-only status, and current map if loaded. When switch_mode(manual) arrives, WebControlGateway runs fast in-memory stationarity/lease prechecks on OperatorControlCoordinator, dispatches blocking AF_UNIX IPC onto a bounded worker executor outside the lock, and polls state asynchronously every 50 ms up to 2.5 s so deadman ticks and 5 Hz status broadcasts keep running unblocked. -->
