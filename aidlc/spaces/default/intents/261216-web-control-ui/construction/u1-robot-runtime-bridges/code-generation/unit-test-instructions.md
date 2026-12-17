# Unit Test Instructions — `u1-robot-runtime-bridges`

## Test Framework Setup & Configuration

- **Framework**: `pytest` + `coverage.py` configured via `ros2_ws/.coveragerc` (`branch = True`, `fail_under = 90`) on ROS 2 Lyrical (`/opt/ros/lyrical/setup.bash`).
- **Native Firmware Loopback Fixture**: Built via `cmake -S firmware/esp32_robot_controller/host -B firmware/esp32_robot_controller/build/host && cmake --build firmware/esp32_robot_controller/build/host` (used by physical C3 loopback integration tests without moving real hardware).

## Unit-Scoped Test Command (Runnable from Workspace Root)

Run this exact command from the workspace root before the first TDD Red cycle and after every Green/Refactor cycle:

```bash
bash -c 'source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:$PYTHONPATH" python3 -m pytest src/amr_bringup/test/test_u1_runtime_bridges.py src/amr_bringup/test/test_simulation_mode_gate.py src/amr_bringup/test/test_simulation_profile.py src/amr_bringup/test/test_u2_laptop_mapping_models.py src/amr_bringup/test/test_u2_laptop_mapping_session.py src/amr_bringup/test/test_u2_laptop_mapping_profile.py src/amr_bringup/test/test_u3_physical_adapter.py src/amr_bringup/test/test_u3_physical_profile.py -q'
```

*(Before `test_u1_runtime_bridges.py` is created in Step 2, verify runner readiness on the existing 7 regression files above.)*

## Expected Coverage Targets

- **Project-wide coverage floor**: `>= 90%` Python branch coverage across `ros2_ws/src/amr_bringup/amr_bringup` and `ros2_ws/src/amr_bringup/launch` (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`), verified on the full suite by `bash scripts/amr_release_checks.sh quick` (and during Build and Test).
- **Unit-scoped coverage check** (separate command so full-package floor does not mask unit test pass/fail):

```bash
bash -c 'source /opt/ros/lyrical/setup.bash && cd ros2_ws && PYTHONPATH="src/amr_bringup:$PYTHONPATH" python3 -m coverage run -m pytest src/amr_bringup/test/test_u1_runtime_bridges.py src/amr_bringup/test/test_simulation_mode_gate.py src/amr_bringup/test/test_simulation_profile.py src/amr_bringup/test/test_u2_laptop_mapping_models.py src/amr_bringup/test/test_u2_laptop_mapping_session.py src/amr_bringup/test/test_u2_laptop_mapping_profile.py src/amr_bringup/test/test_u3_physical_adapter.py src/amr_bringup/test/test_u3_physical_profile.py -q && python3 -m coverage report --include="src/amr_bringup/amr_bringup/laptop_mapping_models.py,src/amr_bringup/amr_bringup/laptop_mapping_session.py,src/amr_bringup/amr_bringup/laptop_mapping_node.py,src/amr_bringup/amr_bringup/simulation_mode_gate.py,src/amr_bringup/amr_bringup/simulation_profile_node.py,src/amr_bringup/amr_bringup/physical_robot_adapter.py,src/amr_bringup/amr_bringup/physical_mapping_node.py"'
```

## Mocking, Stubbing & Test Data Management

- Use deterministic injected monotonic clocks (`clock=lambda: now[0]`) for all deadman lease expiry (`<= 180 ms` physical / `<= 300 ms` simulation), `500 ms` ROS TF/`/odom` freshness TTL, and `2.0 s` stationary mode-switch timeout tests.
- Use `pytest` `tmp_path` with explicit `0o700` runtime directories for all `AF_UNIX` sockets (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) and `MapStore` roots; never write to host `/tmp` outside `tmp_path`.
- Use in-memory `Peer` (`test_u3_physical_adapter.py`) and local loopback `u3_robot_fixture` (`test_u3_physical_integration.py`) for physical C3 tests — never transmit over real Wi-Fi or treat software test passes as physical hardware commissioning (`NFR9.1`).
