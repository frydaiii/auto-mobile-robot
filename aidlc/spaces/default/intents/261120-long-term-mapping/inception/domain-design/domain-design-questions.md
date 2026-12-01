# Long-Term 2D Mapping Domain Design Questions

The [approved requirements](../requirements-analysis/requirements.md) and [user stories](../user-stories/stories.md) describe distinct session, mapping, recovery, and motion responsibilities. The [existing architecture](../../../../codekb/auto-mobile-robot/architecture.md) and [component inventory](../../../../codekb/auto-mobile-robot/component-inventory.md) document the manual simulation and its motion gate.

Both options below preserve one explicitly selected map per session, distinct checks for live avoidance and saved-map cleanliness, the ESP32-S3 and WiFi path, and local stopping on physical command loss. Both keep session and fault information available through existing tools. These choices set logical responsibilities. Algorithms, transport, storage format, and deployment grouping remain design work.

## Q1. [Project owner] Who should own session transitions?

A. Use one session coordinator for start, pause, stop, charging recovery, completion, and explicit resume after a fault. Localization reports pose validity and the motion gate independently blocks unsafe commands. This gives the operator one session status and a single place to test transition rules.
B. Split ownership between a mapping session coordinator and a separate recovery controller. The recovery controller owns the recovery attempt and hands the outcome back to the session coordinator. This makes recovery easier to exercise independently and adds an explicit handoff to test.
X. Other (please specify)

[Answer]:B

## Q2. [Project owner] Who should own saved map versions?

A. Give a dedicated map store ownership of named maps and committed versions. The mapping component owns the live map and supplies the state needed to resume. This makes it possible to test interrupted writes and recovery independently of live mapping.
B. Give the mapping component ownership of both live and saved map state. It is responsible for isolating names and preserving the last valid version. This keeps live and saved state within one component and couples persistence tests to its lifecycle.
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- The session coordinator owns the operator-visible session and its transitions. A separate recovery controller owns each bounded relocalization attempt and returns its outcome to the coordinator. The motion gate independently checks whether movement is allowed.
- A dedicated map store owns map names and committed versions. The mapping component owns the live map and supplies the state needed to resume. The store preserves the previous valid version if a save is interrupted.
- Preserve the separate behaviors for temporary-obstacle avoidance and saved-map cleanliness, the required ESP32-S3 and WiFi path, and local stopping on physical command loss. Keep operating and inspecting the robot through the existing tools.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
