# Long-Term 2D Mapping Story Plan

The [approved requirements](../requirements-analysis/requirements.md) describe one owner who operates and maintains the robot. The stories will cover starting and finishing a session, map continuity, temporary obstacles, charging recovery, fault handling, and commissioning. The early demonstration still prioritizes temporary-obstacle avoidance and saved-map cleanliness.

Each story will identify its actor, goal, and benefit, apply INVEST, and include independently testable Given/When/Then acceptance criteria. Stories that implement approved release requirements are Must Have. Delivery Planning will sequence them. The [requirements review](../requirements-analysis/reviews/review-01.md) records accepted risks for pose verification, stale commands and stopping time, and power-loss testing.

## Q1. [Product owner] How should the stories represent your roles?

A. Use one owner persona covering both operation and commissioning, with the role called out in the relevant stories.
B. Use two personas, robot operator and maintainer, to make their different workflows visible even though the same person currently performs both.
X. Other (please specify)

[Answer]:B

## Q2. [Product owner] How should the stories be grouped and sized?

A. Group by operator workflow. Write separately testable stories for distinct outcomes such as selecting a map, resuming after charging, and recovering from a fault.
B. Group by capability. Use broader stories for exploration, persistence, recovery, and commissioning, with separate acceptance scenarios for each outcome.
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- Use two personas, Robot Operator and Maintainer. The same owner currently performs both roles.
- Plan 12 independently testable stories grouped by workflow. Cover session control, persistence, temporary obstacles, charging and fault recovery, and commissioning and delivery. Show what each role needs to do and verify.
- Keep the paired temporary-obstacle demonstrations as the early priority. Derive story acceptance criteria from the approved requirements and carry forward the recorded review risks.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
