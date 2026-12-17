# Service Level Objectives (SLOs) & SLIs — `web-control-ui`

## Upstream Provenance

Quantified per `operation.md` §Observability from `requirements.md` (`NFR1`, `NFR2`, `NFR3`, `NFR4`, `NFR8`), `u1`–`u4` `performance-design.md`, `reliability-design.md`, `security-design.md`, `monitoring-design.md`, and `infrastructure-specification.md`.

## Quantified SLO Table (30-Day Rolling Operating Window)

| SLO ID | Service / Component | SLI Definition | Quantified Target & Window | Error Budget (30-Day Active Sessions) | Alerting Threshold (Pre-Breach) |
| --- | --- | --- | --- | --- | --- |
| `SLO-01` | Deadman Manual Cutoff (`U1` + `U2` + `U3`) | Percentage of manual hold releases, `STOP` presses, blur/disconnects, or lease expiries resulting in zeroed motion-gate velocity within `<= 350 ms` (and explicit C3 `STOP` before `250 ms` ESP32 watchdog) | **`>= 99.9%`** over a **30-day rolling window** | `0.1%` (any `stop_ipc_failed` triggers immediate P1 stop) | `>= 1` `stop_ipc_failed` event (`AL-01`) or lease-expiry dispatch `> 250 ms` |
| `SLO-02` | Local Gateway Availability (`amr_web_gateway`) | Percentage of `GET /api/v1/health` probes during active launched sessions returning `HTTP 200` with `status == "ok"` and `staticAssetsReady == true` | **`>= 99.5%`** over a **30-day rolling window** | `0.5%` | `status == "degraded"` for `>= 2 s` (`AL-03`) |
| `SLO-03` | Live Pose & Status Cadence (`U1` -> `U2` -> `U3`) | Percentage of connected session seconds where `status_snapshot` arrives at `>= 5 Hz` (`<= 200 ms` inter-arrival) and `poseAgeMs <= 1000 ms` | **`>= 99.0%`** over a **30-day rolling window** | `1.0%` | `poseAgeMs > 800 ms` or tick interval `> 180 ms` (`AL-04`) |
| `SLO-04` | Active Discovery Map Refresh (`U1` -> `U2` -> `U3`) | Percentage of active `Discovering Map` updates delivered end-to-end within `<= 1.0 s` (`400x400` RLE encode `<= 25 ms`) | **`>= 99.0%`** over a **30-day rolling window** | `1.0%` | `mapAgeMs > 2500 ms` during discovery (`AL-05`) or RLE encode `> 20 ms` |
| `SLO-05` | Host Resource Envelope (`amr_web_gateway`) | Percentage of steady-state 10-second samples (up to `6` concurrent WS tabs) staying within `<= 256 MiB` RSS and `<= 10.0%` of one CPU core | **`>= 99.5%`** over a **30-day rolling window** | `0.5%` | RSS `> 180 MiB` or CPU `> 7.0%` for `>= 10 s` (`AL-06`) |
| `SLO-06` | Offline Security & Secret Redaction (`U1`–`U4`) | Percentage of HTTP responses carrying `Content-Security-Policy: default-src 'self'` + `nosniff`, zero external network fetches, and zero `robot.psk` leakage in logs/responses | **`100.0%`** over a **30-day rolling window** | `0.0%` (zero tolerance) | Any CSP violation, `ws_frame_rejected` burst (`AL-07`), or failed offline smoke (`AL-08`) |

## Error Budget Policy

- Exhausting the `SLO-01` (`deadman cutoff`) or `SLO-06` (`security/offline`) budget immediately halts physical robot sessions and triggers a mandatory P1 post-incident review (`operation/incident-response/`) before resuming operations.
- Exhausting `SLO-02`–`SLO-05` prioritizes stability/performance fixes in the next `feedback-optimization` iteration before adding new UI features.
