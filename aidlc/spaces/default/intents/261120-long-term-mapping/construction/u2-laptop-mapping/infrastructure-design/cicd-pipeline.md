# U2 Laptop Mapping CI and Release Integration

## Verification sequence

| Step | Check | Artifact or gate |
| --- | --- | --- |
| 1 | Prepare the documented ROS/Gazebo toolchain. Create unique runtime directories, map roots, and simulation ROS domain. Run the approved construction verification command on the same source revision. | Toolchain and dependency versions, build and Python test results. |
| 2 | Run deterministic unit and C1/C2 boundary checks first. Cover cancelled recovery, delayed support or grants, ordinary Stop versus charging opt-in, stale inputs and inhibited explicit resume. | Evidence of test-first behavior and failing-before cases. |
| 3 | Run headless integrated mapping, named-map reload/extension, crash interruption, obstacle avoidance and persistent clearing, plus distinctive and ambiguous charging recovery. Preserve existing U1 manual and bumper checks. | Logs and bounded results with environment and interface versions. |
| 4 | Check the existing 90% Python application line-coverage floor with branch measurement on its existing denominator. | Coverage report and regressions. |
| 5 | Run the two-hour 100 m² scenario and fixed reference pose validation on the target laptop. Use the same selected revision, fixture parameters and declared output checks. Make both target-laptop endurance and independent reference pose results required same-revision software release evidence. Report them separately from faster integration runs and from pending physical commissioning. | C5 evidence, including any failed or pending checks. |
| 6 | Provide U4 the release-input manifest with revision, profile, toolchain, interface versions, build and verification entries, file digests and result references. | U4 owns release automation. U4 publishes only when all required C5 software checks, including both same-revision target-laptop checks, passed. Missing, failed or mismatched software evidence blocks promotion. Pending physical checks are recorded separately. |

## Promotion and recovery

- Development runs use disposable roots and never share runtime or actuator endpoints with target profiles.
- A failed verification retains the prior verified package. Reproduce transient failures on the same revision and pinned evidence inputs.
- The operator installs a versioned bundle and explicitly starts the chosen profile; startup initializes stopped. To roll back, stop the service, retain the map store, verify the previous binary can read the required map format or use a compatible saved generation, then start that version stopped.
- Simulation and software evidence identify physical checks as pending until commissioned. CI holds no physical drive credentials and launches no physical profile. Release credentials, if required, belong only to U4's publication stage.

## Sources

- [U2 NFR design](../nfr-design/logical-components.md), [reliability and placement](../nfr-design/reliability-design.md), and [performance](../nfr-design/performance-design.md)
- [U2 NFR design review](../nfr-design/reviews/review-02.md) and [robot and release contracts](../../../inception/contract-design/contract-summary.md)
