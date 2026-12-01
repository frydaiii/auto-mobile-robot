# U2 Laptop Mapping Test Instructions

## Framework and setup

Use the repository's existing Python and ROS 2 tests, with pytest for U2 and colcon for assembly. Retain `ros2_ws/.coveragerc`. From the repository root verify the current runner and U2's existing shared gate boundary case before the first Red step.

```bash
env PYTHONPATH=ros2_ws/src/amr_bringup python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_simulation_mode_gate.py::test_simulation_mode_gate_control_expiry_latches_until_explicit_resume
```

That exact test passed during planning. At each Red/Green/Refactor cycle use the specific U2 file named in the plan. Once the planned scoped files exist, run U2's deterministic suite from the repository root.

```bash
env PYTHONPATH=ros2_ws/src/amr_bringup python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_models.py ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_store.py ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_backend.py ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_session.py ros2_ws/src/amr_bringup/test/test_simulation_mode_gate.py
```

Build the ROS packages with the repository's documented toolchain. In a shell where the ROS distribution and built workspace are sourced, set an isolated domain, then run the U2 profile and integration tests with launch and test dependencies installed.

```bash
env ROS_DOMAIN_ID=87 python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_profile.py ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py
```

Build and Test uses the already recorded assembled Construction Verification Command separately. The full project coverage floor is 90% application Python line coverage with branch measurement. Use the existing denominator. The U2 scoped run checks test outcomes and does not judge the full-project coverage threshold. Preserve U1 manual and simulated bumper checks in assembled verification.

## Fixtures and evidence

| Component | Test focus |
| --- | --- |
| Domain model and store | Use private temporary map roots and deterministic capture watermarks. Inject faults at stage, flush and publication boundaries. Include a second process contending for the same store and a restart with staged writes omitted. |
| Backend and planner | Inject current and stale occupancy, observations and poses. Verify obstacle withdrawal and cleaned saved state independently, then reload and extend. |
| Session and recovery | Use an injected gate monotonic clock. Vary return signal timing, early Stop, sample time, admission ordering, same-ID faults, authorization expiry with a current command, matching ambiguity and three distinctive observation windows. |
| Profile and gate | Check current and legacy C7 peers, capability denial and gate restart. Use trusted simulator evidence for placement. Do not supply the independent simulator ground-truth pose to the estimator. |
| Integrated acceptance | Use isolated runtime and store roots. Pin the open and limited-clearance fixture geometry and both pose bounds before running. Record both pass/fail results plus the ambiguous case. Schedule the two-hour target-laptop endurance separately and keep both same-revision laptop checks explicitly release-blocking. |

Record the failing output before implementing each behavior slice and keep the passing rerun after refactor. For skipped, failed or unavailable tests, record the command, exact blocker and effect on acceptance. Keep physical commissioning status separate from software verification.
