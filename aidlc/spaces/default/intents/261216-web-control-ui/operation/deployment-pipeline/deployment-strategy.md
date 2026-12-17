# Deployment Strategy & Environment Promotion Matrix — `web-control-ui`

## Upstream Provenance

Grounded in `ci-config.md`, `quality-gates.md`, `u1`–`u4` `infrastructure-specification.md` & `cicd-pipeline.md`, `docs/release-packaging.md`, `requirements.md` (`NFR3`, `NFR5`, `NFR7`, `NFR9`), and `operation.md`.

## Strategy Selection: Immutable Side-by-Side Local Release Rollout

Because the robot control stack runs 100% locally on an Ubuntu 26.04 LTS operator laptop (`ROS 2 Lyrical`, `Gazebo Sim 10`) paired with an ESP32-S3 robot over a dedicated private Wi-Fi LAN (`\$0` cloud budget), classic cloud blue/green or traffic-splitting canary load balancers do not apply. Instead, we use **immutable side-by-side versioned installation directories** (`$HOME/amr/<version>/`) with **progressive environment promotion**:

1. **Zero In-Place Mutation**: Each verified release archive unpacks into a fresh `$HOME/amr/<version>/` prefix. The prior known-good version `$HOME/amr/<prev-version>/` remains untouched on disk for instant rollback.
2. **Externalized Persistent State**: Saved maps (`--map-root`), private Unix runtime sockets (`0700`), and physical C3 shared keys (`0600` `robot.psk`) live outside `$HOME/amr/<version>/`, decoupling software upgrades/rollbacks from operator state.
3. **Instant Safe Disable Switch**: Setting `with_web_gateway:=false` on `laptop_mapping.launch.py` or `physical_mapping.launch.py` immediately disables the web control surface while keeping legacy CLI/physical mapping operational.

## Environment Promotion Matrix

| Stage / Environment | Target Host & Profile | Entry Gate (Must Pass Before Entering) | Smoke & Verification Criteria | Promotion Owner |
| --- | --- | --- | --- | --- |
| **1. Local Dev / Simulation** | Developer Ubuntu 26.04 laptop (`ros2_ws/` overlay + `web-control-ui/`) | Fail-first TDD suites + `bash scripts/amr_release_checks.sh quick` (`exit 0`, `>= 90%` whole-codebase coverage) | `run.sh web` launches Gazebo + `amr_web_gateway`; `/` HTTP `200` + CSP `default-src 'self'`; live browser check of map, `Stop Mapping` -> `Switch to Manual` -> D-Pad/`STOP` -> `Switch to Auto` -> `Resume` | Developer / Operator |
| **2. CI Release Qualification** | GitHub Actions `ubuntu-26.04` + self-hosted `amr-qualification` (`workflow_dispatch` on protected `main`) | `lint` (`QG-01`–`QG-04`) + `quick` (`QG-05`–`QG-10`) + `authorize` (`QG-11`) | `c4` Gazebo conformance, `c5` 2-hour `unshare --net` mapping, `c6` ESP-IDF `v6.1.1` + 2-hour C3 loopback, `package` SHA-256 allowlist & relocated offline `smoke_installed_ros` | Automated CI (`workflow_dispatch` by Maintainer) |
| **3. Laptop Installed Simulation (Staging)** | Operator Ubuntu 26.04 laptop (`$HOME/amr/<version>/`) | `python3 -m scripts.amr_release verify amr-<ver>.tar.gz release-evidence.json` exits `0` | `ros2 launch amr_bringup web_control_simulation.launch.py` binds configured port (`0.0.0.0:8080` or `127.0.0.1`), passes `/api/v1/health` (`staticAssetsReady: true`), desktop + phone LAN visual & accessibility spot-check | Operator |
| **4. Physical Robot Bench & Floor (Production)** | Operator laptop (`physical_mapping.launch.py with_web_gateway:=true`) + ESP32-S3 (`10.42.0.2:4210`) | Stage 3 passed + firmware bench checks (`scripts/hw_verify.py`, `firmware/esp32_robot_controller/COMMISSIONING.md`) + wheels-off-floor bench verification (`NFR9`) | Explicit C3 `STOP` leaves ESP32 in `DriveState::stopped` (`Fault::none`) on release/lease expiry, `Slow` (`50%`) manual speed verified on floor, `robot.psk` isolated from web gateway | Operator (Manual Sign-Off Required) |

## Abort Conditions (Stop Promotion & Roll Back Immediately)

- Any non-zero exit from `scripts.amr_release verify` (SHA-256 mismatch, missing allowlisted payload, or mismatched `release-evidence.json`).
- `amr_web_gateway` fails to serve `/` with `HTTP 200` + `Content-Security-Policy: default-src 'self'` or `/api/v1/health` reports `staticAssetsReady: false`.
- Any observed external network request in browser DevTools (`project.md` §Forbidden).
- Manual drive release or tab blur fails to stop simulated/bench wheels within `<= 350 ms`, or physical C3 transitions to `inhibited`/`faulted` during normal manual release.
- Any unexpected autonomous motion after `Switch to Auto` while a mapping session is paused.
