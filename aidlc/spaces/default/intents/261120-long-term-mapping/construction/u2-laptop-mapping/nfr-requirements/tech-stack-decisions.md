# U2 Laptop Mapping Technology Decisions

| Layer | Decision | Rationale and validation |
| --- | --- | --- |
| Target platform | Retain repository baseline, Ubuntu 26.04 x86-64, ROS 2 Lyrical, Gazebo Jetty, RViz and colcon. | Reuse the existing simulation and operator interfaces. Record installed package versions with the integrated evidence. |
| Mapping backend | Evaluate the existing SLAM Toolbox integration behind the mapping adapter first. | Existing integration reduces initial setup. Accept it only after the persisted clean map, state extension and independent relocalization checks pass. |
| Session and test logic | Use Python in the existing ROS 2 package, with policy logic independent of ROS adapters. Retain unittest, pytest, coverage.py and boundary fixtures. | Matches the current repository and supports deterministic interruption and ordering tests. |
| Durable state | Keep map versions on the local filesystem with paired occupancy and resumable state and a crash-consistent current-generation reference. | Supports offline operation and immutable per-map generations. Verify under interrupted writes on the target storage. |
| Simulation adapter and operator access | Keep C1 simulation-gate forwarding, explicit C2 profile injection and existing C7 CLI and RViz surfaces. | The laptop service must run with the simulation adapter by itself. U3 owns physical composition and local hardware safety verification. |

NFR Design will specify the return-evidence boundary, ordered cancellation, checkpoint budget, and independent pose tolerances. The approved automatic recovery decision takes precedence over the earlier draft's operator-triggered normal return. Explicit Resume remains mandatory following a fault. The provisional one-second operator response and reporting limits are design targets awaiting loaded verification.


## Sources

- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1, C2, C5, C7](../../../inception/contract-design/contract-summary.md)
- [Unit 2 decisions](nfr-requirements-questions.md) and [functional design](../functional-design/functional-spec.md)

- [Repository technology inventory](../../../../../codekb/auto-mobile-robot/technology-stack.md) and [U1 simulation timing](../../u1-simulation-adapters/nfr-requirements/security-requirements.md)
