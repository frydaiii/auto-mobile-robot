# Performance Design — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Latency & Cadence Architecture

- **Physical C3 Margin Split (`NFR1.1`)**: `PhysicalMotionGate` decouples the host-side deadman timer (`localExpiryNs = min(now + leaseDurationMs * 1_000_000, now + 180_000_000)`) from the wire-side ESP32-S3 watchdog deadline (`now + DRIVE_NS = 250 ms`), leaving `>= 70 ms` UDP transit margin for explicit C3 `STOP` (`DriveState::stopped`, `Fault::none`).
- **Low-Latency IPC Polling (`NFR1.2`)**: `SimulationProfile.tick()` (`10 ms`) and `PhysicalRuntime.poll()` (`2 ms`) execute non-blocking single-pass `OperatorRequests.poll()` handlers (`< 2 ms` work per tick) with zero blocking I/O.
- **Decoupled Passive Pose & Cached Map Revision (`NFR2.1`, `NFR2.2`)**:
  - `_step_passive_pose_observation()` reads ROS `/odom` + `map -> odom` TF (with `500 ms` monotonic TTL) or C1 `wheel_feedback` independently of `/map`, updating `poseMonotonicNs` only on new samples so `laptop_status.sock` stays `< 1 KiB` and streams at `>= 5 Hz`.
  - `StreamedMapServer` (`laptop_map.sock`) caches the latest serialized `(mapRevision, framed_bytes)` tuple compressed once per revision using `zlib.compress(raw_i8, level=1)` (`< 5 ms` for `400x400`), short-circuiting `knownRevision == mapRevision` in `< 1 ms` and draining writes incrementally across non-blocking `step_once()` ticks.
