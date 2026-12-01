# Long-Term 2D Mapping Scope

## Purpose and Decision Basis

Deliver a personal or learning robot that autonomously explores indoor space and maintains a useful 2D map across sessions, restarts, and manual charging interruptions. It must avoid moving or temporary obstacles and prevent their observations from becoming lasting obstacles in the saved map while preserving stable structure. The owner is the operator, maintainer, and final decision-maker. These are required outcomes, not capabilities already demonstrated.

This scope carries forward the [approved intent statement](../intent-capture/intent-statement.md), the [feasibility assessment](../feasibility/feasibility-assessment.md), and the [constraint register](../feasibility/constraint-register.md). Release boundaries and early demonstration priority use the [scope answers](scope-definition-questions.md), whose consolidated summary the owner confirmed as `Looks correct`. The [intent backlog](intent-backlog.md) groups the work into candidate capabilities; implementation Units and a delivery schedule remain to be defined later.

## Minimum Viable Release

Every item below is a Must Have. The minimum release includes the combined outcome; an early demonstration of one capability does not complete the release.

| ID | Required outcome | Release boundary and observable result | Source |
| --- | --- | --- | --- |
| SC-01 | Autonomous exploration | Explore unknown indoor space and build or extend its map without requiring the operator to drive the exploration. When no further exploration is currently available, save progress, stop, and report that state; wait for the operator to start or resume another session. | Intent: autonomous mapping; scope Q2 |
| SC-02 | Mapping continuity | Save, reload, and continue extending the same map across days and restarts. A saved map image alone does not establish that mapping can continue. | Intent: persistence and continuity |
| SC-03 | Obstacle avoidance | Avoid sensor-visible people and opaque moving or short-lived obstacles while mapping in the agreed operating conditions. | Intent: dynamic obstacles; constraints C-04–C-06 |
| SC-04 | Useful persistent map in dynamic scenes | Prevent passing people and short-lived obstacles from leaving lasting obstacles in the saved map; preserve fixed walls and structures. Cleared space can become traversable again after an obstacle leaves and the robot observes it again. Avoidance during motion and saved-map cleanliness are separate obligations. | Intent: long-term map; C-06; scope Q4 |
| SC-05 | Recovery after manual charging | After the operator pauses or stops before lifting, manually charges, and replaces the robot at a different position or heading in a distinctive already mapped area, automatically find its position without an operator-supplied starting pose and resume mapping. Wait for a sufficiently reliable position before moving. After bounded ambiguous attempts, stay stopped, preserve the map, and report failure. | Intent: recovery; C-07–C-09; scope Q3 |
| SC-06 | Operator control and visibility | Use existing command-line tools and map visualization to operate and inspect the robot, including starting or resuming a session, pausing or stopping before carrying, and recognizing exploration completion or failed recovery. A new dedicated interface is deferred. | Scope Q1–Q3; C-08 |
| SC-07 | Software for the confirmed robot arrangement | Target the README robot baseline and confirmed laptop. All physical modules and sensors, including LD14, are handled through ESP32-S3 first; information reaches the off-robot laptop over WiFi. Direct attachment to the laptop cannot substitute for this required path. | Intent: hardware baseline; C-01–C-03 |
| SC-08 | Reproducible software delivery and honest evidence | Deliver working simulation, software for the listed hardware, and reproducible commissioning instructions. Show integrated mapping, continuity, dynamic-obstacle handling, and recovery within the software evidence boundary. Carry unresolved wireless, stopping, hardware, and lifecycle validation conditions into commissioning; distinguish simulation results, software readiness, and physical qualification. | Intent: deliverable evidence; C-10; feasibility conditions V-01–V-05 |

## Operating Constraints

- **Environment:** an indoor home or laboratory up to 100 square metres. Initial physical demonstrations are supervised on a flat, single-level floor with sensor-visible people and opaque obstacles. This does not establish operation outside those conditions. [Intent success metrics; C-04–C-05]
- **Dynamic scenes:** passing people and short-lived obstacles that leave, with opportunities to revisit cleared space. Handling furniture or boxes parked for hours or days is deferred. [C-06]
- **Recovery area:** distinctive, already mapped structure must be visible. Successful cases require no operator-supplied pose; unresolved ambiguity must not authorize motion or corrupt the map. [C-07–C-08]
- **Robot baseline:** ESP32-S3, two encoder motors, 65 mm wheels, MKE-M18 motor driver, LDROBOT LD14, MPU6050, and the existing simulation. Physical qualification is pending. [Intent; C-01]
- **Computer and connectivity:** the confirmed Ubuntu 26.04 x86-64 laptop with AMD Ryzen 7 8745HS and approximately 22 GiB RAM, retaining the existing ROS 2 Lyrical and Gazebo Jetty platform baseline. The external laptop receives information through the required ESP32-S3/WiFi arrangement. Specifications are not proof of capacity or wireless performance. [C-02–C-03]
- **Charging procedure:** the operator pauses or stops before lifting and charges manually. Automatic recovery afterward remains required. [C-09; scope Q3]
- **Delivery constraints:** no hard deadline, paid-service requirement, additional stakeholder, or additional reporting cadence has been identified. Detailed estimates require the later code assessment and work breakdown. [C-11; intent stakeholder answers]
- **Decision boundary:** preserve the approved targets; defer implementation choices and measurement procedures to later requirements, design, and verification work. [C-12]

## Acceptance Targets and Delivery Boundary

These targets are carried from the approved intent. None is a completed measurement, and no new numerical tolerance is introduced here.

| Outcome | Retained target or required evidence |
| --- | --- |
| Environment size | Indoor home or laboratory up to 100 square metres |
| Extended-session operation | Support a two-hour mapping session |
| Continuity | Three save/restart/resume cycles while continuing to extend the same map |
| Map consistency | Overlapping fixed wall edges within 0.15 m |
| Dynamic scenes | Demonstrate avoidance and saved-map cleanliness separately, including cleared space becoming usable again and stable structure remaining |
| Carrying recovery | Demonstrate automatic recovery after replacement at a different mapped position or heading, plus the stopped-and-report outcome when recovery stays ambiguous |
| Operator session completion | Save progress, stop, and report when no further exploration is currently available |
| Delivery evidence | Working simulation, hardware software, and reproducible commissioning steps; explicitly pending physical validation until hardware is available |

The two-hour target remains an endurance obligation. It does not require the robot to keep driving or continuously revisiting after exploration is complete; scope Q2 requires it to save and stop in that case. The later verification work must account for both outcomes without lowering either.

The feasibility assessment is conditional. Simulation success cannot close physical sensor, motor, power, mechanical, wireless, or stopping qualification. Software delivery may be completed under the confirmed simulation-first boundary while those physical checks remain explicitly pending; physical readiness must not be claimed on that basis alone.

## Out of Scope for This Release

| Exclusion | Boundary and basis |
| --- | --- |
| New dedicated operator interface | Existing tools suffice; dedicated interface can follow later. Scope Q1 |
| Continuous patrol or map maintenance after exploration completes | Save and stop instead; the operator starts or resumes another session. Scope Q2 |
| Automatic pickup detection during active motion | Operator pauses or stops before lifting. Automatic recovery after replacement stays included. Scope Q3 |
| Automatic charging dock | Charging is manual. Intent; C-09 |
| Long-parked furniture or boxes | Adapting to objects stationary for hours or days can follow later. C-06 |
| Excluded physical hazards | Stairs or drop-offs, transparent obstacles, and objects entirely outside sensor coverage are excluded from the first physical demonstration. C-05 |
| Expanded operating envelope | Larger environments and physical operation beyond the confirmed supervised indoor conditions are not release commitments. Intent; C-04 |

Autonomous movement needed to explore is included. This scope makes no separate commitment to a general destination-navigation product, cloud service, or additional interface.

## Priority and Dependencies

The owner's early demonstration priority is **avoiding short-lived obstacles while keeping lasting traces out of the saved map**. Both SC-03 and SC-04 must be shown; clearing a temporary navigation obstruction alone does not satisfy saved-map cleanliness. [Scope Q4]

An integrated exploration and map-saving baseline is a prerequisite for a meaningful dynamic-scene demonstration. Build only the supporting capability needed to exercise that outcome early, then complete cross-session continuity, recovery, the required hardware software path, and integrated evidence. This is a product-level dependency assessment, not an approved implementation sequence or estimate. None of the Must Haves is traded away by the early emphasis.

## Value Stream Map

| Operator journey | Robot outcome | Value delivered | Scope coverage |
| --- | --- | --- | --- |
| Start a mapping session through existing tools | Explore reachable unknown space | Obtain a useful map without manual driving | SC-01, SC-06 |
| People or temporary obstacles enter and leave | Avoid them; preserve stable structure and recover cleared space | Keep motion useful and the saved map free of lasting temporary obstructions | SC-03, SC-04 |
| Pause, stop, or reach exploration completion | Save progress and show the session state | Retain work and know when further exploration is unavailable | SC-01, SC-02, SC-06 |
| Restart or resume another session | Reload and extend the same map | Accumulate mapping value across interruptions and days | SC-02 |
| Pause, carry for charging, and replace in a mapped area | Automatically relocalize before resuming, or stay stopped and report ambiguity | Resume without entering a starting pose; preserve the map when recovery fails | SC-05, SC-06 |
| Commission the listed robot when available | Use the required physical data path and documented checks | Move from reproducible software evidence toward separately qualified physical operation | SC-07, SC-08 |

## Risks and Follow-Up Work

The [feasibility RAID log](../feasibility/raid-log.md) remains applicable. The unresolved assumptions about usable WiFi, combined ESP32-S3 resources and stopping, and representative distinctive recovery scenes remain assumptions awaiting evidence. They are not confirmed capabilities.

Later work must establish measurable dynamic-scene and recovery criteria, saving and failure behavior, stale or missing data handling, bounded recovery attempts, platform lifecycle reliability, and the combined validation approach. It must retain the approved targets and physical evidence boundary. Existing-code assessment precedes a responsible implementation estimate. A failed feasibility condition must be surfaced to the owner rather than silently replacing the required data path or reducing the outcome.

## Assumptions & Open Questions

No unanswered owner decision remains from this stage. Feasibility assumptions and unverified conditions remain as recorded above and in the constraint register; no new assumption expands the release. Detailed design and measurement procedures are intentionally deferred.
