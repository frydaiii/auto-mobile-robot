# Rollback Runbook — `web-control-ui`

## Upstream Provenance

Aligned with `cd-config.md`, `deployment-strategy.md`, `ci-config.md`, `quality-gates.md`, `u4` `infrastructure-specification.md`, `docs/release-packaging.md`, and `operation.md`.

## Rollback Triggers

Execute rollback immediately if any of the following occur during Staging (Laptop Simulation) or Production (Physical Robot Bench/Floor):
1. `amr_web_gateway` fails startup health/CSP smoke or exits unexpectedly (`exit 2`/`3`/crash).
2. Browser DevTools detects any external HTTP/HTTPS fetch or CSP violation (`NFR3`).
3. Manual deadman cutoff exceeds `350 ms`, `STOP`/`Spacebar` fails to halt motion, or physical C3 trips `DriveState::inhibited` on normal D-pad release (`NFR1`).
4. Mode switching (`Stop Mapping` / `Switch to Manual` / `Switch to Auto` / `Resume`) behaves unexpectedly or loses map/pose sync.

## Option A: Fast Web-Surface Isolation (Keep Core ROS/CLI Running)

When only the web UI/gateway exhibits an issue during a physical or laptop mapping session:
1. Send `SIGTERM` (`Ctrl-C`) to the launch session so `amr_web_gateway` stops cleanly, zeroes any active manual drive lease, and exits `0`.
2. Re-launch without the web gateway using the opt-in toggle (`with_web_gateway:=false`, the default):
   ```bash
   source /opt/ros/lyrical/setup.bash
   source "$HOME/amr/<current-version>/ros/local_setup.bash"
   ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ros2 launch amr_bringup physical_mapping.launch.py with_web_gateway:=false
   ```
3. Resume operator supervision via the existing `laptop_mapping_operator` CLI while diagnosing `amr_web_gateway` audit logs.

## Option B: Full Release Rollback to Previous Verified Archive (`$HOME/amr/<prev-version>/`)

### Step 1: Halt Current Installation Safely
1. Press `STOP` (or physical power/motor switch on hardware) and terminate the running ROS 2 launch terminal (`Ctrl-C` / `SIGTERM`).
2. Verify zero lingering `amr_web_gateway`, `physical_mapping_node`, `laptop_mapping_node`, or `simulation_profile_node` processes remain (`pgrep -af 'amr_web_gateway|laptop_mapping|physical_mapping|simulation_profile'`).
3. Confirm private runtime sockets (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) were unlinked; remove stale sockets from the `0700` runtime directory if a hard crash left them behind.

### Step 2: Verify Previous Known-Good Archive
```bash
prev="<prev-version>"
download="$HOME/Downloads/amr-$prev"
python3 -m scripts.amr_release verify \
  "$download/amr-$prev.tar.gz" "$download/release-evidence.json"
```
Confirm exit code `0` before activating the prior version.

### Step 3: Activate Previous Versioned Overlay in a Clean Shell
```bash
# If $HOME/amr/$prev is not already extracted:
mkdir -p "$HOME/amr/$prev"
tar -xzf "$download/amr-$prev.tar.gz" -C "$HOME/amr/$prev"

# Open a fresh terminal (no stale AMENT_PREFIX_PATH from the failed version):
source /opt/ros/lyrical/setup.bash
source "$HOME/amr/$prev/ros/local_setup.bash"
ros2 pkg prefix amr_bringup
```
- **Data Preservation Guarantee**: Operator saved maps (`--map-root`) and physical credentials (`robot.psk`, `0600`) live outside `$HOME/amr/<version>/` and remain completely intact across rollback.

### Step 4: Firmware Rollback (Physical Robot Only, If Firmware Changed)
- Never flash ESP32-S3 firmware automatically or while the robot is on the floor.
- Restore the matching previous firmware binaries (`$HOME/amr/$prev/firmware/{amr_robot_controller,bootloader,partition-table}.bin`) strictly through the supervised bench commissioning steps in `firmware/esp32_robot_controller/COMMISSIONING.md` (`NFR9`), preserving existing NVS credentials unless a key rotation is required.

### Step 5: Post-Rollback Verification
1. Verify `ros2 pkg prefix amr_bringup` resolves inside `$HOME/amr/$prev/ros`.
2. Run a quick loopback smoke (`ros2 launch amr_bringup mapping.launch.py --show-args` or previous launch profile) and confirm expected behavior before resuming operations.
3. Quarantine the failed version directory (`mv "$HOME/amr/<failed-version>" "$HOME/amr/<failed-version>.quarantined"`) and capture `amr_web_gateway` stderr logs and `reports/` for post-incident review (`incident-response`).
