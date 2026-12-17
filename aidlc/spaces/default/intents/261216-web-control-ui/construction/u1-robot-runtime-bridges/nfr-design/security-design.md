# Security Design — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Defense-in-Depth Controls

- **Owner-Only Unix Domain Socket Perimeter (`NFR3.1`)**: All five local sockets (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) validate the parent `runtime_dir` (`is_absolute`, `not is_symlink`, `st_uid == os.getuid()`, `st_mode & 0o077 == 0`) with exclusive `flock()` `.lock` files and check Linux `SO_PEERCRED` (`uid == os.getuid()`) on every `accept()`.
- **Process-Level Secret & Network Isolation (`NFR3.2`)**: `robot.psk` (`0600`, `O_NOFOLLOW`), C3 HMAC session keys, and raw UDP datagrams remain strictly inside `PhysicalRobotAdapter` / `physical_mapping_node`. `physical_operator.sock` exposes only normalized JSON state/control records, and `configure_local_ros()` preserves `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
- **Fail-Closed Input Validation (`NFR3.3`)**: Every IPC endpoint parses JSON with strict type/range checks (`math.isfinite`, `allow_nan=False`, `leaseDurationMs in [50, 300]`, cells in `{-1, 0, 100}`, `<= 4 KiB` map request cap, `<= 8 MiB` map response cap, `<= 16 KiB` `SOCK_SEQPACKET` cap), and clamps manual velocities through `CommandGate` (`require_bumpers=False` on physical, configured bumpers on simulation) prior to actuator/C3 output.
- **Offline Stdlib & License Guarantee (`NFR5.1`, `NFR7.1`)**: Uses Python stdlib (`socket`, `zlib`, `base64`, `struct`, `json`, `fcntl`) and existing repo packages only (`\$0` cost, zero new external packages, zero runtime internet calls).
