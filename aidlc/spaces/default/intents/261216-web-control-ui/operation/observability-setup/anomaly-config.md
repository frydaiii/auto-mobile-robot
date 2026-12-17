# Local Anomaly & Drift Detection Configuration — `web-control-ui`

## Upstream Provenance

Aligned with `slo-config.md`, `alarms.md`, `u1`–`u4` `performance-design.md`, `reliability-design.md`, `security-design.md`, `monitoring-design.md`, and `infrastructure-specification.md`. Uses deterministic local threshold & regression checks rather than cloud ML anomaly detectors (`\$0` cost, 100% offline).

## Runtime Behavioral Anomalies & Automatic Fail-Closed Responses

| Anomaly Pattern | Detection Mechanism | Automatic System Response | Operator Follow-Up |
| --- | --- | --- | --- |
| **Silent WebSocket / Stale Pose (`> 1.0 s`)** | `store.js` `250 ms` local freshness tick comparing `monotonicNow - lastStatusAt` & `poseAgeMs` | Renders `"Last updated Xs ago"` stale badge; if `Controlling` stops sending heartbeats, host revokes control after `3.0 s` | Check Wi-Fi signal & `amr_web_gateway` process health |
| **Stale Active Discovery Map (`> 3.0 s`)** | `store.js` freshness tick when `mapClassification == "discovering"` | Flags map stale without erasing last valid occupancy grid | Check `slam_toolbox` & `laptop_map.sock` health |
| **Corrupt or Oversized Map Frame** | `protocol.js` (`> 8 MiB` raw, `> 4,000,000` cells, invalid RLE) & `projector.py` metadata check | Rejects corrupt frame, retains last valid map with staleness indicator, logs `WARN` | Inspect `laptop_mapping_node` logs for SLAM grid anomalies |
| **Opposing / Stuck Input Keys** | `drive_controller.js` conflict check + `suppressedDirections` latch | Emits immediate `drive_stop` (`reason: "conflict"` / `"stop_button"` / `"spacebar"`) and suppresses motion until fresh release+press | None unless hardware keyboard sticks |
| **Rapid Reconnect Flapping (`>= 3` retries)** | `store.js` capped jittered backoff (`0.5 s -> 5.0 s`) | Transitions `Reconnecting` -> `Disconnected`, keeps `Read-Only Viewing`, falls back to `/api/v1/snapshot` | Inspect gateway stdout/stderr and host port binding |
| **Static Bundle / Packaging Drift** | `scripts/amr_release_checks.sh quick` (`build.mjs` `<= 150 KiB`, `test_u4_web_control_launches.py` manifest hash check, `release_archive.py`) | Fails CI `lint`/`quick` and blocks release archive publication | Run `node web-control-ui/scripts/build.mjs` and sync `web_static/` |
| **Coverage or Resource Budget Regression** | `amr_release_checks.sh quick` (`>= 90%` across Python/JS/C++) & `/proc/<pid>` probe (`<= 256 MiB` RSS / `<= 10%` CPU) | Blocks merge on `< 90%` coverage; flags `AL-06` if RSS `> 180 MiB` or CPU `> 7%` | Profile hot loops in `projector.py` / `server.py` |
