# Logical Components — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

| Logical Component | Process / Boundary | Failure Domain | Shared Local Resources | NFR Patterns Applied |
|---|---|---|---|---|
| `LaptopMappingRuntime` (`laptop_mapping_node.py`, `laptop_mapping_session.py`, `laptop_mapping_models.py`, `laptop_mapping_backend.py`) | `laptop_mapping` or `physical_mapping` process | Mapping & SLAM observation; isolated from actuator wire crypto | `0700` `runtime_dir` (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`), `map_root` (`MapStore`) | `SO_PEERCRED` auth, revision-cached buffered `SOCK_STREAM`, source-event monotonic pose TTL, `EMSGSIZE` guard |
| `SimulationMotionGateBridge` (`simulation_profile_node.py`, `simulation_mode_gate.py`) | `simulation_profile` ROS 2 node | Simulation actuation & Gazebo sensor bridge | `0700` `runtime_dir` (`operator.sock`, `coordinator.sock`, `actuator.sock`) | `_ever_ready` startup grace, `CommandGate` clamp, `hardwareInhibited` truth table, dual legacy/`C-IPC-02` schema |
| `PhysicalMotionGateBridge` (`physical_robot_adapter.py`, `physical_mapping_node.py`) | `physical_mapping` ROS 2 node | Physical C3 UDP link & ESP32-S3 motor authority | `0700` `runtime_dir` (`physical_operator.sock`, `robot.psk` `0600`, `physical.log`), dedicated private Wi-Fi UDP socket | Physical `CommandGate(require_bumpers=False)`, `250 ms` `DRIVE` vs. `<= 180 ms` C3 `STOP`, `drive(0,0)` -> `STOP`, explicit `clear_inhibit`, strict secret isolation |
