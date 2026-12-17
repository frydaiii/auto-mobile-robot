# Environment Provisioning Clarifying Questions — `web-control-ui`

All four environment provisioning questions are settled by the project's affirmed local-only architecture (`team.md` §Deployment, `project.md` §Forbidden, `u4` `infrastructure-specification.md`, and `cd-config.md`). No AWS or cloud infrastructure is used (`\$0` cloud budget).

## Q1: Are All Environments Provisioned per Infrastructure Design?
- **Status**: Verified locally (no cloud provisioning required)
- **Answer**: Yes — the local Ubuntu 26.04.1 LTS operator laptop (`ROS 2 Lyrical`, `Python 3.14.4`, `Node.js v26.15.0`, `GCC 15.2.0`) and local `ros2_ws/install/` overlay (`amr_description`, `amr_simulation`, `amr_bringup`, `web_static/`) are built and verified. CI release qualification uses GitHub-hosted `ubuntu-26.04` runners (`lint`, `quick`, `c4`, `package`) plus operator-managed self-hosted `amr-qualification` runners (`c5`, `c6`).

## Q2: Are Network Planes & Isolation Controls Correct?
- **Status**: Verified (`C-01`, `C-03`, `C-04`)
- **Answer**: Zero cloud VPCs/subnets/NACLs apply. Local host plane separation is enforced:
  - ROS 2 DDS hard-locked to `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.
  - Inter-process Unix sockets (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) inside owner-only `0700` directories with `SO_PEERCRED` peer UID validation.
  - Web UI bound to operator LAN (`0.0.0.0:8080` default, configurable to `127.0.0.1`) with strict `Content-Security-Policy: default-src 'self'`.
  - Private ESP32-S3 C3 UDP link (`10.42.0.2:4210`) isolated inside `physical_mapping_node` and never exposed to browsers.

## Q3: Are Secrets Properly Isolated & Injected?
- **Status**: Verified (`NFR3`, `C-04`)
- **Answer**: Zero cloud Secrets Manager or SSM Parameter Store resources exist. Physical robot C3 pre-shared key (`robot.psk`) is stored locally outside the repository and outside `$HOME/amr/<version>/` with `0600` file permissions, read exclusively by the physical host adapter, never mounted into `amr_web_gateway`, and redacted from all structured logs and browser payloads.

## Q4: Is Cross-Plane / Device Connectivity Validated?
- **Status**: Verified for local host/loopback; physical LAN deferred to operator commissioning (`NFR9`)
- **Answer**: Loopback HTTP/WebSocket (`/`, `/api/v1/health`, `/api/v1/snapshot`, `/ws/v1/session`) and AF_UNIX IPC bridges are verified locally; physical Wi-Fi LAN (`10.42.0.2:4210`) connectivity is validated exclusively during operator-supervised bench commissioning (`firmware/esp32_robot_controller/COMMISSIONING.md`).
