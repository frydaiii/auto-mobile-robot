# Monitoring Design — `u1-robot-runtime-bridges`

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Metrics & KPIs

| Metric | Source | Threshold | Why it matters |
|---|---|---|---|
| Physical manual drive-lease cutoff | `PhysicalMotionGate` injected-clock tests & `physical.log` | `<= 180 ms` local C3 `STOP` (`>= 70 ms` ahead of `250 ms` watchdog) | Prevents ESP32-S3 `Fault::watchdog` on Wi-Fi drop (`NFR1.1`) |
| Passive live pose cadence | `laptop_status.sock` `poseMonotonicNs` | `>= 5 Hz` (`<= 200 ms` age while fresh) | Keeps manual-driving map marker fluid without `/map` updates (`NFR2.1`) |
| Map snapshot serialization time | `laptop_map.sock` `zlib` level-1 cache | `< 5 ms` per `400x400` revision, `< 1 ms` unchanged | Protects 20 Hz `step_once()` tick loop (`NFR2.2`) |
| Python branch coverage (`amr_bringup`) | `ros2_ws/.coveragerc` (`branch = True`) | `>= 90%` | Enforces team quality gate (`NFR6.1`) |

## Alerts

| Alert | Condition | Severity | Routes to |
|---|---|---|---|
| Hardware / Gate Inhibit | `hardwareInhibited == true` or `faultReason != null` on `operator.sock` / `physical_operator.sock` | Critical | `U2` status projection -> `U3` operator `InhibitBanner` + `physical.log` (`NFR8.1`) |
| Stale Pose / Map Telemetry | `poseMonotonicNs` or `mapMonotonicNs` stops advancing past TTL (`500 ms` ROS TF, `1.0 s` UI pose, `3.0 s` active map) | Warning | `U2` `poseAgeMs`/`mapAgeMs` -> `U3` staleness badge (`NFR8.1`) |
| Unauthorized Peer / Corrupt Frame | `SO_PEERCRED` mismatch, `EMSGSIZE`, or oversized `> 4 KiB` map request | Warning | Structured local log + immediate peer drop without crashing loop (`NFR3.1`, `NFR6.2`) |

## SLIs / SLOs

| SLI | SLO Target | Measurement Window |
|---|---|---|
| IPC tick-loop survival on fault/malformed inputs | `100%` zero unhandled exceptions | Continuous per test suite & 2-hour C5/C6 endurance (`NFR6.2`) |
| Physical C3 clean stop on release/lease expiry | `100%` `DriveState::stopped` (`Fault::none`) | Per manual press/release cycle (`NFR1.1`) |

## Logs & Tracing

`PhysicalMotionGate` emits secret-free structured JSON lines to rotating `physical.log` (3 × 10 MiB max) via `adapter.event()` covering inhibitions, manual mode transitions, `<= 180 ms` manual lease expiries, and explicit `clear_inhibit` recoveries (`NFR8.1`, `NFR3.2`). No cloud tracing exporter is used (`NFR5.1`).
