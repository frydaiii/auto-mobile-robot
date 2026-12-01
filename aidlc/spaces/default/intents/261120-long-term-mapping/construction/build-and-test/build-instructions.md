# Build Instructions

## Prerequisites

Use Ubuntu with ROS 2 Lyrical, the workspace ROS dependencies, Gazebo, Python 3 with pytest and coverage.py, and a C++17 compiler with CMake and CTest. See the [repository prerequisites](../../../../../../../README.md) and [U4 release runbook](../../../../../../../docs/release-packaging.md). The native firmware fixture runs on the laptop. ESP32-S3 production verification uses ESP-IDF v6.1.1 for the identified application revision. A real robot is unnecessary for these software checks.

## Assembled Build and Verification

Run from the repository root using the recorded Construction Verification Command:

```bash
bash -ec 'python3 -m unittest discover -s tests; source /opt/ros/lyrical/setup.bash; cd ros2_ws; export ROS_DOMAIN_ID=87; colcon build --symlink-install; source install/setup.bash; colcon test --python-testing pytest; colcon test-result --verbose; python3 -m coverage run -m pytest src/amr_bringup/test; python3 -m coverage report'
```

The application denominator is the existing `ros2_ws/.coveragerc` with branch measurement and a 90% floor. A clean release assembly uses a non-symlink ROS installation. Fixture archives and real release candidates use distinct entry points in the release tool.

## Native Firmware Fixture

```bash
cmake -S firmware/esp32_robot_controller/host -B firmware/esp32_robot_controller/build/host
cmake --build firmware/esp32_robot_controller/build/host
ctest --test-dir firmware/esp32_robot_controller/build/host --output-on-failure -R '^u3_(codec|controller|acquisition)$'
```

Run the target build as part of C6 qualification with the pinned SDK. When `idf.py` is unavailable, record the target build as unverified. Keep the software firmware check and supervised physical commissioning separate.

## Inputs

- [U1 code-generation-plan](../u1-simulation-adapters/code-generation/code-generation-plan.md), [unit-test-instructions](../u1-simulation-adapters/code-generation/unit-test-instructions.md), and [code-summary](../u1-simulation-adapters/code-generation/code-summary.md)
- [U2 code-generation-plan](../u2-laptop-mapping/code-generation/code-generation-plan.md), [unit-test-instructions](../u2-laptop-mapping/code-generation/unit-test-instructions.md), and [code-summary](../u2-laptop-mapping/code-generation/code-summary.md)
- [U3 code-generation-plan](../u3-robot-integration/code-generation/code-generation-plan.md), [unit-test-instructions](../u3-robot-integration/code-generation/unit-test-instructions.md), and [code-summary](../u3-robot-integration/code-generation/code-summary.md)
- [U4 code-generation-plan](../u4-release-packaging/code-generation/code-generation-plan.md), [unit-test-instructions](../u4-release-packaging/code-generation/unit-test-instructions.md), and [code-summary](../u4-release-packaging/code-generation/code-summary.md)
