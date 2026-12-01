# Long-Term 2D Mapping Units of Work

The four Units group the approved logical components into testable changes. The laptop service can run with simulation adapters. The physical Unit supplies firmware and the adapter that connects the same service to the listed robot. Installation and operation remain operator-controlled.

| Unit ID | Directory | Kind | Deployment model | Relative complexity |
| --- | --- | --- | --- | --- |
| U1 | u1-simulation-adapters | library | Shared with the laptop service | M |
| U2 | u2-laptop-mapping | service | Off-robot laptop | XL |
| U3 | u3-robot-integration | service | ESP32-S3 firmware and laptop hardware adapter | L |
| U4 | u4-release-packaging | packaging | Repository CI and local release artifacts | M |

## U1 — Simulation adapters

Own the shared laptop-side robot observations, input-health and drive interfaces, and the simulation implementation of the RobotInterface component. Adapt the existing Gazebo and ROS feedback and command path. Supply a deterministic test adapter for laptop behavior. Preserve manual simulation use, existing simulated bumper behavior, and gate settings. Exercise the adapter and existing manual runtime independently of the new laptop service. The shared interface expresses control and observation semantics. Physical transport belongs to U3.

## U2 — Laptop mapping

Own OperatorTools, SessionCoordinator, RecoveryController, MappingEngine, MapStore, ExplorationPlanner, and MotionGate session authorization. Compose the existing tools and simulation adapter into a laptop runtime with replaceable physical input and output. U1 retains the existing simulation gate behavior. U2 adds autonomous authorization and owns the software behavior observed by the operator. Keep mapping and persistence ownership separate within the service. Test completed saves, interrupted saves, named-map isolation, exploration, distinct live and persistent obstacle outcomes, and bounded relocalization.

Make the architecture review risks explicit in the integration contract. Preserve data faults through link recovery until an explicit resume, require a confirmed current recovered pose before arming motion, and revoke motion without waiting for storage. Verify the 60-second progress-loss bound against durable committed state under the agreed workload. Detailed timing, validation criteria, and fault interfaces belong to later design work. Do not rely on U3 for the integrated simulation tests.

## U3 — Robot integration

Own RobotController and the physical implementation of RobotInterface. Acquire all physical modules and sensors through the ESP32-S3, exchange live observations and authorized commands with the off-robot laptop over WiFi, and stop locally when commands expire or controller faults invalidate motion. Match the U1 interface and verify the physical-profile software path against U2. Demonstrate stale and missing input handling, delayed or repeated commands, and the explicit-resume path with a test fixture. Use the actual robot for separate supervised commissioning when available. Software integration evidence does not qualify physical stopping, motor drive, or wireless behavior.

## U4 — Release packaging

Own ReleaseVerification automation and versioned distribution artifacts. Run existing and new build, test, and Python coverage checks in CI, retaining the existing 90% coverage floor with branch measurement. Package simulation and the listed hardware software and document repeatable installation, firmware flashing, launch, and commissioning. Publish software evidence with a separate record of pending physical checks. Operator controls installation, launch, flashing, and hardware commissioning.

## Sources

- [Component catalogue](../domain-design/components.md) and [architecture decisions](../domain-design/decisions.md)
- [Approved requirements](../requirements-analysis/requirements.md) and [user stories](../user-stories/stories.md)
- [Confirmed Unit choices](units-generation-questions.md)
