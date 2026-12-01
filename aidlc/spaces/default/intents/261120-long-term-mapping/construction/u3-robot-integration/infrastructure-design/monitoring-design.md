# U3 Robot Integration Monitoring Design

## Metrics & KPIs

| Metric | Source | Threshold | Why it matters |
| --- | --- | --- | --- |
| Link startup | C2 startup and C3 handshake result | At most 5 s | Failed startup leaves the system stopped and identifies the cause. |
| Required stream age | Adapter monotonic age and C1 status | LiDAR 500 ms, wheel feedback and IMU 200 ms, drive 250 ms | Stale required input revokes motion and is visible to the operator. |
| Link heartbeat | Controller health frames received by laptop | 10 Hz nominal. Three consecutive missed heartbeats trigger link-drop inhibition. | Makes a hard link drop visible even if an individual telemetry stream has not yet expired. |
| C1 inhibition event latency | Laptop fault-detection and publication timestamps | At most 50 ms from detection | Measures the laptop's event publication independently of the controller stop. |
| Watchdog and output stop | Controller-local command, expiry and output timestamps | 250 ms watchdog. Zero PWM within 100 ms of expiry or fault. | Distinguishes local watchdog expiry from link recovery or laptop acknowledgement. |
| Processing and resource budgets | Adapter timing and host measurements, firmware buffer accounting | Adapter at most 10 ms p95, 128 MiB RSS and 5% single-core CPU. Controller buffers at most 64 KiB. | Verifies the design under sustained mixed traffic. |

## Alerts

| Alert | Condition | Severity | Routes to |
| --- | --- | --- | --- |
| Physical profile failed to start | Invalid local config or permissions, incompatible or unreachable peer, startup timeout | Blocking | Local operator status and laptop diagnostic log |
| Motion inhibited | Link drop, invalid or stale required input, expired watchdog or controller fault | Blocking | C1 state and retained event, local operator status, controller diagnostic output |
| Input pressure or rejected frames | Queue overflow, repeated malformed/authentication failures or incomplete scan reassembly | Diagnostic unless motion is inhibited | Rate-limited local log and per-stream health |

## SLIs / SLOs

| SLI | SLO target | Measurement window |
| --- | --- | --- |
| Adapter processing latency | p95 at most 10 ms under the design workload | Two-hour sustained streaming run |
| Fault notification and controller fail-safe | Meet the independent event-publication and zero-output bounds above for each applicable fault | Each fixture injection and the corresponding supervised physical check |
| Reconnect safety | Old windows stay revoked. A recovered link never clears the explicit resume requirement. | Each loss/reconnect and stale-command replay case |

## Logs & Tracing

| Surface | Configuration |
| --- | --- |
| Local structured log | Rotate at three 10 MiB files. Aggregate frame-drop and malformed warnings to at most one summary per second. Exclude keys and raw sensor arrays. |
| Local correlation | Include the relevant gate, connection, controller, session, authorization and fault identifiers plus monotonic timestamps. Keep laptop and controller timings in their respective clock domains. |
| Operator view | Use C1-derived status for per-stream freshness, last accepted sequence, active cause and unresolved faults. Use C6 records to inspect revision-bound fixture and physical outcomes. |

The commissioning record tracks actual Wi-Fi behavior, sensor timing and hardware stopping separately from automated fixture evidence.

## Sources

- [U3 observability](../nfr-design/observability-design.md), [performance](../nfr-design/performance-design.md), and [reliability](../nfr-design/reliability-design.md) designs
- [C1 and C6](../../../inception/contract-design/contract-summary.md)
