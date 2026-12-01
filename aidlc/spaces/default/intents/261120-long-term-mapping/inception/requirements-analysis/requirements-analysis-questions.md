# Requirements Analysis Questions

## Sources

- Initial request: "from hardware list in readme, build software for robot so it can do long-term 2d mapping" (`project-description.json`).
- [Approved intent](../../ideation/intent-capture/intent-statement.md) and [approved scope](../../ideation/scope-definition/scope-document.md): required mapping outcomes, operating envelope, existing tools, charging procedure, and evidence boundary.
- [Constraint register](../../ideation/feasibility/constraint-register.md): all physical sensors through ESP32-S3 and WiFi to the off-robot laptop, plus conditions awaiting evidence.
- [Existing business overview](../../../../codekb/auto-mobile-robot/business-overview.md), [architecture](../../../../codekb/auto-mobile-robot/architecture.md), and [code structure](../../../../codekb/auto-mobile-robot/code-structure.md): manual simulation baseline and missing session/persistence coordination.
- [Affirmed practices](../practices-discovery/team-practices.md): TDD, 90% Python coverage floor, operator-controlled installation/launch/flashing, automatic versioned packages, and later CI formatting/lint checks.
- `README.md`: robot baseline, target platform, and no physical bumpers installed for now. Simulation gate settings are unchanged; hardware stopping remains a design and commissioning obligation.

## Already Decided

These questions retain autonomous exploration, the same extendable map across restarts, avoidance and persistent-map cleanliness as separate outcomes, and automatic relocalization after charging without a supplied pose. The operator pauses or stops before lifting. Failed ambiguous recovery stays stopped and preserves the map. When exploration is complete, save, stop, report, and wait for another operator-started session.

The existing targets remain: indoor home/laboratory up to 100 square metres, a two-hour session, three save/restart/resume cycles, and overlapping fixed wall edges within 0.15 m. Existing command-line tools and visualization suffice. The ESP32-S3/WiFi arrangement and pending physical qualification remain in effect. No charging dock, continuous patrol after completion, automatic pickup detection during active motion, long-parked furniture handling, or additional physical hazard coverage is added here.

Algorithm, transport, package format, sensor calibration, and detailed test procedures remain later design work.

## Q1. [Robot operator] Choosing the map at the start of a session

Continuing the same map is already required. Does this release need to manage several separate room/building maps, or is one active map enough? This determines what the start/resume commands must let you choose.

A. One active map is enough. Resume its saved progress by default; starting a fresh map is an explicit action that preserves the previous saved map rather than silently overwriting it.
B. Manage several named maps. I must explicitly select the map to resume or create a new named map; do not combine different places automatically.
C. I have a different map-selection workflow; describe it.
X. Other (please specify)

[Answer]:B

## Q2. [Robot operator] Progress retained after an unexpected shutdown

Normal pause/stop/completion must save mapping progress. If the laptop process crashes or power is lost before a normal save, how much recent mapping work may be lost? Every choice requires an interrupted save to preserve the last valid saved state and forbids reporting a failed save as successful.

A. Save recoverable progress automatically so an unexpected shutdown loses at most one minute of mapping under the agreed operating workload. Normal pause/stop/completion still saves the latest progress.
B. Recovering the most recent completed save is sufficient, even if more than one minute of subsequent mapping is lost. Normal pause/stop/completion still saves the latest progress; no periodic saving guarantee is required.
C. I need a different maximum loss or saving policy; describe it.
X. Other (please specify)

[Answer]:A

## Q3. [Robot operator] Restarting motion after a communication or sensor fault

Missing/stale control or required sensor data must stop autonomous movement. After the link and required data recover, should motion restart automatically or wait for you? This concerns data/link faults, not the already-required automatic relocalization after a normal manual-charging interruption. Invalid localization, a failed map load/save, and unresolved faults must not authorize movement.

A. Remain stopped after a data/link fault until I explicitly request resume through the existing tools. Resume still requires fresh required data and a valid position.
B. Automatically resume the interrupted task after fresh required data and a valid position are restored; show the fault and recovery in status/logs.
C. Use different behavior for different faults; describe which recover automatically and which wait for me.
X. Other (please specify)

[Answer]:A

## Q4. [Robot operator] Maximum wait for automatic relocalization

After manual charging and placement in a distinctive already mapped area, automatic recovery without a supplied pose is required, and ambiguous attempts must be bounded. What maximum wait is acceptable once the robot has fresh required sensor data and the automatic recovery attempt begins? The robot remains stopped until its position is reliable; success before the deadline may resume mapping automatically. At the deadline, unresolved recovery reports failure and remains stopped with the map preserved. Sensor outage time is handled separately as a data fault.

A. Use a maximum of 60 seconds for each automatic recovery episode, including any internal retries.
B. Use a maximum of 120 seconds for each automatic recovery episode, including any internal retries.
C. I need a different maximum wait; state it in seconds or minutes.
X. Other (please specify)

[Answer]:A

## Q5. [Product owner] Temporary-obstacle behavior in the saved map

The release must keep passing people and short-lived obstacles from leaving lasting traces in the saved map. The owner requested research into SLAM Toolbox before deciding how to verify that outcome.

[Answer]:C. Pls research about how slam toolbox detect dynamic obstacles to build long-term map

### Research for Q5

- Standard SLAM Toolbox builds an occupancy grid from laser scans. Karto counts beam hits and pass-throughs and uses their ratio to decide whether a cell is occupied. A later scan through a cleared footprint can add free-space evidence, but the outcome depends on which scans are incorporated and how much hit evidence remains. The implementation provides no object classification or fixed clearing deadline. [Occupancy grid implementation](https://github.com/SteveMacenski/slam_toolbox/blob/ros2/lib/karto_sdk/include/karto_sdk/Karto.h#L5827-L5885)
- Experimental lifelong mapping scores nearby older scans using overlap, graph connections, and the previous score. It removes entire low-scoring scan nodes and their constraints. This can remove stale observations, but the same scans may contain useful fixed structure, so wall preservation needs its own check. [Maintainer's explanation](https://github.com/SteveMacenski/slam_toolbox/wiki/Experimental-Lifelong-Mapping-Node) · [Lifelong mapping implementation](https://github.com/SteveMacenski/slam_toolbox/blob/ros2/src/experimental/slam_toolbox_lifelong.cpp)
- Nav2 can mark obstacles and clear space by raytracing in the planning costmap. Check the saved occupancy map separately, including after reloading the saved mapping state, to catch a footprint that reappears. [Nav2 obstacle layer](https://ros-navigation.github.io/mkdocs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/costmap_2d/costmap_plugins/obstacle/) · [SLAM Toolbox persistence](https://github.com/SteveMacenski/slam_toolbox/blob/ros2/README.md#lifelong-mapping)

## Q6. [Product owner] Evidence for clearing temporary obstacles

After a passing person or short-lived obstacle leaves and the robot observes the footprint as clear, verify that the footprint becomes traversable and that it remains clear in the saved map after reload. Verify that fixed walls are preserved, including the existing 0.15 m alignment target. Verify obstacle avoidance separately while the obstacle is present.

[Answer]: The owner removed the numerical clearing-time requirement. Verify the mapping and traversability outcomes above.

## Consolidated Summary Confirmation

- **Map selection.** Manage several named maps. The operator explicitly chooses which saved map to resume or creates a new named map. Maps of different places stay separate.
- **Saving and recovery.** Save the latest mapping progress on pause, stop, or exploration completion. Under the agreed workload, automatic saves limit progress lost after a crash or power loss to one minute. An interrupted save preserves the last valid state. A failed save reports an error.
- **Communication and sensor faults.** Lost or stale control or required sensor data stops autonomous motion. After recovery, the operator must explicitly resume. Motion still requires fresh data, reliable localization, and resolved faults, including map load or save failures.
- **Recovery after manual charging.** After the operator pauses or stops before lifting and returns the robot to a distinctive mapped area, the robot automatically relocalizes without a supplied pose. The attempt has up to 60 seconds from its start with fresh required data, including retries. Mapping can resume once the pose is reliable. An unresolved attempt reports failure, stays stopped, and preserves the map.
- **Temporary obstacles.** Verify avoidance while the obstacle is present. Once it leaves and the robot observes the footprint as clear, verify that the area becomes traversable, stays clear after saving and reloading, and that fixed walls remain aligned within 0.15 m. SLAM Toolbox research informs the design. Acceptance uses these observable outcomes without a numerical clearing deadline.
- **Release targets.** Retain autonomous indoor exploration up to 100 square metres, a two-hour mapping session, and three save/restart/resume cycles extending the same map. When no further exploration is available, save, stop, and wait for the operator. Deliver working simulation, software for the ESP32-S3 and off-robot laptop using WiFi, and reproducible commissioning instructions. Physical validation remains pending.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
