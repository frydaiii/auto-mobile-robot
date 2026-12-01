# Scope Definition Questions

## Confirmed Inputs

These questions use the [approved intent](../intent-capture/intent-statement.md), [feasibility assessment](../feasibility/feasibility-assessment.md), [constraint register](../feasibility/constraint-register.md), and [RAID log](../feasibility/raid-log.md). Earlier answers in the [intent questions](../intent-capture/intent-capture-questions.md) and [feasibility questions](../feasibility/feasibility-questions.md) remain in effect.

The first release already requires autonomous exploration, a reusable map across sessions, avoidance of moving obstacles, preventing lasting traces of short-lived obstacles in the saved map, and automatic relocalization after manual charging without an operator-supplied pose. It must use the confirmed ESP32-S3/WiFi path to the external laptop. Software and simulation evidence are required; physical qualification remains pending until hardware is available.

Automatic docking, handling furniture parked for hours or days, and the excluded physical hazards remain outside the agreed initial boundary. No hard deadline or paid-service requirement is imposed. Measurement procedures and implementation choices are deferred; these questions concern product outcomes and release boundaries.

## Q1. [Robot operator] Dedicated operator interface

Does the first release need a new operator interface, or is operating and inspecting the robot through the existing development tools sufficient? This determines whether a new interface belongs in the release, without choosing its technology or layout now.

A. Existing command-line tools and map visualization are sufficient; a new dedicated operator interface can follow later.
B. A dedicated operator interface is required in the first release; describe the actions and information it must provide.
C. This interface requirement is not yet defined; discuss it with me.
X. Other (please specify)

[Answer]:A

## Q2. [Robot operator] Behavior after the reachable area is mapped

When the robot has explored the currently reachable area, what should it do during the rest of a mapping session? Saving, resuming, extending the map across sessions, and handling dynamic obstacles remain required in every choice.

A. Save progress and stop, reporting that no further exploration is currently available; wait for me to start or resume another session.
B. Continue revisiting the mapped area and maintaining the long-term map until I pause or stop the session, or a condition requires it to stop.
C. The desired completion behavior is not yet defined; discuss it with me.
X. Other (please specify)

[Answer]:A

## Q3. [Robot operator] Beginning a manual charging interruption

Automatic relocalization after charging is already required. For this first version, can the operator stop or pause the robot before carrying it, or must the robot also recognize being picked up while it is actively moving? This settles whether automatic pickup detection is an additional required outcome, without choosing how to detect it.

A. I will stop or pause the robot before lifting it. Detecting a pickup during active movement can follow later; automatic relocalization and resumption after placement in a mapped area remain required.
B. The robot must also recognize being picked up during active movement and stop itself; this is required in the first release in addition to the approved automatic recovery afterward.
C. This operator procedure and pickup-detection boundary are not yet defined; discuss them with me.
X. Other (please specify)

[Answer]:A

## Q4. [Product owner] Priority for early progress demonstrations

All approved core outcomes remain required for the completed release. Which result matters most to demonstrate early? Necessary prerequisites still apply; choosing an early priority does not permit dropping the other outcomes.

A. A useful autonomous map that can be saved and continued across sessions.
B. Avoiding short-lived obstacles while keeping lasting traces of them out of the saved map.
C. Finding its position automatically and resuming after being carried for manual charging.
D. No preference; choose an order that respects dependencies and addresses the major feasibility risks early.
X. Other (please specify)

[Answer]:B

## Consolidated Summary Confirmation

- Q1: Use existing command-line tools and map visualization for this release; a new dedicated operator interface can follow later.
- Q2: When no further exploration is currently available, save progress, stop, and report that state. Wait for the operator to start or resume another session; continuous revisiting after completion is not required.
- Q3: The operator will stop or pause before lifting the robot for manual charging. Automatic pickup detection during active movement can follow later. Automatic relocalization without an operator-supplied pose and resumption after placement in a suitable mapped area remain required.
- Q4: Prioritize an early demonstration of avoiding short-lived obstacles while preventing lasting traces in the saved map, subject to necessary prerequisites. All other approved core outcomes remain required for the completed release.
- Retain the approved autonomous exploration, map persistence and extension across sessions, automatic recovery after carrying, ESP32-S3/WiFi arrangement, operating boundaries, and acceptance targets. Deliver software, working simulation, and commissioning instructions; physical qualification remains pending until hardware is available. No new deadline, measurement procedure, or implementation choice is introduced here.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
