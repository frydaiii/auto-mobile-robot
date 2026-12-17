# User Personas — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Context

Derived from `requirements.md`, `business-overview.md`, `component-inventory.md`, and `team-practices.md` for the single-team, local-Wi-Fi deployment on the external Ubuntu 26.04 LTS operator laptop (`AMD Ryzen 7 8745HS`) paired with the 2WD differential-drive robot (Gazebo simulation and physical ESP32-S3 hardware).

---

## Persona Priority Ranking

| Priority | ID | Persona | Primary Device Context | Primary Value Delivered |
|---|---|---|---|---|
| **1 (Primary)** | `P1` | **Primary Robot Operator** | Laptop browser (`>= 1024 px`) and phone/tablet browser (`>= 360 px`) over local Wi-Fi | Live spatial awareness (`Known Map` / `Discovering Map`), active-mapping `Stop Mapping` / `Resume`, stationary mode switching, and fail-safe deadman manual driving |
| **2 (Secondary)** | `P2` | **Concurrent Floor Observer** | Secondary phone, tablet, or laptop browser on local Wi-Fi | Safe read-only live map and status monitoring with zero risk of accidental robot motion, plus stationary takeover if needed |
| **3 (Enabling)** | `P3` | **Robotics Developer / Maintainer** | Ubuntu 26.04 LTS terminal, ROS 2 launch tools, CI & release packager | Unified simulation launch (replacing Stage 1 keyboard teleop), physical profile integration (`physical_mapping.launch.py`), offline release archive parity, and `>= 90%` whole-codebase TDD verification |

---

## `P1`: Primary Robot Operator

- **Role**: Hands-on robot operator running indoor mapping sessions and driving the robot manually when recovering from tight spaces, positioning for exploration, or verifying localization.
- **Context & Environment**: Operates either seated at the Ubuntu 26.04 LTS laptop or walking alongside the 2WD robot indoors holding a phone or tablet on the local Wi-Fi network. Does not want to type `teleop_twist_keyboard` keys in a separate terminal or launch RViz2 just to see where the robot is.
- **Core Goals**:
  - Open one browser URL and immediately see whether the robot is on a **Known Map** or actively building a **Discovering Map**, plus its real-time position and heading.
  - Safely pause an active autonomous mapping session (`Stop Mapping`), switch into `manual` mode, drive slowly and predictably with hold-to-move controls (`Slow` 50% default or `Normal` 100%), and switch back to `autonomous` (`Switch to Auto`) only when stationary.
  - Trust that letting go of the button, locking the phone screen, switching tabs, or walking out of Wi-Fi range stops the robot in a fraction of a second.
- **Pain Points**:
  - Juggling multiple terminals (`mapping.launch.py`, `teleop_twist_keyboard`, `laptop_mapping_operator`, RViz2) during indoor runs.
  - Accidental robot motion when switching tabs, bumping a mobile screen, or forgetting whether the robot is in `autonomous` or `manual` mode.
  - Uncertainty about why a mode switch or drive command was blocked when the robot is still moving or hardware is inhibited.
- **Accessibility & Ergonomics Needs**: High-contrast dark-mode utility layout, `>= 48x48 px` touch targets for one-handed phone operation, paired icon + text badges (never color alone), and full desktop keyboard control (`WASD`/Arrows + `Spacebar`).

---

## `P2`: Concurrent Floor Observer

- **Role**: Teammate, lab partner, or the operator's own secondary screen monitoring a live run from another browser tab or mobile device on the same local Wi-Fi network.
- **Context & Environment**: Opens the local gateway URL while `P1` is already running autonomous mapping or manual driving. Needs live situational awareness without disrupting the active controller.
- **Core Goals**:
  - View the live 2D map, robot pose, mode, active controller badge, and any host inhibit/fault banner in real time without accidentally seizing control.
  - Pan and zoom the map independently to inspect explored rooms or obstacles, then click `Re-center on Robot` to resume Auto-Follow.
  - Claim control cleanly via `Take Control` only when no one holds control or when the robot is stationary (or after a disconnected controller's `3.0 s` stale-tab lock expires).
- **Pain Points**:
  - Accidentally fighting another tab for robot control or sending conflicting velocity commands.
  - Seeing stale map/pose data without knowing whether telemetry froze or the connection dropped.

---

## `P3`: Robotics Developer / Maintainer

- **Role**: Engineer developing, testing, launching, and packaging the ROS 2 (`ros2_ws/src/amr_bringup`, `amr_description`, `amr_simulation`) and ESP32-S3 (`firmware/esp32_robot_controller`) codebase.
- **Context & Environment**: Works on Ubuntu 26.04 LTS with ROS 2 Lyrical, Gazebo Sim 10, `.agents/skills/run-amr-project/`, `scripts/release_archive.py`, and `.github/workflows/amr-release.yml`. Operates 100% offline with zero cloud dependencies and strict `LOCALHOST` ROS DDS isolation.
- **Core Goals**:
  - Launch simulation + mapping + local web control UI through one unified primary launch command (retiring standalone `mapping.launch.py` + `teleop_twist_keyboard` as the primary workflow) and see clickable `localhost` and LAN IPv4 URLs immediately.
  - Integrate the web UI with `physical_mapping.launch.py` and `laptop_mapping.launch.py` while keeping `robot.psk`, the private C3 UDP link, and `LOCALHOST` ROS DDS completely isolated from browser clients.
  - Keep `scripts/release_archive.py` allowlists, offline smoke checks, and `>= 90%` automated test coverage (Python branch coverage across `ros2_ws/src/amr_*` and `scripts/`, frontend JS/TS, and C++ components) green on every commit.
- **Pain Points**:
  - Port conflicts or missing pre-built frontend assets failing silently at runtime instead of giving an actionable startup error.
  - Drift between dev launch workflows, `.agents/skills/run-amr-project/`, and allowlisted offline release archives.

---

## Persona Relationships

- **`P1` <-> `P2`**: Share the same single-screen web UI served by the local host gateway. Role differentiation is enforced dynamically by the host's exclusive single-tab control lock (`Controlling` vs. `Read-Only Viewing`), so `P2` can become `P1` via stationary `Take Control` and `P1` becomes `P2` via `Release Control`, takeover demotion, or page reload.
- **`P3` -> `P1` & `P2`**: Provisions, launches, and packages the local gateway and simulation/physical host profiles that `P1` and `P2` connect to over the local LAN.
