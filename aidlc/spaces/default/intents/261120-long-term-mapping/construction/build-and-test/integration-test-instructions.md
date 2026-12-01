# Integration Test Instructions

Run from the repository root. Source `/opt/ros/lyrical/setup.bash` and the built workspace before running ROS tests. Use a separate local ROS domain for concurrent simulation. Never use production credentials or a physical robot for a software fixture.

| Boundary | Check |
| --- | --- |
| C1 and C4 | Use the U1 scoped suite and C4 simulation diagnostics for shared control, manual-mode regression, active Gazebo inputs, bumper, and receiver stop. |
| C2 and C5 | Run U2's scoped profile and integration suites. For actual provider qualification, use C5 on the target laptop. C5 must verify live scan-to-map, planner-to-drive, restart/durability, obstacle clearing, relocalization, and external-network-disabled operation. |
| C2 and C3 | Run U3's short composition, link, profile, and native controller tests. Verify that explicit operator resume alone opens new authority after a recoverable loss. Run the U3 transport endurance separately and capture its resource metrics. |
| C4–C6 and U4 | Run U4 evidence, archive and CLI tests. Verify the release job declines failed or unavailable software evidence. Extract a fixture archive into a clean directory and run the four ROS entry-point checks. Use only a qualified CI run and source-bound evidence for a production candidate. |

```bash
ROS_DOMAIN_ID=179 AMR_BUILD_DIR=ros2_ws/build/release-bnt-c4 bash scripts/amr_release_checks.sh c4
env ROS_DOMAIN_ID=180 python3 -m pytest -v ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_live_acceptance.py -k "not two_hour"
ROS_DOMAIN_ID=180 AMR_BUILD_DIR=ros2_ws/build/release-bnt-c5 bash scripts/amr_release_checks.sh c5
env ROS_DOMAIN_ID=87 python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py::test_u3_two_hour_endurance
python3 -m unittest discover -s tests -p 'test_release_*.py' -v
```

Unit-specific scoped commands, fixture parameters, and expected outcomes are in the linked [build inputs](build-instructions.md). Verify the 90% coverage floor on the assembled command rather than on test subsets. Preserve distinct result records for simulation, laptop mapping, C6 transport, firmware build, CI execution, and supervised hardware checks.
