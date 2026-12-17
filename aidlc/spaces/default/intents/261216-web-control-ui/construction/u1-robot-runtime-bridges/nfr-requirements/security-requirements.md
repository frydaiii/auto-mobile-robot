# Security Requirements — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Category | Requirement | Verification |
|---|---|---|---|
| `NFR3.1` | Local IPC Peer Authentication | Every local Unix socket (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) MUST live in an absolute, symlink-free, owner-only `0700` runtime directory and reject any connecting peer whose Linux `SO_PEERCRED` UID differs from `os.getuid()` | Unit tests with mismatched expected UID and insecure (`0755`) / symlink runtime directories |
| `NFR3.2` | Credential & Transport Isolation | `robot.psk` (`0600`), derived C3 HMAC session keys, and raw UDP datagrams MUST NEVER leave `PhysicalRobotAdapter` / `physical_mapping_node` or appear in any `physical_operator.sock`, `laptop_status.sock`, or diagnostic log payload; `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` MUST remain enforced | Automated secret-leak assertions scanning serialized IPC responses and log outputs for key hex/bytes |
| `NFR3.3` | IPC Input Validation & Frame Caps | Enforce `allow_nan=False`, `math.isfinite` checks on velocities and poses, `{-1, 0, 100}` occupancy cell checks, `<= 16 KiB` `SOCK_SEQPACKET` caps (`laptop_status.sock` `< 1 KiB`), and `<= 4 KiB` request / `<= 8 MiB` response caps on `laptop_map.sock` | Unit tests exercising `NaN`/Inf, invalid cells, malformed JSON, and oversized frames |
| `NFR5.1` | Offline Standard-Library Boundary | All `U1` IPC framing, `zlib` compression, and `CommandGate` / `PhysicalMotionGate` extensions MUST rely solely on Python standard library + existing repo dependencies (`rclpy`, `PyYAML`) with zero external network calls or third-party runtime downloads | Verified under `unshare --net` and existing `amr_bringup` test environment |
| `NFR7.1` | Licensing & Budget Compliance | `U1` introduces ZERO paid dependencies or non-permissive third-party libraries (`\$0` budget; Python stdlib + existing Apache-2.0/MIT/BSD repo dependencies only) | Dependency inspection of `ros2_ws/src/amr_bringup/setup.py` & `package.xml` |
