# U2 Laptop Mapping Code Summary

## Overview

Implemented and repaired `u2-laptop-mapping` under `ros2_ws/src/amr_bringup` following strict TDD (Red-Green-Refactor) across all 19 approved plan steps and Build-and-Test Loop-Back 1. The production runtime now connects live C1 observations (`lidar`, `wheel_feedback`, `imu`) and optional live ROS 2 `slam_toolbox` `/map` + TF snapshots through `LaptopMappingService.step_once()` into persistent occupancy mapping, independent live-obstacle extraction, frontier exploration planning, gated autonomous drive admission (`SimulationModeGate` / `PhysicalMotionGate`), bounded 20-second periodic checkpointing with 45-second admission cutoff, and ground-truth-free stationary scan-to-map relocalization. Added the fail-closed C5 live acceptance suite at `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py`.

## Files Created and Modified

| Path | Action | Responsibility |
| --- | --- | --- |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_models.py` | Existing (U2) | Frozen domain entities (`NamedMap`, `MapVersion`, `MappingSession`, `LiveMap`, `RecoveryAttempt`, `MotionAuthorization`, `OccupancyGrid`, `ResumeState`, `PoseEstimate`), C7 `CommandRequest`/`CommandAcknowledgement`, `RequestIdempotencyLog`, shared context validation |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_store.py` | Existing (U2) | Exclusive `flock` cross-process store ownership, per-map isolation, staged+flushed atomic version publication, checksum validation, crash staging cleanup, `CheckpointBudgetTracker` (20 s cadence, 45 s admission cutoff, 60 s loss bound) |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_backend.py` | Modified (Loop-Back 1) | Added `OdometryPoseTracker` (differential-drive kinematics + stationarity), `extract_live_obstacles` (fresh scan obstacle cells separate from persistent walls), `SlamToolboxBackendAdapter.ingest_lidar_scan` (raycast mapping + persistent obstacle clearing), and `ingest_ros_map` (live ROS `/map` + pose ingestion) |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_planner.py` | Existing (U2) | `ExplorationPlanner` separating live obstacle avoidance (`waiting`) from proven frontier exhaustion (`exhausted`) |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_recovery.py` | Modified (Loop-Back 1) | Added ground-truth-free `match_scan_to_map` (nonparallel fixed-wall segment check, coarse-to-fine scan-to-map matching, basin clustering) feeding `RecoveryController` (3 consecutive stationary scans, >= 0.80 inlier fraction, > 0.10 competitor margin, frozen 0.10 m / 5 deg tolerances within one 60 s deadline) |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py` | Modified (Loop-Back 1) | Added active authorization tracking + renewal, `submit_drive_proposal` (gated `ModeDriveAdmission` forwarding and `waiting` stop), `complete_exploration` (revoke-before-capture completion), `maybe_checkpoint` (automatic 20 s periodic commits + 45 s cutoff + store-error fault containment), and `saw_lift_after_token` |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py` | Modified (Loop-Back 1) | Wired full live pipeline in `LaptopMappingService.step_once()` (live C1 observation ingestion, automatic charging-return intake, scan-to-map relocalization, planner-to-gate drive forwarding, periodic checkpointing), added `ros_occupancy_grid_to_model` and `RosSlamBridge` (ROS 2 `/scan`, `/odom`, `/tf`, `/map` bridge to `slam_toolbox`) |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_operator.py` | Existing (U2) | C7 1.1 operator CLI (`laptop_mapping_operator`) with additive `--charging-intent` on `pause`/`stop` |
| `ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py` | Existing (U2) | Repaired expiry-first case: unexpected authorization expiry during active autonomous forwarding latches `inhibited` before any replacement grant can be admitted |
| `ros2_ws/src/amr_bringup/launch/laptop_mapping.launch.py` | Modified (Loop-Back 1) | Preserved default `0700` `runtime_dir` validation and single-node launch; added opt-in `with_slam:=true` argument composing `slam_toolbox/launch/online_async_launch.py` with `config/slam.yaml` |
| `ros2_ws/src/amr_bringup/config/laptop_mapping.yaml` | Existing (U2) | Frozen U2 runtime, checkpoint, recovery, support, and wall-alignment parameters |
| `ros2_ws/src/amr_bringup/config/laptop_mapping_fixtures.yaml` | Existing (U2) | Versioned simulation fixture parameters (`1.0.0`) for open, tight-clearance, ambiguous, and target-laptop endurance scenarios |
| `ros2_ws/src/amr_bringup/setup.py` | Existing (U2) | Registered `laptop_mapping` and `laptop_mapping_operator` console script entry points |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_models.py` | Existing (U2) | 6 domain-model and idempotency unit tests |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_store.py` | Existing (U2) | 5 store isolation, cross-process lock, interrupted-save, and budget cutoff tests |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_backend.py` | Modified (Loop-Back 1) | Expanded to 8 tests adding TDD checks for `OdometryPoseTracker`, live LiDAR raycast mapping/clearing, `extract_live_obstacles`, and `ingest_ros_map` |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_session.py` | Modified (Loop-Back 1) | Expanded to 8 tests adding TDD checks for ground-truth-free `match_scan_to_map`, gated drive forwarding/renewal/waiting/exhaustion, and 20 s periodic checkpointing + fault containment |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_profile.py` | Modified (Loop-Back 1) | Expanded to 7 tests adding live `step_once()` pipeline, live automatic charging-return relocalization, ROS occupancy conversion, and `with_slam:=true` launch composition |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py` | Existing (U2) | 3 integrated acceptance tests |
| `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py` | Created (Loop-Back 1) | Fail-closed C5 acceptance entry (`scripts/amr_release_checks.sh c5`): live ROS 2 `slam_toolbox` pipeline + gated drive, 3 save/restart/resume cycles + named-map isolation, separate obstacle avoidance + durable clearing, ground-truth-free open/tight/ambiguous charging recovery, crash durability + U3 `PhysicalRobotAdapter` C2 parity, 100 m² workload + client-latency bounds, and full 7,200 s two-hour endurance test |
| `ros2_ws/src/amr_bringup/test/test_simulation_mode_gate.py` | Existing (U2) | Gate regressions including unexpected authorization expiry while drive command remains valid |

## Key Implementation Decisions

- **Live observation-to-gate pipeline in `step_once()`:** `LaptopMappingService.step_once()` now ingests fresh C1 `wheel_feedback`, `imu`, and `lidar` observations (and optional live ROS 2 `/map` + `map -> odom` TF from `slam_toolbox` via `RosSlamBridge`), updates persistent occupancy and live obstacle cells separately, invokes `ExplorationPlanner.propose(...)`, and submits autonomous drive proposals solely through `SimulationModeGate.admit` / `PhysicalMotionGate.admit`.
- **Ground-truth-free relocalization:** `match_scan_to_map` searches committed free cells over headings using only the fresh `Lidar` scan and committed `OccupancyGrid`, requiring >= 2 nonparallel wall segments, >= 0.80 inlier fraction, > 0.10 competitor margin, and 3 consecutive stationary scans within the frozen 0.10 m / 5 deg tolerances and one 60 s deadline. Symmetric rooms retain competing clusters and time out stopped.
- **Bounded periodic checkpointing:** `SessionCoordinator.maybe_checkpoint()` enforces the 45 s progress admission cutoff first, then automatically commits non-terminal snapshots every 20 s (`CAPTURE_CADENCE_NS`), revoking motion immediately on storage error while preserving the prior committed generation.
- **U3 compatibility preserved:** The same `LaptopMappingService.step_once()` runtime composes cleanly with U3's `PhysicalRobotAdapter` and `PhysicalMotionGate` without altering C3 transport or safety boundaries.

## Test Coverage Summary

- **Examined source revision:** `0f9434455dde9cbb472dcda53754473c7912b49f`
- **Scoped U2 deterministic suite:** `env PYTHONPATH=ros2_ws/src/amr_bringup python3 -m pytest -q ...` -> **37 passed in 1.04s**
- **U2 C5 live acceptance suite (non-2h, including live ROS 2 `slam_toolbox`):** **6 passed, 1 deselected in 4.09s**
- **Assembled Construction Verification Command:** Passed (exit 0)
  - `python3 -m unittest discover -s tests`: **34 passed**
  - `colcon build --symlink-install`: **3 packages finished** (`amr_description`, `amr_simulation`, `amr_bringup`)
  - `colcon test --python-testing pytest` + `colcon test-result --verbose`: **0 errors, 0 failures**
  - `python3 -m coverage run -m pytest src/amr_bringup/test` (unchanged `ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`): **182 passed, 4 skipped** — **93.14%** TOTAL (3,260 statements, 996 branches; every U2 module >= 90.00%)

## Tests Written But Not Executed

- **`test_c5_two_hour_100m2_live_mapping_endurance` (2-hour, 100 m² wall-clock run):** Implemented in `ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py` with zero wall-clock shortcuts (`duration_sec=7200.0`). Executed automatically when `test_u2_laptop_mapping_live_acceptance.py` is targeted directly by `bash scripts/amr_release_checks.sh c5` or with `AMR_RUN_ENDURANCE=1`; skipped during directory-wide `pytest src/amr_bringup/test` coverage runs. Not executed for a 2-hour wall-clock duration inside this code-generation pass; remains a required same-revision C5 qualification run in Build and Test / target-laptop verification.
- **`unshare --user --map-root-user --net` offline namespace wrapper in `scripts/amr_release_checks.sh c5`:** Blocked in this sandbox (`unshare: write failed /proc/self/uid_map: Operation not permitted`); live acceptance tests were verified with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
- **Pre-existing live-Gazebo tests (2 skipped in `test_simulation_profile.py`) and U3 2-hour transport endurance (1 skipped unless `AMR_RUN_ENDURANCE=1`):** Unchanged by U2.
- **Physical commissioning:** Deferred to U3 (`pending-physical-check`), kept separate from U2 software verification.

## C5 Integrated-Mapping Evidence

| Check | Revision | Profile / Fixture | Outcome |
| --- | --- | --- | --- |
| `laptop-recovery-pose` | `0f9434455dde9cbb472dcda53754473c7912b49f` | `simulation` / `laptop_mapping_fixtures.yaml` `1.0.0` | Passed via real scan-to-map relocalization (`open_distinctive` + `tight_clearance_distinctive` within 0.10 m / 5 deg in < 60 s; `ambiguous_symmetric` stays stopped and fails at 60 s deadline) |
| `live-ros-slam-pipeline` | `0f9434455dde9cbb472dcda53754473c7912b49f` | `simulation` / `slam_toolbox` `online_async_launch.py` + `config/slam.yaml` | Passed (live `/scan` + `/odom` + `/tf` -> `/map` with walls & free space -> planner -> gated drive) |
| `laptop-endurance` | `0f9434455dde9cbb472dcda53754473c7912b49f` | `simulation` / `laptop_mapping_fixtures.yaml` `1.0.0` | 100 m² workload + latency smoke passed (`commits >= 3`, `max_lag < 45 s`, `p95/max <= 1 s`); full 7,200 s wall-clock run pending Build and Test / target-laptop C5 execution (release-blocking for U4) |
| `application-python-coverage` | `0f9434455dde9cbb472dcda53754473c7912b49f` | `ros2_ws/.coveragerc` (`branch=True`, floor 90%) | Passed (**93.14%**) |

## Deviations and Known Gaps

- Same-revision 2-hour wall-clock `laptop-endurance` execution (`bash scripts/amr_release_checks.sh c5`) remains required before U4 release promotion; this code-generation pass proved the 100 m² live pipeline and latency/checkpoint bounds via the fast deterministic check and real ROS 2 `slam_toolbox` test.
- `simulation_profile_node.py`, `simulation_profiles.launch.py`, and `amr_simulation/src/mode_profile_system.cpp` did not require modification; U1 manual and simulated bumper paths remain untouched.
