# Unit Story Map

| Story ID | Unit ID | Directory | Implementation contribution |
| --- | --- | --- | --- |
| US1.1 | U2 | u2-laptop-mapping | Map selection and isolation through existing operator tools |
| US1.2 | U2; U1 | u2-laptop-mapping; u1-simulation-adapters | Autonomous exploration and completion with observation and gated drive access |
| US1.3 | U2 | u2-laptop-mapping | Pause, stop, and report durable save outcome |
| US2.1 | U2 | u2-laptop-mapping | Named map reload and extension across sessions |
| US2.2 | U2 | u2-laptop-mapping | Durable checkpoint and power-loss recovery |
| US3.1 | U2; U1 | u2-laptop-mapping; u1-simulation-adapters | Obstacle-aware navigation integrated with simulation feedback and drive |
| US3.2 | U2 | u2-laptop-mapping | Persistent map clearance, traversability, and fixed-wall checks |
| US4.1 | U2 | u2-laptop-mapping | Current-attempt relocalization and guarded resume |
| US4.2 | U2; U3 | u2-laptop-mapping; u3-robot-integration | Explicit resume and motion inhibition with a physical data path |
| US5.1 | U3 | u3-robot-integration | End-to-end physical-profile software path and commissioning checks |
| US5.2 | U4 | u4-release-packaging | Versioned packaging and reproducibility instructions |
| US5.3 | U4 | u4-release-packaging | CI build, test and coverage evidence |

The first listed Unit owns acceptance of the story as a whole. A shared row marks a Unit that implements part of the story and traces every acceptance criterion, distinguishing local evidence from integrated evidence. The map includes all 12 approved stories and assigns implementing work to each Unit.

## Implementation within Units

- **U1** · Establish the shared feedback and drive contracts, integrate the simulation adapter, then exercise simulation and manual regressions.
- **U2** · Establish session and map-state ownership and fault handling. Integrate exploration and persistent mapping, then verify the temporary-obstacle pair, restart continuity, recovery, and degraded states with the simulation adapter.
- **U3** · Establish robot-side acquisition and motion expiry behavior. Add the physical laptop adapter and verify the combined software path, then record any later supervised hardware qualification separately.
- **U4** · Wire the build and test entry points, then produce and verify the versioned bundles and commissioning instructions.

## Sources

- [Component catalogue](../domain-design/components.md) and [architecture decisions](../domain-design/decisions.md)
- [Approved requirements](../requirements-analysis/requirements.md) and [user stories](../user-stories/stories.md)
- [Confirmed Unit choices](units-generation-questions.md)
