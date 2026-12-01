# U2 Laptop Mapping NFR Requirements Questions

The approved 60-second relocalization and durable progress-loss limits still apply. The functional design review identified two open concerns in the charging-return flow. It currently asks for Resume after normal charging, while AC4.1.1 expects recovery to begin on return when required data is fresh. It also needs to cancel any pending recovery request when the operator pauses or stops, including before recovery starts. Any accepted Pause or Stop must invalidate earlier pending recovery, pose results, and motion permission. A data fault continues to require a fresh explicit Resume.

## Q1. [Project owner] What should trigger recovery after a normal charging return?

A. Preserve automatic recovery on return. Start a stationary attempt when the profile confirms the robot has been placed back and required observations are fresh. Reject uncertain placement and keep the robot stopped. Verify the trigger in simulation and qualify the physical placement signal separately.
B. Use the existing Resume command as the operator's confirmation that the robot is back on the floor. The robot then finds its pose automatically without a supplied pose. Selecting this changes the normal charging-return acceptance procedure in AC4.1.1.
X. Other (please specify)

[Answer]: A

## Q2. [Project owner] Which placement cases should define the first simulation benchmark for recovery accuracy?

A. Use a distinctive open placement and one distinctive placement with limited clearance. Measure position and heading against independent simulator ground truth, using error limits that fit the tighter clearance case. Include a separate ambiguous placement that must remain stopped.
B. Use multiple distinctive open placements at different positions and headings for the first benchmark. Measure position and heading against independent simulator ground truth. Include a separate ambiguous placement that must remain stopped and add the limited-clearance benchmark when preparing physical commissioning.
X. Other (please specify)

[Answer]: A

## Sources

- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [acceptance criteria](../../../inception/user-stories/stories.md)
- [Contracts C1, C2 and C7](../../../inception/contract-design/contract-summary.md)
- [Functional design review](../functional-design/reviews/review-02.md)
