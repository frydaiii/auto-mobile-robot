# Long-Term 2D Mapping Intent

## Problem Statement

Build software for the robot described in the README so it can perform long-term 2D mapping. The current baseline includes a manual mapping simulation; the owner needs a repeatable path from that simulation to useful mapping on the listed physical robot. This is a personal or learning prototype. [desc] [Q1] [Q3]

The desired outcome is a robot that autonomously explores unknown indoor space, avoids obstacles including moving or temporary objects, and builds and extends the same map over extended sessions and across days and restarts. Saving an output map alone does not satisfy the confirmed need to resume and extend it. [Q2] [Q9] [Q11]

The long-term map must preserve stable walls and structures while preventing observations of moving or temporary objects from becoming lasting obstacles in the saved map. A previously blocked area must be able to become traversable again after the object leaves. Dynamic-obstacle handling includes both avoidance during motion and keeping temporary objects out of the persistent map. [Q11]

The owner will pick up the robot for manual charging and place it back on the floor, potentially at a different position or heading in an already mapped area. The robot must automatically find its position without an operator-supplied starting pose, wait until that position is sufficiently reliable before moving, and then resume mapping. [Q5] [Q9] [Q10]

## Target Customer

The project owner is the beneficiary, operator, maintainer, and final decision-maker. The benefit is repeatable autonomous mapping using the listed robot, with continuity across restarts and manual charging interruptions, avoidance of moving obstacles, and a saved map that is not permanently obstructed by temporary objects. [Q3] [Q7] [Q2] [Q9] [Q10] [Q11]

## Success Metrics

The following are acceptance targets, not completed measurements or demonstrated hardware capabilities. Physical validation is pending because hardware is not assembled or available. [Q4] [Q6]

| Outcome | Initial acceptance target | Source |
| --- | --- | --- |
| Intended environment | Indoor home or laboratory up to 100 square metres | [Q4] |
| Extended mapping session | A two-hour mapping session | [Q4] |
| Persistence and continuity | Complete three save/restart/resume cycles while continuing to extend the same map | [Q2] [Q4] |
| Map consistency | Overlapping fixed wall edges within 0.15 m | [Q4] |
| Autonomous mapping | Explore unknown indoor space, avoid obstacles including moving or temporary objects, and build and extend the map | [Q9] [Q11] |
| Long-term map with dynamic obstacles | Moving or temporary objects do not become lasting obstacles in the saved map; stable walls and structures are preserved, and areas can become traversable again after temporary obstacles leave | [Q11] |
| Recovery after carrying | After manual charging and replacement at a different position or heading in an already mapped area, find the pose automatically without an operator-supplied starting pose; resume mapping only after the pose is sufficiently reliable | [Q5] [Q9] [Q10] |
| Deliverable evidence | Working simulation, software for the listed hardware, and reproducible commissioning steps; physical validation explicitly pending | [Q6] |

## Initiative Trigger

The owner is developing a personal or learning prototype and needs a repeatable path from the existing simulation to useful mapping on the listed robot. That need motivates this software work. [Q3]

## Initial Scope Signal

**Workflow-selected scope:** `mvp`. [scope]

### Confirmed Product Boundary

- Build on the README baseline: ESP32-S3, a laptop, two encoder motors, 65 mm wheels, MKE-M18 motor driver, LDROBOT LD14, MPU6050, and the existing mapping simulation. These are the confirmed baseline, not a claim of completed physical qualification. [Q1]
- Include autonomous exploration, obstacle avoidance including moving or temporary objects, building and extending a 2D map, saving and reloading mapping progress across days and restarts, and resumption after manual charging and automatic relocalization. [Q2] [Q5] [Q9] [Q10] [Q11]
- Keep moving or temporary observations from becoming lasting obstacles in the saved map, preserve stable walls and structures, and allow previously blocked areas to become traversable again when temporary obstacles leave. [Q11]
- Include working simulation, hardware software, and commissioning instructions, with physical tests and qualification explicitly pending until hardware is available. [Q6]
- Leave automatic charging docks out of this version; charging is manual. [Q9]
- Use the initial indoor environment and numerical acceptance targets above. Larger environments can follow later; handling moving or temporary obstacles is included in this version, revising the earlier deferral of changing environments for that behavior. [Q4] [Q11]

## Assumptions & Open Questions

None.
