# Web Control UI Intent

## Problem Statement

Today, manually driving the robot or checking map progress requires separate terminal keyboard commands and desktop visualization windows. The operator needs a single web browser screen that replaces those separate tools for manual driving and map viewing during simulation and physical floor runs. [desc] [Q1] [Q2]

The web control UI addresses two core operational needs in one browser view: allowing the operator to drive and stop the robot whenever it is in manual mode (while blocking manual driving inputs outside manual mode), and showing the robot's current location on the already-discovered map when one exists or on the live growing map while a new map is being discovered. [desc] [Q3] [Q4]

## Target Customer

The solo project owner and developer is the sole beneficiary, robot operator, and decision-maker. They use the web UI from laptop or desktop browsers as well as phone or tablet browsers while running simulation tests or walking near the physical robot during floor runs, gaining convenient manual control and immediate visual clarity on map localization versus active map discovery. [Q2] [Q3] [Q6]

## Success Metrics

The outcomes below define measurable acceptance criteria for the first release of the web control UI. [Q4]

| Outcome | Measurable acceptance target | Source |
| --- | --- | --- |
| Unified browser operation | One web browser screen replaces separate terminal driving commands and desktop visualization windows, usable from laptop/desktop and phone/tablet browsers on the local network | [Q1] [Q2] [Q5] |
| Browser manual driving in manual mode | An operator can smoothly drive and stop the robot directly from a web browser whenever the robot is in manual mode, without opening a terminal keyboard controller | [desc] [Q4] |
| Known vs. discovering map and pose visibility | When a map already exists, the browser displays that saved/discovered map with the robot's current pose; otherwise, during discovery, it displays the live growing map with the robot's current pose | [desc] [Q3] [Q4] |
| Non-manual mode control interlock | Manual driving controls in the web UI are clearly disabled or blocked whenever the robot is not in manual mode so operator inputs cannot conflict with non-manual operation | [Q4] |

## Initiative Trigger

Three needs converged to motivate adding the web control UI at this point in the project: physical floor runs make terminal-only driving and desktop-only map viewing inconvenient during testing; the operator needs clear visual confirmation of whether the robot is localizing on an already-discovered map versus actively discovering a new map; and the project needs a unified browser operator interface foundation ahead of upcoming autonomous robot behaviors. [Q3]

## Initial Scope Signal

**Workflow-selected scope:** `feature` (workflow-selected). [scope]

### Confirmed Product Boundary

- Provide a web-based operator UI accessible from laptop/desktop and phone/tablet browsers on the local network to replace separate terminal keyboard control and desktop map visualization windows. [desc] [Q1] [Q2] [Q5]
- Allow manual driving and stopping of the robot from the browser when the robot is in manual mode, and clearly disable or block manual driving controls when the robot is not in manual mode. [desc] [Q4]
- Display the already-discovered map together with the robot's current location/pose when a map already exists, and otherwise display the live discovering map together with the robot's current location/pose. [desc] [Q3] [Q4]
- Leave point-and-click autonomous navigation targets, waypoint editing, and browser-based map editing or annotation out of this first version. [Q5]
- Leave user accounts/login, cloud hosting, and internet-exposed remote access outside the local network out of this first version. [Q5]
- Leave live camera video feeds, 3D scene rendering, and detailed hardware electrical or motor diagnostic charts out of this first version. [Q5]

## Assumptions & Open Questions

None.
