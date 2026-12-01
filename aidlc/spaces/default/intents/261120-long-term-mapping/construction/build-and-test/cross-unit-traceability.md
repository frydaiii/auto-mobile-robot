# Cross-Unit Traceability

The Build and Test traceability check passed. All 53 requirement, design, or acceptance IDs recognized by the check have an implementation mapping or a recorded disposition. There were 0 uncovered IDs. The mappings show where each claim is implemented. Runtime evidence and release blockers are recorded in [test results](test-results.md).

| ID | Status | Owning Unit and source |
| --- | --- | --- |
| FR1 | Mapped |  |
| FR2 | Mapped |  |
| FR3 | Mapped |  |
| FR4 | Mapped |  |
| FR5 | Mapped |  |
| FR6 | Mapped |  |
| FR7 | Mapped |  |
| FR8 | Mapped |  |
| FR9 | Mapped |  |
| FR10 | Mapped |  |
| NFR1 | Mapped |  |
| NFR2 | Mapped |  |
| NFR3 | Mapped |  |
| NFR4 | Mapped |  |
| NFR5 | Mapped |  |
| NFR6 | Mapped |  |
| NFR7 | Mapped |  |
| AC1.1.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_store.py |
| AC1.1.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py |
| AC1.1.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_node.py |
| AC1.2.1 | Mapped | u1-simulation-adapters: ros2_ws/src/amr_bringup/amr_bringup/simulation_adapter.py<br>u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_planner.py |
| AC1.2.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_planner.py |
| AC1.2.3 | Mapped | u1-simulation-adapters: ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py<br>u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_backend.py |
| AC1.3.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py |
| AC1.3.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_store.py |
| AC1.3.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_store.py |
| AC2.1.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_store.py |
| AC2.1.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_backend.py |
| AC2.1.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py |
| AC2.2.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_store.py |
| AC2.2.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_store.py |
| AC2.2.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py |
| AC3.1.1 | Mapped | u1-simulation-adapters: ros2_ws/src/amr_bringup/amr_bringup/simulation_adapter.py<br>u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_planner.py |
| AC3.1.2 | Mapped | u1-simulation-adapters: ros2_ws/src/amr_bringup/amr_bringup/simulation_adapter.py<br>u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_backend.py |
| AC3.1.3 | Mapped | u1-simulation-adapters: ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py<br>u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py |
| AC3.2.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_backend.py |
| AC3.2.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_backend.py |
| AC3.2.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py |
| AC4.1.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_recovery.py |
| AC4.1.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py |
| AC4.1.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_u2_laptop_mapping_integration.py |
| AC4.2.1 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py<br>u3-robot-integration: ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py |
| AC4.2.2 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/amr_bringup/laptop_mapping_session.py<br>u3-robot-integration: ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py |
| AC4.2.3 | Mapped | u2-laptop-mapping: ros2_ws/src/amr_bringup/test/test_simulation_mode_gate.py<br>u3-robot-integration: ros2_ws/src/amr_bringup/test/test_u3_physical_profile.py |
| AC5.1.1 | Mapped | u3-robot-integration: ros2_ws/src/amr_bringup/amr_bringup/physical_mapping_node.py |
| AC5.1.2 | Mapped | u3-robot-integration: ros2_ws/src/amr_bringup/test/test_u3_physical_integration.py |
| AC5.1.3 | Mapped | u3-robot-integration: firmware/esp32_robot_controller/core/controller.hpp |
| AC5.2.1 | Mapped | u4-release-packaging: scripts/release_archive.py |
| AC5.2.2 | Mapped | u4-release-packaging: docs/release-packaging.md |
| AC5.2.3 | Mapped | u4-release-packaging: scripts/release_evidence.py |
| AC5.3.1 | Mapped | u4-release-packaging: docs/release-packaging.md |
| AC5.3.2 | Mapped | u4-release-packaging: .github/workflows/amr-release.yml |
| AC5.3.3 | Mapped | u4-release-packaging: scripts/amr_release_checks.sh |
