# Local Observability Dashboards & Health Surfaces — `web-control-ui`

## Upstream Provenance

Derived from `u1`–`u4` `performance-design.md`, `security-design.md`, `reliability-design.md`, `monitoring-design.md`, `infrastructure-specification.md`, and `operation.md`. All observability runs **100% locally and offline** (zero AWS CloudWatch dashboards, zero external telemetry egress).

## Surface 1: Live Operator Browser HUD (`web-control-ui`)

Always-visible single-screen status bar driven by `5 Hz` `status_snapshot` updates (`/ws/v1/session`):

| Panel / Widget | Signal Displayed | Health & Error Indicator |
| --- | --- | --- |
| **Connection Badge** | `Connected` / `Reconnecting` / `Disconnected` | Paired icon + text; triggers `role="alert"` offline banner & immediate drive lockout |
| **Robot Mode Badge** | `Autonomous` / `Manual` | Reflects authoritative `SimulationModeGate` / `PhysicalMotionGate` state |
| **Control Ownership Badge** | `Controlling` / `Read-Only Viewing` / `No Active Controller` | Displays live exclusive `ControlLease` ownership |
| **Map State Badge** | `Known Map` / `Discovering Map` / `No Map Loaded` | Paired with stale warning when `mapAgeMs > 3000 ms` during active discovery |
| **Pose & Velocity HUD** | `Localized` / `Pose Unavailable`, `x/y (m)`, `yaw (deg)`, `v (m/s)`, `w (rad/s)` | Renders `"n/a"` when `poseValid = false` (never `(0, 0)`); flags stale when `poseAgeMs > 1000 ms` |
| **Prioritized Inhibit Banner** | `offline > host_inhibit > demotion_notice > command_rejection` | Plain-text escaped `role="alert"` (assertive) / `role="status"` (polite) |

## Surface 2: Local Workstation Diagnostics & Health CLI (`amr_web_gateway` + Host)

Operators and developers inspect real-time service health and error rates from a local terminal on the Ubuntu 26.04 laptop:

| Component | Health Metric | Error-Rate Metric | Local Inspection Command |
| --- | --- | --- | --- |
| `amr_web_gateway` (`U2`) | `GET /api/v1/health` -> `status` (`ok`/`degraded`), `staticAssetsReady`, `activeViewers`, `hasController`; `/proc/<pid>` RSS (`MiB`) & CPU (`%`) | Count of `stop_ipc_failed`, `drive_rejected`, `ws_frame_rejected`, `http_4xx_5xx` events per minute in JSON audit log | `curl -fsS http://127.0.0.1:8080/api/v1/health \| jq .` |
| `web-control-ui` (`U3`) | `ws_connected` state, `snapshotSeq` monotonicity, `400x400` redraw timing (`<= 16 ms`) | Count of corrupt map drops, reconnect attempts, and `/api/v1/snapshot` `503` fallbacks | Browser DevTools Console/Network (verify `0` external requests) |
| `LaptopMappingService` (`U1`) | `mappingConnected` in `/api/v1/health`, `poseValid`, `mapRevision`, `poseAgeMs` / `mapAgeMs` | `laptop_map.sock` peer evictions, oversized-header rejects, `EMSGSIZE` / malformed IPC errors | `amr_web_gateway` JSON audit log + `laptop_mapping_operator` status |
| `SimulationProfile` / `PhysicalRuntime` (`U1`) | `gateConnected`, `stationary`, `modeGeneration`, `gateEpoch`, C3 `DriveState` | `hardwareInhibited`, `faultReason`, `switch_failed` (`2.0 s` timeout), C3 watchdog/inhibit events | `amr_web_gateway` JSON audit log + `physical_robot_adapter` structured events |
| CI & Packaging Pipeline (`U4`) | `$work/reports/status.json` (`outcome: "passed"`), `web-smoke.json`, coverage JSONs (`>= 90%`) | Failed test count (`repository-tests.json`, `colcon-pytest.xml`, `firmware-host.xml`) | `jq . ros2_ws/build/amr-release/reports/status.json` |
