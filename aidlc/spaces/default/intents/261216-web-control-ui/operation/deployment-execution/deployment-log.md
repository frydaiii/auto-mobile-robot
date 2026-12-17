# Deployment Execution Log — `web-control-ui`

## Upstream Provenance

Executed per `cd-config.md`, `deployment-strategy.md`, `rollback-runbook.md`, `environment-inventory.md`, and `construction/build-and-test/test-results.md`.

## Deployment Target & Scope

- **Target Executed**: Local Ubuntu 26.04.1 LTS Operator Workstation (`ros2_ws/install/` ROS 2 Lyrical overlay + staged `web-control-ui/dist/` bundle).
- **Cloud / AWS Target**: None (`\$0` cloud budget; AWS CLI identity check skipped as no AWS target exists).
- **Physical Robot Target (`NFR9`)**: Not actuated automatically. Physical rollout remains gated behind GitHub Actions release qualification (`workflow_dispatch` -> `c4`/`c5`/`c6`/`package`), offline `scripts.amr_release verify`, and operator-supervised bench/floor commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`).

## Execution Timeline

| Step | Action | Command / Artifact | Exit Code | Result |
| --- | --- | --- | ---: | --- |
| 1 | Build & lint offline `web-control-ui` bundle (`C-PKG-01`) | `node web-control-ui/scripts/build.mjs && node web-control-ui/scripts/lint.mjs` (via `amr_release_checks.sh quick`) | `0` | `83,546` bytes (`<= 150 KiB`), `20/20` lint clean |
| 2 | Stage static bundle into `amr_bringup` package | `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` -> `ros2_ws/src/amr_bringup/web_static/` | `0` | All 4 files verified against manifest |
| 3 | Deploy local ROS 2 Lyrical overlay | `source /opt/ros/lyrical/setup.bash && cd ros2_ws && colcon build --symlink-install` | `0` | `amr_description`, `amr_simulation`, `amr_bringup` built in `5.74 s` |
| 4 | Validate unified simulation + web launch arguments | `ros2 launch amr_bringup web_control_simulation.launch.py --show-args` | `0` | All 8 launch parameters resolved cleanly |
| 5 | Execute installed `amr_web_gateway` live HTTP/WS/security smoke | `ros2_ws/install/amr_bringup/lib/amr_bringup/amr_web_gateway --host 127.0.0.1 --port <free> --profile simulation --runtime-dir <tmp-0700> --static-dir ros2_ws/install/amr_bringup/share/amr_bringup/web_static` | `0` | Started in `56.3 ms`, all HTTP/WS/CSP/traversal probes passed, clean `SIGTERM` exit `0` |

## Database Migration Log

- **Status**: `N/A` — No database schema exists. `OccupancyGrid.origin_yaw` defaults safely to `0.0` for all previously saved filesystem maps under `--map-root`.

## Rollback Readiness

- Verified rollback path documented in `operation/deployment-pipeline/rollback-runbook.md` (`with_web_gateway:=false` instant surface toggle or clean-shell activation of `$HOME/amr/<prev-version>/ros/local_setup.bash`).
