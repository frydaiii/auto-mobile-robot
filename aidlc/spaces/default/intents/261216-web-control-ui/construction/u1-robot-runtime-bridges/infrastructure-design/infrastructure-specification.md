# Infrastructure Specification — `u1-robot-runtime-bridges`

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Deployment

| Facet | Choice | Rationale |
|---|---|---|
| Compute Model | Native Linux processes on Ubuntu 26.04 LTS operator laptop (`simulation_profile`, `laptop_mapping`, `physical_mapping`) via ROS 2 `ament_python` | Zero cloud infrastructure (`NFR5.1`, `NFR7.1`); direct access to local `0700` Unix sockets and private Wi-Fi UDP socket |
| Networking Topology | Localhost-only ROS 2 DDS (`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`), owner-only `0700` `AF_UNIX` sockets inside `runtime_dir`, and bound private Wi-Fi UDP (`SO_BINDTODEVICE`) to ESP32-S3 | Prevents ROS DDS and C3 UDP / `robot.psk` exposure (`NFR3.1`, `NFR3.2`) |
| Storage Strategy | Existing atomic local JSON `MapStore` (`map_root`) and rotating `physical.log` (30 MiB cap) inside `runtime_dir` | Zero external database servers; preserves C5 crash-consistency invariants |
| Environments | Local developer/CI headless simulation (`quick`, `c4`, `c5`) and operator-controlled physical Ubuntu 26.04 laptop (`c6`, floor commissioning) | Enforces `NFR9.1` separation between software simulation checks and physical commissioning |
| IaC / Packaging Approach | ROS 2 `colcon` (`setup.py` + `CMakeLists.txt`) + relocatable allowlisted archive (`scripts/release_archive.py`, owned by `U4`) | Offline relocatable delivery without cloud IaC |
| Resource Sizing | Single-core `< 5%` incremental IPC CPU overhead; `<= 8 MiB` cached map buffer (`NFR4.2`) | Fits well inside external laptop baseline (`Ryzen 7 8745HS`, 22 GiB RAM) |

## Infrastructure Services

| Service | Role | Configuration | Notes |
|---|---|---|---|
| `runtime_dir` Unix IPC (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, `physical_operator.sock`) | Local queue / IPC boundary | Mode `0700`, `SO_PEERCRED` UID match, `flock` `.lock` files, `<= 4` peers, `1.0 s` peer deadline | Unlinks `.sock` files and closes `.lock` FDs on shutdown (`NFR3.1`, `NFR4.1`, `NFR6.2`) |
| `MapStore` (`map_root`) | Local durable store | Atomic temp-file + `fsync` + `os.replace` JSON versions | Preserves existing 2-tuple origin compatibility (`OccupancyGrid.origin_yaw = 0.0` default) |
| Private Wi-Fi C3 UDP (`ConnectedUdp`) | Hardware transport | `SO_BINDTODEVICE` on private RFC1918 Wi-Fi subnet, `0600` `robot.psk`, `O_NOFOLLOW` | Strictly isolated inside `physical_mapping` process (`NFR3.2`) |

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
|---|---|---|---|
| `runtime_dir` (`laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`) | `u1-robot-runtime-bridges` | `u2-web-control-gateway`, `u4-launch-and-packaging` | Owner-only `0700` dir, `SO_PEERCRED` UID check (`C-IPC-01`) |
| `runtime_dir` (`operator.sock`, `physical_operator.sock`) | `u1-robot-runtime-bridges` | `u2-web-control-gateway`, `u4-launch-and-packaging` | Owner-only `0700` dir, `SO_PEERCRED` UID check (`C-IPC-02`) |
