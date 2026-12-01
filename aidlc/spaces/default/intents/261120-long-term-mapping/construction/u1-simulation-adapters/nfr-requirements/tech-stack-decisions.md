# U1 Simulation Adapter Technology Decisions

| Area | Decision and rationale | Alternative considered |
| --- | --- | --- |
| Adapter and gate | Retain the existing Python/ROS 2 Lyrical application boundary. Keep contract validation and handover rules independently testable and use ROS adapters for live input, drive, and status. This can preserve the standalone manual launch and avoid duplicating the actuator writer. | Move policy into the native Gazebo plugin. This would fuse gate policy to the simulator and make common deterministic tests and reuse harder. |
| Simulator | Retain the repository's Gazebo Jetty, bridge, and existing bumper behavior. Gate admission and mode generation are laptop application concerns. | Replace the simulator or introduce another bridge. Either increases integration work and changes the regression baseline. |
| Timing and verification | Keep monotonic deadlines for control and stop confirmation, with simulation timestamps used for sensor observations through a documented clock mapping. Use the existing unittest, pytest, coverage.py and colcon workflow. | Use simulator time for all deadlines. A paused simulation would block expiry and timely failure status. |
| Storage and network | Use in-process state and local middleware surfaces. Restart creates a fresh gate epoch and starts stopped. Physical WiFi transport belongs to U3. | Persist drive permissions across process restart. This would preserve stale authority and complicate recovery verification. |

## Consequences

Keep standalone manual tests and add deterministic conformance and live ROS boundary checks for the new profile. Pin the expected package and frame conventions in the implementation plan. Local source admission is part of NFR7.1. The mechanism for separating operator, coordinator, and drive permissions is specified at design time.

## Sources

- [Brownfield technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
- [Functional specification](../functional-design/functional-spec.md) and [approved requirements](../../../inception/requirements-analysis/requirements.md)
