# Incident Response Plan & Post-Incident Review Process — `web-control-ui`

## Upstream Provenance

Aligned with `runbooks.md`, `escalation-matrix.md`, `dashboards.md`, `alarms.md`, `slo-config.md`, `u1`–`u4` `reliability-design.md`, `security-design.md`, `infrastructure-specification.md`, and `operation.md`.

## Severity Classification

| Severity | Definition | Target Acknowledge | Target Containment | Mandatory Post-Incident Review |
| --- | --- | --- | --- | --- |
| **P1 (Safety / Critical)** | Unintended robot motion, `stop_ipc_failed` (`AL-01`), deadman cutoff `> 350 ms`, CSP/offline bypass or `robot.psk` exposure (`SLO-06`) | Immediate (`< 1 min`) | Physical stop `< 5 s`; service halt `< 2 min` | **Required** (within 48 hours, before next physical run) |
| **P2 (High)** | Persistent `HARDWARE_INHIBITED` blocking operations (`AL-02`), `BACKEND_UNAVAILABLE` (`AL-03`), suspicious LAN abuse (`AL-07`), or broken release verification (`AL-08`) | `< 15 min` (during active session) | `< 15 min` (restart, `127.0.0.1` bind, or rollback) | **Required** (within 5 business days) |
| **P3 (Warning)** | Transient telemetry staleness (`AL-04`/`AL-05`), pre-breach RSS/CPU warning (`AL-06`), single corrupt map frame safely retained | Next operator check | `< 30 min` | Optional (track trend in `feedback-optimization`) |

## 5-Step Local Incident Lifecycle

1. **Detect & Halt Safely**: Alert fires via browser `role="alert"` banner, terminal JSON log, or operator observation. On any physical motion anomaly, cut physical robot power first (`RB-01`), then stop the ROS launch (`SIGTERM`).
2. **Preserve Evidence**: Copy the session's `amr_web_gateway` stderr JSON log, ROS `$ROS_LOG_DIR` folder, and `/api/v1/health` snapshot into a timestamped local directory (`$HOME/amr-incidents/<YYYYMMDD-HHMMSS>/`) — never including `robot.psk`.
3. **Contain & Recover**: Execute the matching runbook (`RB-01`–`RB-06`) or `rollback-runbook.md` (`with_web_gateway:=false` or `$HOME/amr/<prev-version>/`).
4. **Verify Health**: Run `bash scripts/amr_release_checks.sh quick` (or installed offline smoke) before declaring software recovered; run bench verification (`COMMISSIONING.md`) before resuming physical robot runs (`NFR9`).
5. **Post-Incident Review (Mandatory for P1 & P2 per `operation.md`)**: Complete the blameless postmortem template below and feed action items directly into `feedback-optimization` and fail-first TDD regression tests (`team.md`).

## Mandatory P1 / P2 Post-Incident Review Template

```markdown
# Post-Incident Review — INC-YYYYMMDD-NN (P1/P2)
- **Date / Duration**: <ISO UTC start -> end>, **MTTD**: <duration>, **MTTR**: <duration>
- **Affected Profile**: Simulation | Physical Robot (`<version>` / `<git-sha>`)
- **SLO Impact**: <SLO-01..SLO-06>

## Timeline (Monotonic & UTC Correlation)
- `<UTC>` (`monotonicNs=...`, `controlEpoch=...`, `requestId=...`): <event>

## Root Cause Analysis (5 Whys)
- Direct cause, contributing factors, and why automated/fail-closed checks did or did not catch it.

## Prevention & Action Items
- [ ] Fail-first TDD regression test added (`>= 90%` coverage preserved) — Owner / Due Date
- [ ] Runbook / alert threshold updated — Owner / Due Date
- [ ] Hardware bench re-commissioning completed (if physical) — Owner / Due Date
```
