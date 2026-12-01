# Feasibility Assessment

## Assessment

**Conditionally feasible for continued software development. Physical autonomous operation is not yet qualified.** The approved outcome is plausible, but the combined result has not been demonstrated: autonomous exploration, a persistent map that avoids lasting traces of temporary obstacles, and automatic recovery after manual charging. Substantial integration and validation remain. This is an assessment of feasibility, not a claim that the robot works.

Proceed to Scope Definition with these outcomes intact and the conditions below made visible. Simulation and software work can proceed under the owner's confirmed delivery boundary while hardware validation remains pending. Numerical targets remain in the approved intent; their measurement procedures and implementation details are deferred as requested.

## Inputs and Confirmed Boundaries

- [Approved intent statement](../intent-capture/intent-statement.md): required outcomes, README hardware baseline, prior targets, and pending physical validation.
- [Confirmed feasibility answers](feasibility-questions.md): target computer, external-laptop arrangement, operating conditions, temporary-object examples, recovery limits, and external constraints. The consolidated summary is confirmed as `Looks correct`.
- [README](../../../../../../../README.md): the target laptop and selected sensor path have been updated following the owner's request.
- [Existing simulation execution evidence](../../../../../../../ros2_ws/VALIDATION.md): historical software results and unresolved checks. No simulation or hardware tests were rerun for this assessment.

| Subject | Confirmed boundary | Source |
| --- | --- | --- |
| Target laptop | Current Ubuntu 26.04 x86-64 machine, AMD Ryzen 7 8745HS, approximately 22 GiB RAM; retain the existing ROS 2 Lyrical and Gazebo Jetty baseline | Feasibility Q1 |
| Physical data path | Every module and sensor is handled by ESP32-S3 first, including LD14; information reaches the off-robot laptop over WiFi | Feasibility Q2 |
| Initial operation | Supervised, flat, single-level indoor floor; people and opaque obstacles visible to the sensors | Feasibility Q3 |
| Initial exclusions | Stairs or drop-offs, transparent obstacles, and objects entirely outside sensor coverage in the first physical demonstration | Feasibility Q3 |
| Dynamic scenes | People walking through and short-lived obstacles; the robot can revisit cleared space. Furniture or boxes parked for hours or days can follow later | Feasibility Q4 |
| Recovery | Automatic relocalization in distinctive, already mapped areas without an operator-supplied pose; remain stopped and report failure if bounded attempts remain ambiguous | Feasibility Q5 |
| External constraints | No additional obligations or blockers identified; no hard deadline or paid-service requirement imposed | Feasibility Q6 |

## Technical Viability and Evidence Limits

### Target Computing Platform

The target machine and software baseline are confirmed rather than speculative deployment options. The existing validation record provides prior evidence that the simulation stack can build and exchange sensor and map data. That record does not establish the expanded mapping outcome, current performance under the full workload, or physical endurance. Laptop specifications alone do not prove those results.

### All-Sensor Acquisition and WiFi Delivery

Espressif documents both UART and WiFi support for ESP32-S3. LDROBOT's ROS 2 package includes an LD14 example using a host serial connection. These are relevant capabilities and references, not a ready-made implementation of the owner's all-sensors-through-ESP32 WiFi arrangement. [Espressif UART](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/uart.html), [Espressif WiFi](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/wifi-driver/index.html), [LDROBOT driver](https://github.com/ldrobotSensorTeam/ldlidar_ros2).

**Assessment inference:** the chosen arrangement is plausible but has high integration risk. Actual board interfaces, LD14 acquisition, concurrent sensor handling, timely wireless delivery, and stopping independently of laptop availability remain unproven. The direct host-serial driver must not be counted as evidence that the selected wireless path works. This assessment does not select a transport protocol or firmware implementation.

### Persistence and Continued Mapping

SLAM Toolbox documents saving and reloading mapping state for continued mapping. It separately describes experimental lifelong behavior. That supports investigating map continuity, but does not establish this robot's durability, long-run resource use, or temporary-object rejection. [SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox).

**Assessment inference:** persistence has a credible existing foundation. A saved occupancy image alone is insufficient evidence of resumed mapping; the required outcome must be demonstrated across interrupted sessions without losing the previously accepted map.

### Dynamic Obstacles and the Persistent Map

Nav2 documents obstacle marking and clearing in a planning costmap. That is evidence of an obstacle-management capability, not proof that a saved mapping representation rejects temporary objects. [Nav2 obstacle layer](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/costmap_2d/costmap_plugins/obstacle/).

**Assessment inference:** avoiding an obstacle during motion and preventing a lasting trace in the saved map are separate validation obligations. This is a high-risk part of the outcome. The initial passing-person and short-lived-obstacle cases are narrower than adapting to furniture parked for days. This requirement remains in scope; it is not satisfied merely by naming a mapping tool or clearing a planning obstacle.

### Recovery After Carrying

Nav2 documents a global relocalization action for severe localization loss or the kidnapped-robot case. This establishes a candidate capability, not success in arbitrary rooms or proof of integration with continued mapping. [Nav2 global relocalization](https://ros-navigation.github.io/mkdocs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/bt_plugins/actions/ReinitializeGlobalLocalization/).

**Assessment inference:** recovery is plausible within the confirmed distinctive, mapped-area cases. False confidence remains a major risk. The confirmed stopped-and-report behavior handles cases where recovery cannot establish a reliable position; successful demonstration cases still require automatic recovery without an operator-supplied pose.

### Physical Readiness and Existing Software Issues

The hardware is not assembled or available under the approved intent answers. The README also records unresolved motor, power, interface, and mechanical qualification. These prevent a claim of physical deployment readiness; they do not prevent the confirmed simulation-first software delivery.

The existing validation document records shutdown failures and incomplete long-duration and map-quality checks. Those are historical findings to recheck in later validation, not failures reproduced during this assessment. Third-party version compatibility and the full expanded workload remain to be verified on the confirmed target.

## Delivery, Cost, and Organisational Feasibility

The owner is the operator, maintainer, and final decision-maker. No additional organisational, regulatory, external-system, account, or paid-service requirement has been identified. This records the owner's answers and is not an independent compliance certification. No AWS account is required by the confirmed work.

No hard deadline has been imposed. A responsible implementation estimate depends on the existing-code assessment and the eventual work breakdown; this document does not invent a delivery date or cost. Hardware procurement and qualification remain dependencies for physical evidence.

## Conditions for Proceeding

- Preserve the approved outcomes and the confirmed feasibility boundaries in Scope Definition.
- Carry the ESP32-S3/WiFi path as an explicit requirement with integration evidence pending.
- Keep temporary-obstacle avoidance, persistent-map cleanliness, and recovery after carrying as separate outcomes to demonstrate.
- Retain the confirmed stopped state for unresolved localization; do not substitute a supplied starting pose for successful automatic-recovery cases.
- Distinguish simulation evidence, software readiness, and later physical qualification in delivery claims.
- Resolve detailed interfaces and verification procedures in the later design and test-planning work; no new tolerances are imposed here.

The corresponding [constraint register](constraint-register.md) and [RAID log](raid-log.md) record the constraints and outstanding risks, assumptions, issues, and dependencies.

## Assumptions & Open Questions

- **Assessment assumption:** the future physical setup can provide a usable WiFi connection to the confirmed target laptop. Network coverage and conditions have not been measured; feasibility Q2 confirms the arrangement, not its performance.
- **Unverified feasibility assumptions:** the assembled listed hardware can acquire all required data and stop as required while running the combined workload. These require evidence, not another assertion by the owner.
- No unanswered owner question is carried from this stage. The items above are validation dependencies and do not silently change the product boundary.
