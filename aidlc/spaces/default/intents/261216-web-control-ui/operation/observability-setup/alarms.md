# Local Alerting & Threshold Definitions — `web-control-ui`

## Upstream Provenance

Aligned with `slo-config.md`, `u1`–`u4` `performance-design.md`, `security-design.md`, `reliability-design.md`, `monitoring-design.md`, `infrastructure-specification.md`, and `operation.md` (alerting thresholds strictly below SLO breach to allow remediation before failure).

## Operator-Facing & Log-Level Alert Rules (100% Local, Zero Cloud SNS/PagerDuty)

| Alert ID | Component | Trigger Condition (Pre-Breach Threshold) | SLO Protected | Severity | Local Notification Surface & Immediate Action |
| --- | --- | --- | --- | --- | --- |
| `AL-01` | `amr_web_gateway` / `U1` | `event == "stop_ipc_failed"` (`count >= 1`) | `SLO-01` (`<= 350 ms` deadman) | **P1 (Critical)** | `ERROR` JSON log + immediate `InhibitBanner` (`role="alert"`); operator halts robot via physical switch / `Ctrl-C` and inspects motion-gate socket (`incident-response/runbooks.md`) |
| `AL-02` | `PhysicalRuntime` / `SimulationProfile` | `hardwareInhibited == true` or `faultReason != ""` | `SLO-01`, `NFR1` | **P1 (Critical)** | `WARN`/`ERROR` log + persistent `HARDWARE_INHIBITED` `role="alert"` banner; manual driving blocked fail-closed until fault cleared |
| `AL-03` | `amr_web_gateway` | `GET /api/v1/health` `status == "degraded"` (`mappingConnected == false` or `gateConnected == false`) for `>= 2 s` | `SLO-02` (`99.5%` availability) | **P2 (High)** | `WARN` log + `BACKEND_UNAVAILABLE` `role="alert"` banner; disables mode/drive controls; operator restarts missing ROS node |
| `AL-04` | `web-control-ui` / `U2` | `poseAgeMs > 800 ms` (warns before `1000 ms` stale threshold) or `status_snapshot` interval `> 180 ms` | `SLO-03` (`<= 200 ms` telemetry) | **P3 (Warning)** | Pre-breach log warning; at `> 1000 ms` UI displays `"Last updated Xs ago"` stale badge |
| `AL-05` | `LaptopMappingService` / `U2` | `mapAgeMs > 2500 ms` during active `Discovering Map` (warns before `3000 ms` stale threshold) | `SLO-04` (`<= 1.0 s` map refresh) | **P3 (Warning)** | Pre-breach log warning; at `> 3000 ms` UI displays stale map indicator |
| `AL-06` | `amr_web_gateway` | Process `VmRSS > 180 MiB` (`70%` of `256 MiB` limit) or CPU `> 7.0%` of 1 core (`70%` of `10%` limit) for `>= 10 s` | `SLO-05` (`NFR4` resource budget) | **P3 (Warning)** | Local workstation diagnostic warning before hitting `256 MiB` / `10%` cap; inspect `activeViewers` and map size |
| `AL-07` | `amr_web_gateway` | `ws_frame_rejected` (`> 64 KiB` / malformed / stale `controlEpoch`) `>= 5` in `60 s` or repeated HTTP `404` path traversal probes | `SLO-06` (`NFR3` security) | **P2 (High)** | `WARN` JSON audit event; operator checks LAN devices on Wi-Fi network or restricts `--host 127.0.0.1` |
| `AL-08` | CI / Release Pipeline | Any layer coverage `< 90%`, `web_offline_smoke` failure, or `scripts.amr_release verify` non-zero exit | `NFR6`, `C-PKG-01` | **P2 (Build Block)** | GitHub Actions job failure blocks merge/release promotion; never bypassed |

## Escalation Path

Single-operator local robotics team: **On-Site Operator (immediate local safety stop & UI/terminal inspection) -> Robot Software Maintainer (log triage, rollback per `rollback-runbook.md`, and post-incident review in `incident-response/`)**.
