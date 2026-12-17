# Local Request & Command Correlation (Tracing) Configuration — `web-control-ui`

## Upstream Provenance

Aligned with `u1`–`u4` `performance-design.md`, `reliability-design.md`, `security-design.md`, `monitoring-design.md`, `infrastructure-specification.md`, and `contract-summary.md` (`C-UI-01`, `C-IPC-01`, `C-IPC-02`). Replaces cloud AWS X-Ray with zero-dependency local monotonic correlation identifiers (`\$0` cloud budget, 100% offline).

## End-to-End Correlation Chain

```mermaid
flowchart LR
    UI["web-control-ui (tabId, requestId, controlEpoch, seq)"] --> GW["amr_web_gateway (clientSessionId, controlEpoch, ipcDriveSeq, snapshotSeq)"]
    GW --> MAP["LaptopMappingService (mapId, mapRevision, poseMonotonicNs)"]
    GW --> GATE["SimulationProfile / PhysicalRuntime (gateEpoch, modeGeneration, authorization_id)"]
    GATE --> ESP["ESP32-S3 C3 UDP (authorization_id, seq, valid_until_ms)"]
```
<!-- Text fallback: web-control-ui tags outbound frames with requestId, controlEpoch, and per-epoch seq; amr_web_gateway correlates clientSessionId and controlEpoch to host ipcDriveSeq and snapshotSeq; LaptopMappingService tags mapId, mapRevision, and poseMonotonicNs; SimulationProfile and PhysicalRuntime fence commands with gateEpoch, modeGeneration, and monotonic authorization_id down to ESP32-S3 C3 UDP frames. -->

## Correlation Identifier Specification

| Identifier | Origin | Propagated Through | Purpose in Triage |
| --- | --- | --- | --- |
| `clientSessionId` | `amr_web_gateway` (`welcome`) | All gateway audit logs & ownership events | Ties WebSocket connect/disconnect, takeover, and stale revocation to one browser tab |
| `controlEpoch` | `OperatorControlCoordinator` (monotonic `int`) | `welcome` -> browser commands -> `AuditLogger` | Proves stale/demoted tabs are fenced fail-closed on takeover or reconnect |
| `requestId` | `web-control-ui` command frame | `command_result` + gateway audit log | Pairs UI click (`Stop Mapping`, `Switch to Manual`, `Switch to Auto`, `Resume`, `Take Control`) with exact host outcome & latency |
| `seq` / `ipcDriveSeq` | Dual-domain monotonic counters (`U3` / `U2`) | `drive_hold` / `drive_stop` -> `C-IPC-02` `drive` | Proves out-of-order frames are dropped and stop latency (`monotonicNs` delta) stays `<= 350 ms` |
| `gateEpoch` & `modeGeneration` | `SimulationModeGate` / `PhysicalMotionGate` | `C-IPC-02` `state` & `drive` | Prevents a manual drive frame from crossing a mode switch or gate restart |
| `authorization_id` | `PhysicalMotionGate` (monotonic `uint32`) | C3 `DRIVE_PERMISSION` / `DRIVE` / `STOP` | Correlates each manual hold session cleanly with ESP32-S3 controller state transitions |
| `mapRevision` & `snapshotSeq` | `LaptopMappingService` / `projector.py` | `laptop_map.sock` -> WS `map_update` / `status_snapshot` | Diagnoses stale map updates, corrupt-frame retention, and reconnect resync |

## Timing Instrumentation

- All latency spans (`startupMs`, `drive_lease_expired` elapsed ms, `mode_switch` duration, `rle_encode_ms`) use monotonic clocks (`time.monotonic_ns()` on host, `performance.now()` in browser) so NTP/wall-clock jumps never corrupt safety timers or traces.
