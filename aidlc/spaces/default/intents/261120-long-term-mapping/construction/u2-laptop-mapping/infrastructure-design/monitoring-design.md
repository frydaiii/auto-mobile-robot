# U2 Laptop Mapping Monitoring Design

## Metrics & KPIs

| Metric | Source | Threshold | Why it matters |
| --- | --- | --- | --- |
| Session response and status lag | Local CLI timestamps and coordinator revision timestamps | One second in the target-laptop run | Operator can distinguish accepted work and actual outcomes. |
| Committed watermark lag | Mapping admission and committed generation | Target capture and commit within 40 seconds combined. Freeze new progress at the 45-second cutoff. | Leaves margin under the 60-second progress-loss bound. |
| Recovery duration and result | Recovery attempt records | 60 seconds maximum. Both distinctive fixtures meet frozen pose limits. | Ambiguous pose never arms. |
| Gate stopped-output latency | Independent local gate evidence | 100 ms from expiry or earlier detected simulation fault | Validates control safety under representative load. |
| Support freshness | Receiver and mapped source observations | Stop support-based forwarding when the earlier 250 ms limit expires | A delayed heartbeat cannot extend motion authority. |
| Resource and queue high-water marks | Target-laptop fixture | Report peak CPU, resident memory, I/O and bounded queues | Detect overload effects during the two-hour fixture. |

## Alerts

| Alert | Condition | Severity | Routes to |
| --- | --- | --- | --- |
| Motion inhibited | Required data/control expiry, active grant expiry, or support invalidity | Immediate | Local CLI status and gate event snapshot |
| Save at risk | Commit lag approaches cutoff or a generation write fails | High | Local session status with prior committed watermark |
| Recovery timed out | Ambiguous placement at episode deadline | Operator action | Local status with map and attempt identity |
| Charging ready | Explicit charging request is durably stopped and token installed | Status | Local CLI and session snapshot |

## SLIs / SLOs

| SLI | SLO target | Measurement window |
| --- | --- | --- |
| Valid status response and request acknowledgement | Within one second, with p95 and maximum reported | Two-hour target-laptop run |
| Latest progress loss | At most 60 seconds | Every interruption point in the accepted workload |
| Recovery outcome and pose quality | Current pose and restart within 60 seconds in distinctive fixtures. Stopped failure by 60 seconds in the ambiguous fixture. | Each designated recovery run |
| Unexpected inhibition | Gate output stopped within simulation bounds and remains stopped until explicit resume requirements are met | Each injected fault trial |

## Logs & Tracing

| Surface | Configuration |
| --- | --- |
| CLI and RViz | Current map, pose validity, session phase, motion and latest commit. Use CLI for inhibition and save/recovery outcomes. |
| Local diagnostics | Bound the diagnostic ring. Correlate applicable request, session, map, recovery, epoch, generation and fault IDs with monotonic times. Exclude raw sensor payloads. |
| Authoritative state | Keep unresolved inhibition independently of history. Retrieve current gate status and pending events on reconnect. |
| Evidence | Export only revisioned test metrics, environment and outcomes via C5. |

## Sources

- [U2 NFR design](../nfr-design/logical-components.md), [reliability and placement](../nfr-design/reliability-design.md), and [performance](../nfr-design/performance-design.md)
- [U2 NFR design review](../nfr-design/reviews/review-02.md) and [robot and release contracts](../../../inception/contract-design/contract-summary.md)
