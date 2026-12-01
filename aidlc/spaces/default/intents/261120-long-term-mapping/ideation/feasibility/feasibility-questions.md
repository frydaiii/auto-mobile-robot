# Feasibility and Constraints Questions

## Prior Context

The approved [intent statement](../intent-capture/intent-statement.md) and [intent answers](../intent-capture/intent-capture-questions.md) already establish autonomous exploration, dynamic-obstacle avoidance, protection of the persistent map from temporary obstacles, automatic relocalization without an operator-supplied starting pose after manual charging, and the README hardware baseline. Hardware is not yet available. Those decisions are not being asked again.

The existing targets remain an indoor home or laboratory up to 100 square metres, a two-hour mapping session, three save/restart/resume cycles, and fixed-wall alignment within 0.15 m. Software readiness and simulation evidence do not establish physical endurance or hardware qualification.

## Q1. [Developer] Target computer and supported platform

This development machine reports Ubuntu 26.04, an AMD Ryzen 7 8745HS processor, and approximately 22 GiB of RAM. The README simulation targets Ubuntu 26.04 x86-64, ROS 2 Lyrical, and Gazebo Jetty. Which computer must the delivered software support? This determines whether the observed resources and existing setup are representative; they are not a measured performance guarantee.

A. This machine is the initial target laptop; retain the existing README platform baseline.
B. A different computer or platform must be supported; specify its operating system, processor, RAM, and any fixed platform requirements.
C. The target computer is not yet defined; assess against the existing development machine and explicitly record target-device validation as pending.
X. Other (please specify)

[Answer]:A. This machine is the target machine, pls also update README

## Q2. [Hardware integrator] Laptop placement and physical connectivity

The laptop and ESP32-S3 are already the chosen compute baseline. How will they remain connected while the robot explores? A laptop mounted on this small chassis requires payload and stability qualification; an external laptop requires a suitable data connection to the robot and LiDAR.

A. The laptop will ride on the robot, with wired connections to the ESP32-S3 and LD14; payload, power, mounting, and stability still require physical qualification.
B. The laptop will remain off the robot and communicate wirelessly; describe the intended connection, including how LD14 data reaches the laptop.
C. Placement and connectivity are not yet defined; keep this as an unresolved hardware integration dependency while developing the simulation.
X. Other (please specify)

[Answer]:B. It will communicate through wifi connection. Every module/sensor will be handle by esp32 s3 first, then esp32 will send information to laptop for further processing

## Q3. [Robot operator] Initial physical operating environment

The first version already targets an indoor home or laboratory. Which conditions must its obstacle-avoidance outcome cover? The limits below distinguish what can be demonstrated with the listed sensors from additional conditions that need explicit assessment.

A. Supervised testing on a flat single-level floor, with people and opaque obstacles visible to the sensors; exclude stairs or drop-offs, transparent obstacles, and objects entirely outside sensor coverage from the first physical demonstration.
B. Those excluded conditions also occur in the required environment; describe which ones must be handled in this version.
C. The detailed operating conditions are not yet defined; record the listed hazards as unresolved before physical autonomous operation.
X. Other (please specify)

[Answer]:A

## Q4. [Robot operator] Temporary objects that remain stationary

You already require dynamic-obstacle avoidance and keeping temporary objects out of the long-term map. Should the initial demonstration also cover furniture or boxes that remain stationary for a long time before being moved? This differs from observing a person pass through and then seeing the cleared space again.

A. Initially demonstrate people walking through and short-lived obstacles that leave; the robot can revisit and observe the cleared space. Handling furniture or boxes parked for hours or days can follow later.
B. Also handle furniture or boxes that remain for hours or days and are later moved; describe the representative case the first version must demonstrate.
C. The duration and representative cases are not yet defined; discuss them with me.
X. Other (please specify)

[Answer]:A

## Q5. [Robot operator] Ambiguous relocalization cases

Automatic relocalization without a supplied starting pose remains required. What should the first demonstration assume about the placement area, and what should happen if several places look alike or too much of the scene is obscured? These choices set the feasibility boundary; neither permits resuming with an unreliable position.

A. Demonstrate automatic recovery in already mapped areas with enough distinctive visible structure. If the pose remains ambiguous after bounded automatic attempts, stay stopped, preserve the map, and report that recovery could not complete; require no operator-supplied starting pose in successful tests.
B. Automatic recovery must also succeed in repetitive or heavily obscured areas; describe the representative placement cases that must pass. Record the additional feasibility risk rather than assuming guaranteed recovery.
C. The placement cases and failed-recovery behavior are not yet defined; discuss them with me.
X. Other (please specify)

[Answer]:A

## Q6. [Project owner] External constraints and dependencies

Are there constraints beyond the approved hardware baseline and outcomes that change feasibility? If applicable, name a hard deadline, extra software or service budget, offline or privacy requirements for saved room maps, licensing restrictions, required external integrations, or other obligations and blockers.

A. No additional constraints, obligations, or blockers are identified at this point; no hard deadline or paid-service requirement is imposed.
B. There are additional constraints or dependencies; describe them and identify which are mandatory.
C. These constraints are not yet defined; record them as unknown rather than assuming there are none.
X. Other (please specify)

[Answer]:A

## Research Context

These sources inform the feasibility investigation; they do not establish that the robot already meets its goals or settle implementation choices.

- [SLAM Toolbox upstream documentation](https://github.com/SteveMacenski/slam_toolbox/blob/ros2/README.md) describes continuing a saved serialized mapping graph. Its existence does not demonstrate this project's long-term accuracy or dynamic-object filtering.
- [Nav2 global relocalization documentation](https://ros-navigation.github.io/mkdocs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/bt_plugins/actions/ReinitializeGlobalLocalization/) describes an existing recovery action for severe localization loss or the kidnapped-robot case. Availability is not a guarantee of success in arbitrary scenes.
- [Nav2 obstacle-layer documentation](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/costmap_2d/costmap_plugins/obstacle/) describes marking and clearing obstacles in the planning costmap. Inference for this assessment: that feature alone is not evidence that temporary objects are excluded from the saved mapping data. This reference is for Jazzy; compatibility with the target platform remains to be checked.

## Consolidated Summary Confirmation

- Target computer: the current Ubuntu 26.04 x86-64 laptop, AMD Ryzen 7 8745HS, approximately 22 GiB RAM; retain the existing README ROS 2 Lyrical and Gazebo Jetty platform baseline. The owner requested the README update. [Q1]
- Physical data path: the laptop stays off the robot; all modules and sensors are handled by the ESP32-S3 first, and it sends information over WiFi to the laptop for further processing. This includes the LD14; physical integration and wireless performance remain to be validated. [Q2]
- Initial physical demonstration: supervised operation on a flat, single-level floor with people and opaque obstacles visible to the sensors. Stairs or drop-offs, transparent obstacles, and objects entirely outside sensor coverage are excluded from this first demonstration. [Q3]
- Dynamic-obstacle examples: people walking through and short-lived obstacles that leave, with revisits to observe cleared space; furniture or boxes parked for hours or days can follow later. The approved outcome still includes avoidance and preventing temporary obstacles from leaving lasting traces in the saved map. [Q4] [intent-capture:Q11]
- Relocalization: automatically recover without an operator-supplied pose in mapped areas with enough distinctive visible structure. If bounded automatic attempts leave the pose ambiguous, remain stopped, preserve the map, and report that recovery could not complete. [Q5]
- External constraints: no additional constraints, obligations, or blockers are identified; no hard deadline or paid-service requirement is imposed. [Q6]
- Discussion boundary: focus now on outcomes and feasibility constraints; leave measurement procedures and implementation details for later. Previously approved targets remain recorded rather than reopened here. [owner clarification]

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
