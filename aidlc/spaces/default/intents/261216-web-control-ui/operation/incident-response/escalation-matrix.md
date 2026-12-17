# Escalation Matrix — `web-control-ui`

## Upstream Provenance

Aligned with `incident-plan.md`, `runbooks.md`, `dashboards.md`, `alarms.md`, `u1`–`u4` `reliability-design.md`, `security-design.md`, `infrastructure-specification.md`, and `operation.md`.

## Escalation Tiers & Contact Roles

| Tier | Role | Contact Channel (Local / Offline-Capable) | Responsibilities & Authority | Escalation Trigger |
| --- | --- | --- | --- | --- |
| **Tier 1** | On-Site Robot Operator | Physical presence at Ubuntu 26.04 laptop & robot floor | Immediate physical power/motor cutoff (`C-06`), `SIGTERM` launch halt, UI/terminal health check (`RB-01`–`RB-06`), `with_web_gateway:=false` isolation, evidence capture | Escalate immediately to Tier 2 on any P1 (`AL-01`) or unresolved P2 (`> 15 min`) |
| **Tier 2** | Robot Software Maintainer (Repo Owner) | Local workstation handoff / `frydaiii/auto-mobile-robot` GitHub Issues | Redacted JSON audit-log analysis (`log-queries.md`), side-by-side release rollback (`rollback-runbook.md`), fail-first TDD fix (`>= 90%` coverage), P1/P2 post-incident review | Escalate to Tier 3 on physical motor/sensor/ESP32-S3 hardware or `CONTROLLER_OUTPUT_FAULT` |
| **Tier 3** | Hardware & Firmware Commissioning Owner | Local bench handoff (`firmware/esp32_robot_controller/COMMISSIONING.md`) | USB serial bench diagnostics (`scripts/hw_verify.py` + `bench_diag.ino`), ESP-IDF `v6.1.1` firmware verification/flashing, NVS/`robot.psk` provisioning, supervised floor re-commissioning (`NFR9`) | Final physical safety sign-off before returning hardware to service |

## Alert-to-Runbook Routing Matrix

| Alert ID | Severity | Primary Runbook | Tier 1 Action | Tier 2 / Tier 3 Escalation |
| --- | --- | --- | --- | --- |
| `AL-01` (`stop_ipc_failed`) | **P1** | `RB-01` | Immediate physical stop + `Ctrl-C` launch halt | Immediate Tier 2 (+ Tier 3 if physical hardware involved) |
| `AL-02` (`HARDWARE_INHIBITED`) | **P1/P2** | `RB-02` | Verify physical clearance & stationary state | Tier 2 if IPC/gate bug; Tier 3 if `CONTROLLER_OUTPUT_FAULT` / C3 hardware |
| `AL-03` (`BACKEND_UNAVAILABLE`) | **P2** | `RB-03` | Inspect `/api/v1/health` & restart unified launch | Tier 2 if crash repeats |
| `AL-04` / `AL-05` (Stale pose/map) | **P3** | `RB-05` | Check Wi-Fi, `slam_toolbox`, `/odom`, tab count | Tier 2 if recurring across sessions |
| `AL-06` (RSS `> 180 MiB` / CPU `> 7%`) | **P3** | `RB-05` | Close excess tabs & capture `/proc/<pid>` metrics | Tier 2 for profiling in `feedback-optimization` |
| `AL-07` (Malformed/hostile LAN frames) | **P2** | `RB-06` | Rebind `web_host:=127.0.0.1` + check Wi-Fi AP clients | Tier 2 security & audit review |
| `AL-08` (CI/Release gate failure) | **P2** | `rollback-runbook.md` | Do not install unverified candidate archive | Tier 2 fix before next candidate build |
