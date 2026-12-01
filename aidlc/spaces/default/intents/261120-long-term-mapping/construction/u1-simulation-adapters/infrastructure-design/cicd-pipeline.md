# U1 Simulation Adapter CI and Target-Laptop Verification

U1 runs on the target Ubuntu laptop with the existing ROS and Gazebo baseline. The repository CI runs the standard checks. The owner runs the timing and gate-stall scenarios locally on the target laptop and records the results against the same source revision. U4 owns CI configuration and versioned release packaging.

| Step | Environment | Pass criteria and evidence |
| --- | --- | --- |
| Build and test | Clean CI checkout, supported ROS/Gazebo environment, isolated ROS domain | Build the workspace and run runner, package, fixture, and ROS integration checks. Retain existing 90% application Python coverage with branch measurement. Archive the revision, toolchain, test report, and coverage result. |
| Exercise local boundaries | CI fixture and isolated ROS integration suite | Test source and generation rejection, local switch and resume privileges, restart and fault resynchronization, and standalone manual launch and simulated bumpers. A failed fixture or real boundary test fails the job. |
| Measure target-laptop behavior | Local target laptop, isolated simulation instance, same revision as CI | Use a monotonic clock and record scenario, load, effective profile settings and receiver-side timestamps for normal switch, missing or late stationary confirmation, required sensor or control expiry, gate crash or stall, and gate replacement. |
| Admit U1 evidence | Project record, reviewed by the owner | Attach the passing CI result and target timing evidence to the same source revision and profile. A missing run, stale evidence, or failed timing check leaves U1 verification pending. |
| Package | U4 release workflow | Consume passing C4 inputs, retain revision and profile identifiers, and package the simulation adapter with its verification evidence. |

## Local execution and timing

- Run the standard build, regression and coverage checks with the [approved verification command](../../../verification-command.txt). The target-laptop timing check is a separate scenario because ordinary fixture and package checks cannot measure loaded receiver-side behaviour.
- Use an isolated simulation process and an isolated ROS domain. Keep the local operator socket in an owner-only runtime directory and provide the separate coordinator channel at composition. A missing prerequisite leaves the simulation stopped and records a failure. CI needs no operator credentials and runs privilege cases with temporary local test identities.
- On the target laptop, verify the two-second stationary-confirmation deadline and record the configured control and sensor limits. Measure stop enforcement on the actuator receiver. The 100 ms stop budget includes lease expiry, receiver scheduling, and application of zero output. Exercise gate stall or crash after nonzero output and verify exclusive replacement binding prevents either a superseded gate or a stale lease from regaining control. Include a resumed simulation after a paused-clock case.
- Record software simulation evidence only. Hardware commissioning belongs to the physical profile.

## Delivery and rollback

CI publishes evidence and versioned outputs through U4. The operator installs and launches locally. If a delivered simulation build fails, stop it and select the prior verified simulation artifact. A restart uses a fresh gate epoch and starts stopped. Maintain the existing standalone manual launch separately.

## Sources

- [Selected infrastructure choice](infrastructure-design-questions.md)
- [NFR security design](../nfr-design/security-design.md) and [logical components](../nfr-design/logical-components.md)
- [Functional specification](../functional-design/functional-spec.md)
- [Component catalogue](../../../inception/domain-design/components.md), [release inputs C4](../../../inception/contract-design/contract-summary.md), and [delivery dependencies](../../../inception/delivery-planning/external-dependency-map.md)
