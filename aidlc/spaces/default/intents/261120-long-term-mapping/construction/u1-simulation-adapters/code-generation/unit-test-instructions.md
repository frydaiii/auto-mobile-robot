# U1 Simulation Adapter Test Instructions

Use the repository's existing pytest and ROS configuration. Source ROS 2 Lyrical and the built workspace overlay. Execute the U1 tests by file-name filter within the bringup package. The filter already selects existing U1 regressions and also selects the new U1 files when they are added. Use an unused ROS domain for repeatable boundary testing and keep the simulation test instance isolated from operator sessions. The command below reserves domain 87 for this run.

## Exact unit test command

```bash
bash -ec 'source /opt/ros/lyrical/setup.bash; source ros2_ws/install/setup.bash; export ROS_DOMAIN_ID=87; python3 -m pytest ros2_ws/src/amr_bringup/test -k "simulation_adapter or simulation_mode_gate or simulation_profile or command_gate or hardware_feedback or hardware_model or mapping_launch or robot_stability"'
```

Run from the repository root. Build the ROS workspace with the approved project verification process when source/entry-point/native plugin changes require a rebuild. Record failing tests and output before each corresponding implementation, then run again for Green and Refactor. Use real ROS endpoints for authorization and gate boundary cases. For the simulator-specific integration scenarios, launch an isolated opt-in simulator, inject the fault with the fixture, and use application-side and actuator-side monotonic evidence.

## Expected coverage targets

Keep the 90% application Python floor with branch measurement and the scope's 80% line floor. Build and Test verifies the project-wide thresholds on the full suite. The scoped command above does not apply a whole-project threshold to partial tests. The native receiver must have behavioral fixture and live integration evidence. Target-laptop timing is a separate check whose results must identify the exact build that supplied both C4 outputs.

## Fixtures and data

Inject deterministic clock, sample sequence and epoch, required stream health, command issuer and mode, stationarity confirmation, and coordinator event delivery. Exercise observation age at the boundary, reset, delayed and repeated requests, a same-ID newer fault during resume, gate loss with expired leases, and unauthorized sources. Use generated fixture data and temporary local identities. Retain manual simulation and bumper regressions. Record the target-laptop timing outcomes separately with source revision, toolchain, profile, build digests and monotonic times.
