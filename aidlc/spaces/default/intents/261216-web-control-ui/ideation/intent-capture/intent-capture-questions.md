# Intent Capture & Framing — Clarifying Questions

## Sources

- [desc] Initial description: "i want add control UI for the robot. It should run as a web, and allow 2 things:\n- control the robot when in manual mode\n- show map and current location if the map already discovered, else show the dicovering map"
- [scope] Workflow-selected scope: `feature`.

## Q1. [Robot Operator] Core operational problem to solve

Today, manually driving the robot or checking map progress requires terminal keyboard commands and desktop visualization windows. What primary operational problem should this web control UI solve?

A. Replace separate terminal and desktop visualization windows with one browser screen for manual driving and map viewing
B. Give a nearby operator quick manual control and live location awareness while running the robot on the floor or in simulation
C. Allow monitoring and manual driving from another room over the network without sitting at the host computer
D. Not yet defined
X. Other (please specify)

[Answer]: A

## Q2. [Robot Operator] Primary users and viewing devices

Understanding who uses the web UI and on what kind of device clarifies the user pain without locking in implementation choices yet. Who is the target user and how will they typically access the web UI?

A. Solo builder/operator using a laptop or desktop browser while running simulation or hardware tests
B. Solo builder/operator using both laptop/desktop and phone/tablet browsers while walking near the physical robot
C. Multiple lab or household users viewing the robot's map position and taking manual control when needed
D. Not yet defined
X. Other (please specify)

[Answer]:B

## Q3. [Product Owner] Initiative trigger (why now)

Recording why this capability is needed at this point in the project keeps the scope aligned with current priorities. What triggered adding the web control UI now?

A. Physical floor runs make terminal-only driving and desktop-only map viewing inconvenient during testing
B. Need clear visual confirmation of whether the robot is localizing on an already-discovered map versus actively discovering a new map
C. Establish a unified browser operator interface ahead of upcoming autonomous robot behaviors
D. All of the above (floor-testing convenience, known-vs-discovering map visibility, and operator UI foundation)
E. Not applicable
X. Other (please specify)

[Answer]:D

## Q4. [Product Owner] Measurable success criteria

Ideation requires concrete, measurable outcomes so we can tell whether the first release solves the problem. Which outcomes define success for this web control UI? (select all that apply)

A. An operator can drive and stop the robot smoothly from a web browser whenever the robot is in manual mode, without opening a terminal keyboard controller
B. The browser displays the saved/discovered map with the robot's current pose when a map already exists, and displays the live growing map with current pose during discovery
C. Manual driving controls are clearly disabled or blocked when the robot is not in manual mode so operator inputs cannot conflict with non-manual operation
D. Responsive feedback suitable for safe indoor operation (sub-second map/location updates and immediate stop command when manual input stops)
E. Not yet defined
X. Other (please specify)

[Answer]:B and A and C

## Q5. [Product Owner] First-version product boundaries (what to leave out)

The workflow scope is already set to `feature`; this question defines what product capabilities should stay out of the first version of the web UI so delivery stays focused. Which capabilities should this first version leave out? (select all that apply)

A. Point-and-click autonomous navigation targets, waypoint editing, and browser-based map editing/annotation
B. User accounts/login, cloud hosting, and internet-exposed remote access outside the local network
C. Live camera video feeds, 3D scene rendering, and detailed hardware electrical/motor diagnostic charts
D. Mode switching or saved-map file management in the web UI (keep the first version strictly to manual driving when already in manual mode plus viewing the known or discovering map)
E. None
X. Other (please specify)

[Answer]: A and B and C

## Q6. [Product Owner] Stakeholders and decision authority

Recording real stakeholders and decision-makers prevents invented roles in downstream planning. Who are the stakeholders and who decides scope and priority for this work?

A. Solo project owner/developer is the sole stakeholder, operator, and decision-maker for scope, safety, and priority
B. Solo project owner/developer decides scope and priority; nearby household or lab occupants are secondary safety stakeholders during physical runs
C. Small project team where one lead decides scope/priority and testers or contributors influence usability decisions
D. Not identified
X. Other (please specify)

[Answer]:A

## Q7. [Product Owner] Communication and reporting cadence

Clarifies whether any external reporting or stakeholder update cadence is needed beyond this repository's workflow records. What communication or reporting requirements apply?

A. Workflow approval gates and repository documentation updates are sufficient (no separate reporting schedule)
B. Milestone demo notes after working increments are verified
C. Regular team check-ins or external stakeholder reviews
D. None
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- **Q1 (Core operational problem)**: Replace separate terminal and desktop visualization windows with one browser screen for manual driving and map viewing (`A`).
- **Q2 (Primary users and viewing devices)**: Solo builder/operator using both laptop/desktop and phone/tablet browsers while walking near the physical robot (`B`).
- **Q3 (Initiative trigger)**: All three triggers apply — floor-testing convenience over terminal/desktop-only tools, clear visual confirmation of localization on a known map vs. active map discovery, and establishing a unified browser operator interface foundation (`D`).
- **Q4 (Measurable success criteria)**: Smooth manual driving and stopping from a browser when in manual mode without opening a terminal controller (`A`); displaying the saved/discovered map with current pose when a map already exists and the live growing map with current pose during discovery (`B`); and clearly disabling or blocking manual driving controls when the robot is not in manual mode (`C`).
- **Q5 (First-version product boundaries — left out)**: Point-and-click autonomous navigation targets, waypoint editing, and browser-based map editing/annotation (`A`); user accounts/login, cloud hosting, and internet-exposed remote access outside the local network (`B`); and live camera video feeds, 3D scene rendering, and detailed hardware electrical/motor diagnostic charts (`C`).
- **Q6 (Stakeholders and decision authority)**: Solo project owner/developer is the sole stakeholder, operator, and decision-maker for scope, safety, and priority (`A`).
- **Q7 (Communication and reporting cadence)**: Workflow approval gates and repository documentation updates are sufficient, with no separate reporting schedule (`A`).

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
