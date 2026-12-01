# Existing Architecture

## Architecture Analysis

### System Overview

The implemented system is a local ROS 2/Gazebo process composition for manual 2D mapping. Three repository packages provide robot geometry, simulation assets/native contact behavior, and launch/application nodes. Upstream packages provide physics, bridges, state publishing, SLAM, RViz, and keyboard control. It has no web backend, database, cloud service, firmware tree, or implemented WiFi transport in the scanned source.

### Architectural Style

Message-driven robotics components composed by one ROS launch file, with pure Python policy/conversion helpers and a native Gazebo system plugin. This describes existing code, not a future architecture decision. Package ownership is documented at `README.md:134–135`; launch composition is `ros2_ws/src/amr_bringup/launch/mapping.launch.py:29–57`.

### Component Relationships

```mermaid
flowchart LR
    Operator[Operator] --> Keyboard[Upstream keyboard teleop]
    Keyboard --> Gate[Command Gate]
    Gate --> Bridge[ROS Gazebo bridge]
    Bridge --> Simulation[Gazebo robot and world]
    Simulation --> Bridge
    Bridge --> Feedback[Hardware Feedback]
    Feedback --> Gate
    Bridge --> SLAM[Upstream SLAM Toolbox]
    State[Robot state publisher] --> SLAM
    SLAM --> View[Upstream RViz]
    Bridge --> View
    State --> View
    SLAM --> Saver[Manual upstream map saver]
```

Text fallback: keyboard commands enter the gate, whose output reaches simulated drive through the bridge. Gazebo measurements return through that bridge; hardware feedback adapts them and supplies bumper status to the gate. LiDAR, odometry/TF and robot transforms support SLAM and RViz. Map saving is separately invoked by the operator.

This diagram describes the simulation: the owner confirmed **no physical bumper switches or bumper assembly are installed for now** (`README.md:95–103`). The three bumper zones and their feedback remain simulated; BOM 26–27 describe future Stage 4 equipment. The current `require_bumpers: true` defaults still require fresh clear bumpers, so a physical deployment lacking those publishers would stay blocked. Hardware-specific stopping/configuration remains later bring-up work; this documentation update changes no code or configuration. See [motion-gate details](api-documentation.md#current-physical-bumper-availability).

### Data Flow and State Ownership

- `/cmd_vel` → gate → `/cmd_vel_safe` → Gazebo `/model/amr/cmd_vel`. The bridge is the only configured command route to the simulated DiffDrive.
- Gazebo publishes wheel-derived odometry, joint state, scans, and raw sensor/contact streams. Python adapters emit hardware-style observations.
- SLAM Toolbox consumes `/scan` and odometry/robot TF, publishes the map and `map → odom`. Gazebo DiffDrive owns `odom → base_link`; robot-state publishing owns robot-joint/static edges (`README.md:206–211`, Xacro:236–246).
- Command/bumper freshness uses Python monotonic receipt time and a steady ROS timer; simulation time timestamps measurements and drives native simulation behavior. Pausing simulation stops bumper snapshots, so the gate eventually blocks motion.
- `CommandGate` retains the last valid command and bumper receipts; `EncoderTicks` retains initial wheel positions and last timestamp. No repository database or map-state lifecycle coordinator was found.
- Occupancy-map export/import is an operator action through upstream map tools, documented separately from launch. Saved occupancy data does not establish serializable state for resumed SLAM.

### Existing Design Choices and Implications

| Observed choice | Evidence | Implication / documented limitation |
| --- | --- | --- |
| Pure policy separated from ROS adapters | `command_gate.py`, `hardware_feedback.py` | Core bounds/conversions can be exercised without launching Gazebo |
| Native sensors and contact snapshots | Xacro sensor sections; `bumper_state.cpp:42–76` | Environment-derived measurements; simplified electrical, optical, and contact behavior |
| Missing contact components withhold feedback | `bumper_state.cpp:53–63` | Gate ages out feedback rather than receiving invented clear state |
| Fixed absolute ROS topics | Node constructors, bridge YAML | Simple one-robot setup; concurrent instances need isolation |
| YAML-configured robot and gates | `mapping.launch.py:19–25,42–49` | Shared geometry parameters; malformed/missing keys currently fail via normal exceptions |
| Ideal drive plus sensor approximations | Xacro; README simulation limits | Does not qualify actual motor, sensing, power, or wireless behavior |

Formal ADRs and contemporaneous alternative comparisons were not found. Historical design notes explain choosing native sensors over independent synthetic readings; they do not authorize new architecture choices here. Current local simulation has no application authentication boundary; access is through the ROS environment/processes. A future physical network path requires its own design; this scan does not assume its security or reliability.

### Improvement Opportunities

The approved outcome requires new exploration/session orchestration, continued-map-state behavior, dynamic-map validation, charging recovery, and physical transport integration. Preserve the current gate and feedback semantics when defining those boundaries. Existing hard-coded topics, launch YAML diagnostics, and documented shutdown behavior deserve attention during later design; this analysis selects no replacement technologies or algorithms.

## Interaction Diagrams

### Manual Drive and Stop

```mermaid
sequenceDiagram
    participant O as Operator
    participant T as Keyboard teleop
    participant G as Command Gate
    participant D as Gazebo drive
    participant F as Hardware Feedback
    O->>T: Hold driving key
    T->>G: Twist on cmd_vel
    G->>G: Validate, clamp, scale wheel speeds
    G->>D: Twist through cmd_vel_safe bridge
    F->>G: Fresh bumper snapshots
    alt Contact, stale feedback, or expired command
        G->>D: Zero Twist
    else Command and all bumpers valid
        G->>D: Bounded Twist
    end
```

Text fallback: the gate accepts keyboard velocity only while it and all required bumper receipts are valid; any stop condition yields zero at the next steady timer update. Contact release alone cannot revive an old command.

### Mapping and Manual Export

```mermaid
sequenceDiagram
    participant S as Gazebo sensors and drive
    participant B as ROS Gazebo bridge
    participant M as SLAM Toolbox
    participant V as RViz
    participant O as Operator
    participant E as Upstream map saver
    S->>B: Scan, odometry, and TF
    B->>M: ROS observations
    M->>V: Map and map transform
    O->>E: Request map export
    M->>E: Occupancy map
    E-->>O: YAML and PGM files
```

Text fallback: bridged observations update SLAM and RViz. The operator separately calls a map saver to create YAML/PGM; no resumed-SLAM state transaction is implemented by this flow.

Diagram syntax was checked by inspection against simple Mermaid flowchart/sequence constructs; no renderer was executed.
