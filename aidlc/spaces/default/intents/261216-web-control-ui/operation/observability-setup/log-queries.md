# Structured Log Queries — `web-control-ui`

## Upstream Provenance

Aligned with `u2-web-control-gateway` `monitoring-design.md` (`AuditLogger` in `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py`), `u1` `physical_robot_adapter.py` structured events, `security-design.md` (redaction), `reliability-design.md`, and `performance-design.md`.

## Log Schema (`amr_web_gateway` JSON Lines)

Every safety-relevant event is written as one redacted JSON object per line to stderr (or the launch log file under `$ROS_LOG_DIR`):

```json
{"ts":"2026-12-17T11:30:00.123Z","monotonicNs":123456789000,"event":"mode_switch","level":"INFO","profile":"simulation","controlEpoch":3,"clientSessionId":"tab-1","details":{"targetMode":"manual","accepted":true}}
```

## Local Saved Triage Queries (`jq` — 100% Offline, Zero Cloud Logs Insights)

### 1. Critical Deadman & IPC Stop Failures (`AL-01` / `SLO-01`)
```bash
jq -c 'select(.event == "stop_ipc_failed" or .event == "drive_lease_expired" or .level == "ERROR")' "$GATEWAY_LOG"
```

### 2. Control Ownership Transfers, Takeovers & `3.0 s` Stale-Tab Revocations
```bash
jq -c 'select(.event | IN("control_granted","control_released","control_takeover","control_revoked_stale","control_rejected"))' "$GATEWAY_LOG"
```

### 3. Mapping Pause/Resume & Stationary Mode-Switch Audit Trail
```bash
jq -c 'select(.event | IN("mapping_stop","mapping_resume","mode_switch","mode_switch_rejected"))' "$GATEWAY_LOG"
```

### 4. Security & Protocol Rejections (`> 64 KiB`, Stale Epoch, Path Traversal, `AL-07`)
```bash
jq -c 'select(.event | IN("ws_frame_rejected","drive_rejected","http_rejected","startup_failed"))' "$GATEWAY_LOG"
```

### 5. Secret-Leakage Audit Verification (`SLO-06` — Must Return Zero Lines)
```bash
grep -Ein 'robot\.psk|amr_c3_key|shared_secret|BEGIN PRIVATE KEY' "$GATEWAY_LOG" || echo "OK: zero secret matches"
```

### 6. Error-Rate Summary by Event Type
```bash
jq -rs 'group_by(.event) | map({event: .[0].event, count: length}) | sort_by(-.count)' "$GATEWAY_LOG"
```
