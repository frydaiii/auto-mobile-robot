# Observability Setup Clarifying Questions — `web-control-ui`

All five observability decisions are already grounded in `requirements.md` (`NFR1`, `NFR2`, `NFR4`, `NFR8`, `NFR9`), `u1`–`u4` `performance-design.md`, `security-design.md`, `reliability-design.md`, `monitoring-design.md`, and `infrastructure-specification.md`. Zero cloud telemetry services (CloudWatch/X-Ray/Datadog) are used (`\$0` budget, 100% offline per `project.md` §Forbidden).

## Q1: Golden Signals Tracked
- **Status**: Pre-affirmed (`NFR1`, `NFR2`, `NFR4`, `NFR8`)
- **Answer**: Latency (deadman cutoff `<= 350 ms`, `5 Hz` status broadcast `<= 200 ms`, `1 Hz` map refresh `<= 1.0 s`, `400x400` RLE `<= 25 ms`), Traffic (connected WS viewers `<= 6`, `drive_hold` `10 Hz` rate), Errors (`stop_ipc_failed`, `BACKEND_UNAVAILABLE`, `HARDWARE_INHIBITED`, rejected WS/IPC frames, corrupt map frames), Saturation (`amr_web_gateway` RSS `<= 256 MiB`, CPU `<= 10%` of 1 core, bounded WS send queues, `laptop_map.sock` `<= 4` peers).

## Q2: SLOs / SLIs
- **Status**: Pre-affirmed (`operation.md` §Observability + `NFR1`/`NFR2`/`NFR4`)
- **Answer**: Quantified rolling-30-day session SLOs defined in `slo-config.md` (`99.9%` deadman cutoff `<= 350 ms`, `99.5%` gateway health probe availability during active sessions, `99.0%` status cadence `<= 200 ms`, `99.0%` map refresh `<= 1.0 s`, `100%` secret-free log redaction).

## Q3: Dashboard Layouts
- **Status**: Pre-affirmed (`mockups.md`, `monitoring-design.md`)
- **Answer**: Two local offline surfaces (zero cloud dashboards): (1) the built-in browser operator HUD (`web-control-ui`: 5 header status badges, `poseAgeMs`/`mapAgeMs` staleness indicator, `InhibitBanner`), and (2) local workstation CLI diagnostics (`GET /api/v1/health`, structured JSON stderr audit stream, `/proc/<pid>` resource checks, and CI `$work/reports/*.json`).

## Q4: Log Retention & Aggregation
- **Status**: Pre-affirmed (`NFR8`, `C-04`)
- **Answer**: Structured single-line JSON events emitted to `amr_web_gateway` stderr / ROS 2 session log directory (`$ROS_LOG_DIR`, rotated locally by operator session, retained `30` days on laptop disk), with zero secrets (`robot.psk` redacted).

## Q5: Distributed Tracing / Correlation
- **Status**: Pre-affirmed (`C-UI-01`, `C-IPC-01`, `C-IPC-02`, `NFR8`)
- **Answer**: Offline end-to-end correlation via monotonic identifiers (`controlEpoch`, `clientSessionId`, `requestId`, `seq`, `ipcDriveSeq`, `snapshotSeq`, `mapRevision`, `gateEpoch`, `modeGeneration`, `authorization_id`) rather than cloud X-Ray.
