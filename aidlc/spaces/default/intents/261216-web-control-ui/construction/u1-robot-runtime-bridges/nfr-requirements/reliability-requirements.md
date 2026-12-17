# Reliability Requirements — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Category | Requirement | Verification |
|---|---|---|---|
| `NFR6.1` | Test Coverage & Code Quality Floor | All modified and new Python modules in `ros2_ws/src/amr_bringup/amr_bringup/` MUST maintain `>= 90%` branch coverage (`ros2_ws/.coveragerc`, `branch = True`, `fail_under = 90`), pass `ruff` formatting/lint rules, and preserve 100% of existing C4/C5/C6 regression tests | `bash scripts/amr_release_checks.sh quick` (`pytest` + `coverage` branch report + `ctest`) |
| `NFR6.2` | IPC Fault Containment & Endurance | Zero tick-loop crashes on malformed JSON, `EMSGSIZE`, `No Map Loaded`, or abrupt client disconnect; fail-closed velocity zeroing / C3 `STOP` on gateway disconnect; deterministic socket/lock unlink in `close()`/`destroy_node()` for clean restart; zero FD or buffer leaks across 2-hour C5/C6 runs | Fault-injection, disconnect, restart, and repeated-cycle FD/buffer unit tests |
| `NFR9.1` | Hardware Commissioning Evidence Separation | All `U1` software unit, loopback C3, and Gazebo tests MUST stay strictly classified as software verification (`software-fixture`) and MUST NEVER claim physical ESP32-S3 hardware commissioning readiness (`pending-physical-check`) | Verified by `test_u3_commissioning_evidence.py` and physical test fixtures using loopback/mock peers only |
