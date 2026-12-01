# U2 Laptop Mapping Functional Design Questions

U2 owns the mapping session, named maps and saves, exploration, obstacle handling, relocalization, and the operator tools. The first integrated simulation demo still shows temporary-obstacle avoidance and checks that the cleared footprint stays clear after save and reload.

The U1 review identified an open edge case in which a motion authorization can expire while its drive command is still current. U2 integration must prove that unexpected authorization loss during motion remains stopped until explicit resume, even after fresh authorization arrives. [U1 code review](../../u1-simulation-adapters/code-generation/reviews/review-02.md)

## Q1. [Project owner] How should the first version handle persistent mapping state?

A. Start with the existing SLAM Toolbox integration. Verify its save, reload, and relocalization behavior behind the mapping adapter before relying on it. Store resumable mapping state and the cleaned occupancy output in the same committed map version. Revisit the backend if the selected path cannot meet acceptance.
B. Evaluate multiple mapping backends against the same persistence, relocalization, and temporary-obstacle scenarios before selecting one. Use a dedicated comparison step before implementing the full laptop workflow.
X. Other (please specify)

[Answer]:A

## Q2. [Project owner] What should happen when the robot returns to an ambiguous mapped position after charging?

A. Keep the robot stationary and use the remaining part of the existing 60-second recovery window to check fresh observations. If the result is still ambiguous at the deadline, report recovery failure and wait for the operator.
B. Keep the robot stationary and report recovery failure immediately when the recovery attempt can show that observations do not distinguish the candidate poses. Ask the operator to reposition the robot and retry. The 60-second bound still applies to every attempt.
X. Other (please specify)

[Answer]:A

## Sources

- [U2 scope](../../../inception/units-generation/unit-of-work.md) and [story map](../../../inception/units-generation/unit-of-work-story-map.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [robot contracts](../../../inception/contract-design/contract-summary.md)
