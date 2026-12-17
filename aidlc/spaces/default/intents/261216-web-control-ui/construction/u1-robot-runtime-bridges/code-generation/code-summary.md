# Code Summary — `u1-robot-runtime-bridges`

## Overview

Implemented all runtime bridge extensions for `u1-robot-runtime-bridges` inside `ros2_ws/src/amr_bringup` using fail-first TDD while maintaining 100% backward compatibility with all existing C4–C7 regression suites.

## Source Changes

| File | Summary of Changes |
| --- | --- |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_models.py` | Added optional finite-validated `origin_yaw: float = 0.0` field to `OccupancyGrid` (`BR1.5`). |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_backend.py` | Preserved `origin_yaw` across grid cloning/serialization and tracked monotonic `map_revision` and `map_updated_ns` on occupancy grid changes (`BR1.2`, `BR1.5`). |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py` | Tracked immutable `session_origin` (`none`/`created`/`selected`), exposed `pose_valid` and `can_resume` properties, and added idempotent all-phase `pause` while preserving C7 1.1 `resume` fault recovery (`BR1.1`, `BR1.3`, `BR1.7`). |
| `ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py` | Extracted `origin_yaw` in `ros_occupancy_grid_to_model()`, added monotonic receipt timestamps and `latest_live_pose(frame_id, now_ns, ttl_ns=500_000_000)` on `RosSlamBridge`, implemented buffered non-blocking `StreamedMapServer` (`laptop_map.sock`, `0700`, `SO_PEERCRED`, immediate `> 4096` header rejection, `(mapId, mapRevision)` `zlib` level-1 cache, `<= 8 MiB` response cap, 4-peer cap, `1.0 s` deadline), added `_step_passive_pose_observation()` (`>= 5 Hz` non-mutating live pose with strict `poseValid=False` precedence), safe `visualization_snapshot()` (`hasMap`, `origin {x, y, yaw}`), and dual C7 1.1 + `C-IPC-01` dispatch on `laptop_status.sock` and `laptop_operator.sock` (`BR1.1`–`BR1.7`, `NFR2.1`, `NFR2.2`, `NFR3.1`, `NFR4.1`, `NFR4.2`). |
| `ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py` | Added optional `defer_startup_inhibit: bool = False`, `transition_state` property, benign startup fault detection, and stationary `init_autonomous()` (`BR2.1`, `BR2.2`). |
| `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py` | Hardened `send_result()` against `EMSGSIZE`/`OSError`, declared `startup_mode` (default `'manual'`), exposed normalized `C-IPC-02` + legacy `state` with velocity/`stationary`/`hardwareInhibited`/`faultReason` truth table, added `init_autonomous`, dual legacy/`protocol: 'c-ipc-02'` `mode`, flat `C-IPC-02` `drive` with `CommandGate` clamping and fencing, and normalized `stop` (`BR2.1`–`BR2.3`, `NFR1.2`, `NFR3.3`, `NFR6.2`, `NFR8.1`). |
| `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py` | Embedded `CommandGate(require_bumpers=False)` in `PhysicalMotionGate`, added `MANUAL_LOCAL_LEASE_NS = 180_000_000`, ran continuous `_check_inputs()` supervision in `manual`/`transitioning`, added stationary `request_mode('manual' | 'autonomous')`, `init_autonomous()`, explicit stationary `clear_inhibit()`, `admit_manual_drive()` (`250 ms` on-wire C3 `DRIVE` + `<= 180 ms` local lease-expiry C3 `STOP` across waiting and forwarding states, `drive(0, 0)` -> C3 `STOP`, fresh monotonic `authorization_id`), and structured secret-free `adapter.event()` logs (`BR3.2`–`BR3.6`, `NFR1.1`, `NFR3.2`, `NFR6.2`, `NFR8.1`). |
| `ros2_ws/src/amr_bringup/amr_bringup/physical_mapping_node.py` | Extended `PhysicalRuntime` with `runtime_dir`, injectable `clock`, wheel geometry, owner-only `0700` `SO_PEERCRED` `physical_operator.sock`, `confirm_stationary()` polling in `poll()`, normalized `C-IPC-02` handlers isolating `robot.psk`/C3 frames, and socket cleanup in `destroy_node()` (`BR3.1`, `BR3.2`, `NFR3.1`, `NFR3.2`, `NFR6.2`). |

## Automated Tests & Verification

- New suite: `ros2_ws/src/amr_bringup/test/test_u1_runtime_bridges.py` covering all `C-IPC-01`, `C-IPC-02`, passive pose, `laptop_map.sock` streaming/eviction/peer-cap, simulation startup/fencing/clamping, and physical supervised manual motion including real native C++ `u3_robot_fixture` loopback verification (`DriveState::stopped`, `Fault::none`).
- Verification command: `bash scripts/amr_release_checks.sh quick` — PASSED (`34/34` root tests, `3/3` firmware host CTest suites, `colcon build` + `colcon test`, `216 passed, 4 skipped`, `>= 92%` total branch coverage across `amr_bringup`, `>= 90%` on every modified file).
- Integration note for `u2-web-control-gateway`: Simulation `operator.sock` `mode` requests MUST include `"protocol": "c-ipc-02"` to receive full normalized `{ok, accepted, transitionState, reason}` fields while preserving legacy `test_simulation_profile.py` bare `{accepted}` compatibility.
- Style verification: Python AST parse, `<= 120` char line length, LF line endings, and zero trailing whitespace verified across all 9 touched files.
