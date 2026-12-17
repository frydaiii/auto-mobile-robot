# Infrastructure Specification — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Local Offline Host Deployment Topology (`\$0` Cloud / Zero AWS)

- **Target Environment**: Operator laptop running Ubuntu 26.04 LTS + ROS 2 Lyrical (`Python 3.14` stdlib only, zero external cloud/CDN dependencies).
- **Executable Packaging**: Installed via `ros2_ws/src/amr_bringup/setup.py` as `amr_web_gateway = amr_bringup.web_control.server:main` inside `amr_bringup.web_control` (`C-RUN-01`), relocatable inside `amr-<version>.tar.gz` (`U4` allowlists `amr_bringup/web_control/*.py` and `ros/lib/amr_bringup/amr_web_gateway`).
- **Network & Process Isolation**:
  - Binds `--host` (default `0.0.0.0`, optional `127.0.0.1`) and `--port` (default `8080`, range `1..65535`) on the local private Wi-Fi LAN / loopback only.
  - Connects exclusively to owner-only `0700` `AF_UNIX` sockets inside `--runtime-dir` (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, and `operator.sock` or `physical_operator.sock`).
  - Never accesses `robot.psk`, never opens UDP sockets, and preserves `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
- **Resource Envelope**: Single process (`asyncio` event loop + `4`-worker IPC executor), `<= 10%` of one CPU core, `<= 256 MiB` RSS under `6` concurrent tabs.
