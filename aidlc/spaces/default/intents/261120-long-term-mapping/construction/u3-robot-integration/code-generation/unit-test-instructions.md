# U3 Robot Integration Test Instructions

## Framework and setup

Use existing pytest and ROS 2 tooling for Python and CMake/CTest with the host C++17 compiler for the firmware core. From repository root, verify the runners before writing the first behavioral test.

```bash
env PYTHONPATH=ros2_ws/src/amr_bringup python3 -m pytest --version
cmake --version
ctest --version
```

Bootstrap the new CMake harness and minimal pytest and native test targets in Step 1. Once the scoped files exist, these are the exact fast commands for the planned U3 cycles. Use the current test name or file for each focused Red, Green and Refactor run.

```bash
env PYTHONPATH=ros2_ws/src/amr_bringup python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u3_physical_link.py ros2_ws/src/amr_bringup/test/test_u3_physical_adapter.py ros2_ws/src/amr_bringup/test/test_u3_commissioning_evidence.py
cmake -S firmware/esp32_robot_controller/host -B firmware/esp32_robot_controller/build/host
cmake --build firmware/esp32_robot_controller/build/host
ctest --test-dir firmware/esp32_robot_controller/build/host --output-on-failure -R '^u3_(codec|controller|acquisition)$'
```

After sourcing the repository's ROS 2 distribution and built workspace, run the scoped profile, joint-link and endurance tests using an isolated ROS domain.

```bash
env ROS_DOMAIN_ID=87 python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u3_physical_profile.py ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py -k 'not endurance'
env ROS_DOMAIN_ID=87 python3 -m pytest -q ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py::test_u3_two_hour_endurance
```

The endurance case uses the production adapter, bounded transport and host controller fixture on the target laptop with representative mixed LD14, encoder, IMU and control rates for two hours. Record the workload, environment, revision, sample count, adapter 10 ms p95 processing limit, 128 MiB RSS and 5% single-core CPU limits, and controller buffer allocation against 64 KiB. Captured hardware Wi-Fi timing and stopping need their own supervised evidence. Build the ESP32-S3 target through the pinned toolchain separately and retain the build log and image digest.

## Expected coverage targets

Cover each component with five to eight focused tests and execute the C2 and C3 fixtures for key cross-component behavior. The full project floor is 90% application Python line coverage with branch measurement using the existing `ros2_ws/.coveragerc` denominator. Build and Test checks it with the assembled Construction Verification Command. U3 scoped runs judge U3 test results without applying the full-project threshold to the subset. Record native verification independently of Python coverage.

## Fixtures and evidence

| Component | Test data and boundaries |
| --- | --- |
| Python and C++ codec | Use identical test-only keys, fixed nonces, deterministic epoch vectors and size limits. Include late frames, corrupt authentication, nonfinite payloads and replay across reconnect. |
| Controller and acquisition | Inject monotonic time and peripheral samples, capture output to a fake motor sink, and assert watchdog, renewal and stop behavior independently of laptop acknowledgement. Test missing and malformed input with the same bounded queues as the target. |
| Laptop adapter | Use a deterministic peer or local UDP fixture with dropped, late and duplicate frames. Check startup and stream clocks, stale sequence rejection, retained fault cause and reconnect without resume. |
| Physical profile | Use private temporary runtime and map paths. Check explicit C2 injection, invalid paths and incompatible configuration, restart with no stale authority, and fault-to-resume through U2's pose and map checks. |
| C6 evidence | Record Red, Green and refactor outcomes and software-fixture results with revision and interface versions. Only supervised runs can supply physical-robot outcomes. Keep peer credentials out of evidence. |
