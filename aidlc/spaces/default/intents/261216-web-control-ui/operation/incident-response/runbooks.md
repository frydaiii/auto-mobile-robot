# Operational Runbooks — `web-control-ui`

## Upstream Provenance

Derived from `dashboards.md`, `alarms.md`, `u1`–`u4` `reliability-design.md`, `security-design.md`, `infrastructure-specification.md`, `rollback-runbook.md`, and `operation.md`. All runbooks execute **100% locally** on the Ubuntu 26.04 LTS operator laptop (zero cloud SSM dependencies).

## Escalation Contact Quick Reference

- **Primary (Immediate Safety & Local Triage)**: On-Site Robot Operator (local workstation + physical robot kill/power switch).
- **Secondary (Software/Gateway Root Cause & Rollback)**: Robot Software Maintainer (`frydaiii/auto-mobile-robot` repository owner, GitHub Issues / direct local handoff).
- **Hardware/Firmware Escalation**: Physical Commissioning Owner (`firmware/esp32_robot_controller/COMMISSIONING.md`, `scripts/hw_verify.py`).

---

## RB-01: Critical Stop / Motion-Gate IPC Failure (`AL-01` — P1)

- **Trigger**: `stop_ipc_failed` in `amr_web_gateway` stderr JSON log, or robot does not halt immediately on `STOP` / `Spacebar` / D-pad release.
- **Immediate Safety Action (< 5 s)**:
  1. On physical hardware, immediately cut robot motor power via the **physical hardware switch** (`C-06` — browser `STOP` is software-only, never an E-STOP).
  2. Press `Ctrl-C` (`SIGTERM`) in the ROS 2 launch terminal to terminate `amr_web_gateway` and motion-gate nodes.
- **Triage & Containment**:
  1. Save the gateway JSON log and run: `jq -c 'select(.event == "stop_ipc_failed" or .level == "ERROR")' "$GATEWAY_LOG"`.
  2. Verify `0700` runtime socket ownership (`ls -la "$RUNTIME_DIR"`) and confirm `simulation_profile_node` or `physical_mapping_node` did not crash.
  3. On physical hardware, inspect `physical_robot_adapter` C3 logs and run `scripts/hw_verify.py` on the bench (`wheels off floor`) before any floor motion (`NFR9`).
- **Recovery / Rollback**: Isolate the web surface (`with_web_gateway:=false`) or roll back to `$HOME/amr/<prev-version>/` (`rollback-runbook.md`). Mandatory P1 post-incident review before re-enabling physical web control.

## RB-02: Physical Hardware Inhibit or C3 Fault (`AL-02` — P1/P2)

- **Trigger**: Persistent `HARDWARE_INHIBITED` banner in UI (`hardwareInhibited == true` or `faultReason != ""`).
- **Immediate Action**:
  1. Do **not** blindly clear inhibits while the robot is obstructed or moving. Verify physical robot clearance and stationary wheels.
  2. Check `jq -c 'select(.event | IN("mode_switch_rejected","drive_rejected"))' "$GATEWAY_LOG"` and physical adapter logs to identify whether the inhibit came from C3 watchdog timeout, stale wheel feedback, or `CONTROLLER_OUTPUT_FAULT`.
  3. If the fault is recoverable (stationary, fresh telemetry, zero `CONTROLLER_OUTPUT_FAULT`), perform explicit stationary `clear_inhibit` recovery or restart the physical launch cleanly. If `CONTROLLER_OUTPUT_FAULT` persists, escalate to Hardware/Firmware Commissioning Owner (`COMMISSIONING.md`).

## RB-03: Gateway Degraded / Backend ROS Node Unavailable (`AL-03` — P2)

- **Trigger**: `GET /api/v1/health` returns `status: "degraded"` (`mappingConnected: false` or `gateConnected: false`) or UI displays `BACKEND_UNAVAILABLE`.
- **Triage & Recovery**:
  1. Query `curl -fsS http://127.0.0.1:8080/api/v1/health | jq .` to pinpoint whether `LaptopMappingService` (`laptop_status.sock`) or the motion gate (`operator.sock` / `physical_operator.sock`) is down.
  2. Confirm all nodes share the exact same owner-only `0700` `--runtime-dir` and `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
  3. Restart the unified launch cleanly (`run.sh web` or `ros2 launch amr_bringup web_control_simulation.launch.py`); open browser tabs will auto-reconnect with exponential backoff into safe `Read-Only Viewing`.

## RB-04: Port Conflict or Missing Static Bundle at Startup (Exit Code `2` / `3`)

- **Trigger**: `amr_web_gateway` fails fast with exit `2` (invalid config / missing `static_dir` or `asset-manifest.json`) or exit `3` (port already in use).
- **Recovery**:
  1. For exit `3`: identify conflicting listener (`ss -tlnp 'sport = :8080'`) or launch on an alternate port (`web_port:=8081`).
  2. For exit `2`: rebuild and restage offline assets (`node web-control-ui/scripts/build.mjs && cp web-control-ui/dist/* ros2_ws/src/amr_bringup/web_static/ && cd ros2_ws && colcon build --symlink-install`).

## RB-05: Stale Pose / Map Telemetry or High Gateway Resource Usage (`AL-04`, `AL-05`, `AL-06` — P3)

- **Trigger**: `"Last updated Xs ago"` stale badge (`poseAgeMs > 1000 ms` or discovery `mapAgeMs > 3000 ms`), or `VmRSS > 180 MiB` / CPU `> 7%`.
- **Recovery**:
  1. Check `activeViewers` in `/api/v1/health` (target `<= 6` tabs) and close abandoned browser tabs on phones/tablets.
  2. Verify Wi-Fi signal strength between operator device and laptop; if running a heavy Gazebo world, verify host CPU headroom (`top -b -n 1 | head -n 15`).
  3. If `Pose Unavailable` persists in `Known Map` / `Discovering Map`, confirm `slam_toolbox` and `/odom` are publishing (`ros2 topic hz /odom`).

## RB-06: Suspicious LAN Requests or Security Rejections (`AL-07` — P2)

- **Trigger**: Repeated `ws_frame_rejected` (`> 64 KiB` / malformed / stale epoch) or HTTP `404` path-traversal entries in gateway JSON logs.
- **Containment**:
  1. Immediately restrict the gateway to laptop loopback only (`web_host:=127.0.0.1`) and restart the launch.
  2. Verify zero secret leakage (`grep -Ein 'robot\.psk|amr_c3_key' "$GATEWAY_LOG"`).
  3. Inspect devices connected to the local Wi-Fi AP/router and rotate Wi-Fi WPA2/WPA3 passphrase if an unauthorized client is present.

## Local Backup & Disaster Recovery Procedure (`MapStore` & Release Archives)

- **Saved Maps Backup (`RPO <= 20 s` during sessions)**: Periodically archive the external `--map-root` directory (outside `$HOME/amr/<version>/`) to offline local backup media:
  ```bash
  tar -czf "$HOME/amr-backups/maps-$(date -u +%Y%m%dT%H%M%SZ).tar.gz" -C "$MAP_ROOT" .
  ```
- **Known-Good Release Archive Retention**: Retain the last two verified `amr-<version>.tar.gz` + `release-evidence.json` pairs in `$HOME/Downloads/` before GitHub Actions artifact retention expires (`docs/release-packaging.md`).
- **Host Disaster Recovery (`RTO <= 15 min`)**: Provision Ubuntu 26.04 LTS + `bash scripts/amr_release_checks.sh install-ros`, verify and extract the retained `amr-<version>.tar.gz` into `$HOME/amr/<version>/`, restore `$MAP_ROOT` from backup, and re-provision `0600` `robot.psk` offline before physical commissioning.
