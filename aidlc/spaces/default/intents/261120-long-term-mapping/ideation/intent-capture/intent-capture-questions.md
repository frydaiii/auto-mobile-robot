# Intent Capture Questions

## Sources

- [desc] Initial description: "from hardware list in readme, build software for robot so it can do long-term 2d mapping"
- [scope] Workflow-selected scope: `mvp`.

## Q1. [Robot owner] Confirm the README baseline

The README describes the following proposed hardware and existing simulation. Which details should govern this work?

- Compute: ESP32-S3 and a laptop. README, Current configuration: "Laptop for initial development".
- Drive: two encoder motors, 65 mm wheels, and MKE-M18 motor driver. README, Current configuration: "One MKE-M18, two channels, I²C".
- Mapping sensor: LDROBOT LD14, with MPU6050 available. README, Current configuration: "LDROBOT LD14 360° scanning LiDAR".
- Existing software: ROS 2 mapping simulation, with real hardware qualification pending. README: "The simulation now includes motor speed limits and hardware-style feedback."

A. These details are correct; build on this baseline.
B. Some details need changing; specify which and how.
C. Final hardware baseline is not yet defined.
X. Other (please specify)

[Answer]:A

## Q2. [Robot owner] Meaning of long-term mapping

What should the robot achieve over time? This determines whether persistence across restarts, continuous endurance, or both are essential.

A. Both: map for extended sessions and save, reload, and extend the same map across days and restarts.
B. Save, reload, and extend maps across separate sessions; continuous endurance is secondary.
C. Run continuously for an extended session; resuming mapping after restart is secondary.
D. Not yet defined; discuss the intended result.
X. Other (please specify)

[Answer]:A

## Q3. [Product owner] Beneficiary, current pain, and reason for this work

Who needs this capability, what is currently preventing them from getting a useful map, and why build it now?

A. I am building a personal or learning prototype and need a repeatable path from the existing simulation to useful mapping on the listed robot.
B. This is for a specific real deployment or another user; describe the user, current problem, and reason for doing it now.
C. User, pain, and initiative trigger are not yet defined.
X. Other (please specify)

[Answer]:A

## Q4. [Robot operator] Mapping environment and measurable success

Where will the robot map, and what would demonstrate that long-term mapping works? Include approximate area, session duration, restart/resume count, acceptable map error, and any changes in the environment.

A. Use this proposed initial target: an indoor home or lab up to 100 square metres, a two-hour session, three save/restart/resume cycles, and overlapping fixed wall edges within 0.15 m; larger or changing environments can follow later.
B. I have a different environment or acceptance target; describe it with any known measurements.
C. Environment and numerical targets are not yet defined; work them out with me.
X. Other (please specify)

[Answer]:A

## Q5. [Product owner] First-version product boundary

The workflow scope is already mvp. Which robot behavior should this first version include, and what should it leave out?

A. Operator-driven mapping, saving, resuming, and mapping-related fault handling; autonomous exploration, point-to-point navigation, docking, and charging can follow later.
B. Autonomous exploration or navigation is required for mapping in this version; explain the expected behavior and whether docking or charging is also required.
C. First-version exclusions are not yet defined.
X. Other (please specify)

[Answer]:B and there is not docker for now, the robot should be able to localize when i pick it up for charging and return it back to the floor.

## Q6. [Hardware integrator] Hardware availability and delivery evidence

What hardware can be tested now, and what result must this delivery demonstrate? This distinguishes software readiness from a measured run on the physical robot.

A. Hardware is not assembled or available yet; deliver working simulation, hardware software, and reproducible commissioning steps, with physical validation explicitly pending.
B. Some or all hardware is available; describe the assembled parts, laptop operating system, and tests that can be performed.
C. Hardware availability and physical validation expectations are not yet defined.
X. Other (please specify)

[Answer]:A

## Q7. [Product owner] Stakeholders and decision authority

Who operates and maintains the robot, and who decides scope and priorities?

A. I am the operator, maintainer, and final decision-maker; no other stakeholders are identified.
B. A team or other stakeholders are involved; identify their roles, interests, and who has final authority.
C. Stakeholders and decision authority are not yet defined.
X. Other (please specify)

[Answer]:A

## Q8. [Project coordinator] Communication requirements

Besides decisions and approvals in this conversation, is any reporting or communication cadence needed?

A. No additional reporting; keep progress and decisions in this conversation and the project record.
B. Additional milestone reports or a reporting cadence are needed; specify audience and timing.
C. No communication requirements have been defined yet.
X. Other (please specify)

[Answer]:A

## Q9. [Product owner] Autonomous mapping behavior and charging boundary

Your Q5 answer requires autonomous movement and says there is no "docker" for now. Which description matches the first version? These choices interpret that word as a charging dock; correct that interpretation if needed.

A. The robot autonomously explores unknown indoor space to build and extend its map, avoids obstacles, and can resume mapping after I manually charge it; no automatic charging dock in this version.
B. I select destinations or a route and the robot navigates while updating its map; discovering unexplored space by itself and an automatic charging dock are outside this version.
C. The autonomous behavior or charging boundary is not yet defined; discuss it with me.
X. Other (please specify)

[Answer]:A

## Q10. [Robot operator] Assistance after carrying the robot

Your Q5 answer requires the robot to find its position after being picked up for charging and placed back on the floor. How much operator assistance is acceptable, including if it is placed at a different position or heading in an already mapped area? Motion should wait until its position is sufficiently reliable; detailed checks will be defined in requirements.

A. It must find its position automatically without me providing a starting pose, then resume its mapping task.
B. I can explicitly request relocalization and resume, but should not have to provide a starting pose.
C. I can provide an approximate position and heading before it resumes.
D. The acceptable level of operator assistance is not yet defined.
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- Hardware baseline: use the README ESP32-S3, laptop, encoder drive, MKE-M18, LD14, and MPU6050 baseline, building on the existing mapping simulation. [Q1]
- Purpose: a personal or learning robot with a repeatable path from simulation to useful physical mapping. [Q3]
- Long-term mapping: extended sessions plus saving, reloading, and extending the same map across days and restarts. [Q2]
- Initial acceptance targets: indoor home or lab up to 100 square metres, a two-hour mapping session, three save/restart/resume cycles, and overlapping fixed wall edges within 0.15 m. The initial environment and numerical targets remain unchanged; moving and temporary obstacles are now included. [Q4] [Q11]
- Autonomous behavior: explore unknown indoor space, avoid obstacles including moving or temporary objects, and build and extend the map. [Q5] [Q9] [Q11]
- Long-term map in dynamic surroundings: prevent moving or temporary observations from becoming lasting obstacles in the saved map, preserve the map of stable walls and structures, and allow a previously blocked area to become traversable again after the object leaves. [Q11]
- Charging and relocation: the operator carries and manually charges the robot; there is no automatic charging dock in this version. After placement at a different position or heading in an already mapped area, find the pose automatically without an operator-supplied starting pose, then resume mapping. Keep motion stopped until the position is sufficiently reliable. [Q5] [Q9] [Q10]
- Delivery evidence: working simulation, software for the listed hardware, and reproducible commissioning steps; physical validation remains pending because hardware is not assembled or available. [Q6]
- Stakeholders: the user is the operator, maintainer, and final decision-maker; no additional stakeholders or reporting cadence are required. Progress and decisions stay in this conversation and the project record. [Q7] [Q8]

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct

## Q11. [Robot owner] Dynamic obstacles and the long-term map

You requested: "i have one more request about outcome: robot should provide long-term map, mean it should advoid dynamic obstacles."

Moving around a person and keeping that person out of the persistent map are different behaviors. Which outcome should this version provide? Here, dynamic obstacles means moving or temporary objects such as people walking through the room. This question revises the earlier deferral of changing environments only as far as your chosen answer specifies.

A. Both: avoid moving or temporary obstacles while driving, and prevent those temporary observations from becoming lasting obstacles in the saved map. Preserve the map of stable walls and structures; a previously blocked area can become traversable again after the object leaves.
B. Avoid moving or temporary obstacles while driving. The saved-map policy for temporary objects can be defined later.
C. Keep moving or temporary objects out of the long-term map. Moving-obstacle avoidance while driving is not part of this added request.
D. The expected behavior is not yet defined; discuss it with me.
X. Other (please specify)

[Answer]:A
