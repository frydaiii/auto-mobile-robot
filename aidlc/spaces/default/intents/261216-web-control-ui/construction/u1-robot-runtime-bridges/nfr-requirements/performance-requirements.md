# Performance Requirements — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Category | Target | Measurement / Verification |
|---|---|---|---|
| `NFR1.1` | Physical Deadman Cutoff | Local host manual drive-lease expiry fires explicit C3 `STOP` within `<= 180 ms` while on-wire C3 `DRIVE.valid_until` stays at full `250 ms` (`DRIVE_NS`), preserving `>= 70 ms` UDP delivery margin ahead of ESP32-S3 `Fault::watchdog` | Deterministic injected-clock unit tests on `PhysicalMotionGate` & `PhysicalRobotAdapter` |
| `NFR1.2` | Simulation & Physical Dispatch Latency | Per-tick IPC handler work stays `< 2 ms`, yielding loopback round-trip `<= 20 ms` on `operator.sock` (`10 ms` tick) and `<= 5 ms` on `physical_operator.sock` (`2 ms` poll); simulation manual drive lease expires within `<= 300 ms` alongside `<= 50 ms` Gazebo actuator lease expiry | Unit & loopback `operator.sock` / `physical_operator.sock` latency assertions |
| `NFR2.1` | Passive Live Pose Cadence | `_step_passive_pose_observation()` updates live pose and source-event `poseMonotonicNs` at `>= 5 Hz` (`<= 200 ms`) independently of `/map` updates during `ready`, `paused`, `stopped`, and `completed` phases | 20 Hz `step_once()` cadence tests with stalled `/map` and active wheel/odom updates |
| `NFR2.2` | Non-Blocking Map Snapshot Serialization | `laptop_map.sock` compresses a `400x400` occupancy grid (`160,000` cells) using `zlib` level `1` in `< 5 ms` and drains multi-buffer writes incrementally across `step_once()` ticks without blocking the 20 Hz control loop; `knownRevision == mapRevision` short-circuits in `< 1 ms` | Benchmark unit test with `400x400` grid and partial-write non-blocking socket test |
