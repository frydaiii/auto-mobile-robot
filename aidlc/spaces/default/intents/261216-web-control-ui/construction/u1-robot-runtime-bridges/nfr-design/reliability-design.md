# Reliability Design — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Fault Containment, Fail-Closed Stopping & Recovery

- **Zero-Crash IPC Boundary (`NFR6.2`)**: `send_result()` catches `OSError(errno.EMSGSIZE)`, `BlockingIOError`, `BrokenPipeError`, and `ConnectionResetError`; `StreamedMapServer` catches partial/corrupt framing and returns structured errors; `mapId == 'none'` returns safe `{hasMap: false, mapRevision: 0}` without raising `ValueError`.
- **Fail-Closed Motion Cutoff & Explicit Recovery (`NFR1.1`, `NFR6.2`)**: If `U2` disconnects or crashes during manual driving, `PhysicalMotionGate` fires explicit C3 `STOP` within `<= 180 ms` (in both `ManualWaitingPermission` and `ManualForwarding`) and `SimulationModeGate` zeroes actuator leases within `<= 50 ms`/`<= 300 ms`. Transient physical inhibitions recover cleanly via explicit stationary `clear_inhibit` without process restart, while real faults never auto-clear.
- **Deterministic Resource Cleanup & Coverage (`NFR6.1`, `NFR9.1`)**: `LaptopMappingService.close()`, `SimulationProfile.destroy_node()`, and `PhysicalRuntime.destroy_node()` close all peer FDs and unlink all sockets/locks cleanly; fail-first TDD enforces `>= 90%` Python branch coverage (`ros2_ws/.coveragerc`) while keeping all software tests strictly separate from physical hardware commissioning (`NFR9.1`).
