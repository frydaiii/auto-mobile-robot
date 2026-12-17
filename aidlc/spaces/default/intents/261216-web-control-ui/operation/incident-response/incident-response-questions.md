# Incident Response Clarifying Questions — `web-control-ui`

All five incident response decisions are grounded in `requirements.md` (`NFR1`, `NFR3`, `NFR4`, `NFR8`, `NFR9`), `dashboards.md`, `alarms.md`, `u1`–`u4` `reliability-design.md`, `security-design.md`, and `infrastructure-specification.md`. Zero cloud incident management tools (AWS Incident Manager / SSM / AWS Backup) are used (`\$0` cloud budget, 100% offline local operation).

## Q1: Most Likely Failure Modes
- **Status**: Grounded in `alarms.md` & `reliability-design.md`
- **Answer**: (1) Wi-Fi drop or mobile screen lock during manual drive, (2) motion-gate IPC failure (`stop_ipc_failed`) or physical `HARDWARE_INHIBITED` / ESP32 C3 watchdog inhibit, (3) `amr_web_gateway` port conflict / backend ROS node crash (`BACKEND_UNAVAILABLE`), (4) stale/corrupt occupancy grid or `Pose Unavailable` localization loss, and (5) unauthorized LAN traffic / malformed WebSocket frames.

## Q2: Escalation Paths & On-Call Model
- **Status**: Grounded in solo/small robotics team model (`team.md`)
- **Answer**: Single-site local operator team (zero 24/7 cloud pager rotation): **Tier 1: On-Site Robot Operator** (immediate physical safety stop, UI/terminal triage, rollback) -> **Tier 2: Robot Software Maintainer / Repository Owner** (audit-log analysis, fix & regression test, P1/P2 post-incident review) -> **Tier 3: Hardware / Firmware Commissioning Owner** (ESP32-S3 bench diagnostics via `scripts/hw_verify.py` & `COMMISSIONING.md`).

## Q3: Automated Fail-Closed Remediation
- **Status**: Implemented & verified across `U1`–`U3`
- **Answer**: Automatic host deadman velocity zeroing (`180 ms` physical / `280–300 ms` simulation), explicit C3 `STOP` before `250 ms` ESP32 watchdog, browser blur/visibility/conflict `drive_stop`, `3.0 s` stale-tab ownership revocation, corrupt-map retention, and fail-closed `503` / `Read-Only Viewing` on reconnect. Zero automatic physical motor re-enabling after fault.

## Q4: Incident Communication Procedures
- **Status**: Grounded in local operator workflow
- **Answer**: Live browser `role="alert"` `InhibitBanner` for all connected tabs on the local LAN, local terminal stderr JSON audit log capture, and a written post-incident review filed under `aidlc/` / repository issue tracker for every P1/P2 incident (`operation.md`).

## Q5: RTO & RPO Targets
- **Status**: Grounded in `requirements.md` (`NFR1`, `FR5.3`) & `LaptopMappingService` 20 s periodic checkpoints
- **Answer**:
  - **Safety-Stop RTO**: `<= 350 ms` automatic deadman zero-velocity cutoff (`<= 1 s` operator physical power/motor switch).
  - **Software/Gateway Service RTO**: `<= 2 min` (clean restart or `with_web_gateway:=false` isolation) / `<= 5 min` (side-by-side archive rollback to `$HOME/amr/<prev-version>/`).
  - **Saved Map RPO**: `<= 20 s` (periodic `LaptopMappingService` atomic checkpoint commits in external `--map-root`, backed up locally via `tar`/`rsync` outside `$HOME/amr/<version>/`).
