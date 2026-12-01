# Constraint Register

## Basis

This register implements the boundaries in the [approved intent statement](../intent-capture/intent-statement.md) and [confirmed feasibility answers](feasibility-questions.md). It accompanies the [feasibility assessment](feasibility-assessment.md). Confirmed constraints are distinguished from unresolved validation conditions; an unknown is not recorded as a satisfied constraint.

## Confirmed Constraints

| ID | Category | Constraint | Source | Consequence |
| --- | --- | --- | --- | --- |
| C-01 | Hardware | Use the README robot baseline, including ESP32-S3 and LD14 | Intent; intent Q1 | Scope and design must account for the actual listed parts; physical qualification remains pending |
| C-02 | Computing | The current Ubuntu 26.04 x86-64 laptop with Ryzen 7 8745HS and approximately 22 GiB RAM is the initial target; retain the existing platform baseline | Feasibility Q1 | Establish compatibility and workload evidence on this target; specifications are not minimum requirements or measured capacity |
| C-03 | Integration | The laptop stays off the robot; every module and sensor is handled through ESP32-S3 first and its information is sent over WiFi | Feasibility Q2 | Direct laptop sensor attachment cannot stand in for the required runtime path |
| C-04 | Environment | Initial physical demonstrations are supervised, on a flat single-level indoor floor, with sensor-visible people and opaque obstacles | Feasibility Q3 | Demonstration claims must name these operating conditions |
| C-05 | Environment exclusions | The first physical demonstration excludes stairs or drop-offs, transparent obstacles, and objects entirely outside sensor coverage | Feasibility Q3 | Do not imply coverage of these hazards |
| C-06 | Dynamic-scene boundary | Initially cover passing people and short-lived obstacles that leave, with revisits to observe cleared space; long-parked furniture or boxes can follow later | Feasibility Q4 | Preserve both avoidance and persistent-map cleanliness within the initial cases |
| C-07 | Relocalization | Successful recovery requires no operator-supplied pose and occurs in mapped areas with enough distinctive visible structure | Intent; feasibility Q5 | Carrying and replacement must be represented in the eventual recovery demonstration |
| C-08 | Failed recovery | After bounded ambiguous recovery attempts, remain stopped, preserve the map, and report failure | Feasibility Q5 | A guessed pose cannot authorize resumed motion |
| C-09 | Charging | Charging is manual; no automatic dock in this version | Intent Q9 | Preserve relocalization after manual charging without adding docking work |
| C-10 | Delivery evidence | Deliver working simulation, hardware software, and commissioning steps while physical validation remains pending until hardware is available | Intent Q6 | Software completion and physical qualification must be reported separately |
| C-11 | Ownership and obligations | Owner operates, maintains, and decides; no additional constraints or obligations, hard deadline, or paid-service requirement are identified | Intent Q7–Q8; feasibility Q6 | Do not invent teams, accounts, reporting cadence, fixed dates, or external integrations |
| C-12 | Discussion boundary | Preserve approved targets while deferring measurement procedures and implementation details | Owner clarification; confirmed feasibility summary | This assessment adds no numerical tolerance, protocol, or implementation decision |

## Conditions Awaiting Evidence

| ID | Condition | Present status | Evidence responsibility |
| --- | --- | --- | --- |
| V-01 | All required sensors can be acquired through the actual ESP32-S3 board while motor control and local stopping remain dependable | Unverified | Software integration work and later hardware commissioning, coordinated by the owner |
| V-02 | The selected WiFi path remains usable under the combined workload and rejects stale or missing data appropriately | Unverified | Integration validation on the target laptop and eventual physical setup |
| V-03 | Mapping continuity, dynamic-scene handling, and recovery after carrying work together | Unverified | End-to-end simulation and subsequent physical validation |
| V-04 | Motors, power, protection, sensor interfaces, and mechanics meet their operating needs | Qualification pending in README | Owner's hardware commissioning |
| V-05 | Dependency versions and clean startup/shutdown support repeatable sessions | Prior issues recorded; current expanded stack unverified | Later build and system validation |

## Existing Documentation Alignment

[README](../../../../../../../README.md) now records the confirmed target laptop and external WiFi arrangement. Its broader hardware roadmap includes future docking work; that does not expand the current intent's no-dock boundary. The [existing validation record](../../../../../../../ros2_ws/VALIDATION.md) is historical evidence, not proof that the new conditions are satisfied.

## Assumptions & Open Questions

No additional constraint is inferred from silence. Wireless conditions, actual board resources, physical qualification, dependency compatibility, and combined-workload performance remain unverified conditions as listed above. The detailed technical choices belong to later stages.
