# Observability Design — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Structured Telemetry & Secret-Free Audit Events

- **Authoritative State Snapshots (`NFR8.1`)**:
  - `laptop_status.sock` exposes `sessionOrigin`, `phase`, `canResume`, `mapRevision`, `mapMonotonicNs`, `pose`, `poseValid`, source-event `poseMonotonicNs`, and `faultReason` so `U2` computes accurate `poseAgeMs` and `mapAgeMs`.
  - `operator.sock` and `physical_operator.sock` expose `profile`, `mode`, `gateEpoch`, `modeGeneration`, `transitionState`, `stationary`, `linearVelocityMps`, `angularVelocityRadps`, `hardwareInhibited`, `faultReason`, and per-stream `health`/`health_causes`.
- **Structured Safety Transition Events (`NFR8.1`)**: `PhysicalMotionGate` logs JSON events via `adapter.event()` (rotating `physical.log`, 30 MiB cap, zero `robot.psk` material) on every inhibition, manual mode transition, `<= 180 ms` manual drive-lease expiry, and explicit `clear_inhibit` recovery.
