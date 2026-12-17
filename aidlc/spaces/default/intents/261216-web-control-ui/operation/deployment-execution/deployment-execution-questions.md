# Deployment Execution Clarifying Questions — `web-control-ui`

All four pre-deployment questions are answered directly by the verified local Ubuntu 26.04 LTS environment (`environment-inventory.md`, `validation-report.md`) and `build-and-test/test-results.md`. Zero cloud/AWS deployment targets exist (`\$0` cloud budget), and physical robot flashing/actuation remains strictly operator-controlled (`NFR9`).

## Q1: Are All Pre-Deployment Checks Passing?
- **Status**: Verified (`PASS`)
- **Answer**: Yes — `bash scripts/amr_release_checks.sh quick` (`313/313` passed, `0` failed, `>= 90%` whole-codebase coverage), `colcon build --symlink-install` into `ros2_ws/install/`, and `ros2 launch amr_bringup web_control_simulation.launch.py --show-args` all passed with exit code `0`.

## Q2: Are Database Migrations Required and Tested?
- **Status**: Not Applicable (`N/A`)
- **Answer**: No relational or cloud database exists. Persistent state consists solely of local versioned filesystem maps (`MapStore`, atomic temp-file + `fsync` + `os.replace`) which remain backward-compatible across `origin_yaw: float = 0.0` defaults and live outside `$HOME/amr/<version>/`.

## Q3: Are Dependent Services Available and Healthy?
- **Status**: Verified locally for software/simulation; physical robot gated per `NFR9`
- **Answer**: Local ROS 2 Lyrical runtime, staged `web_static/` bundle (`83,546` bytes), and installed `amr_web_gateway` binary are healthy. Standalone gateway gracefully degrades (`health.status: "degraded"`, `/api/v1/snapshot` -> `503`) until `LaptopMappingService` and `SimulationProfile` / `PhysicalRuntime` sockets come online.

## Q4: What Is the Deployment Window?
- **Status**: Immediate for local software/simulation overlay; operator-scheduled for physical robot
- **Answer**: Local Ubuntu 26.04 overlay deployment and smoke verification executed immediately with zero downtime impact. Production physical robot rollout (archive download via GitHub Actions `workflow_dispatch`, `scripts.amr_release verify`, bench/floor commissioning per `COMMISSIONING.md`) is operator-scheduled per `NFR9`.
