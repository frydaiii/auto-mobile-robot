# Long-Term 2D Mapping Contract Design Questions

The [approved Unit plan](../units-generation/unit-of-work.md) and [dependency graph](../units-generation/unit-of-work-dependency.md) define the boundaries. The [Units review](../units-generation/reviews/review-01.md) flagged two details for the interfaces to settle: who assembles the physical runtime, and how a brief drive inhibition reaches the session coordinator.

The scope uses the existing command-line and map visualization tools. The contracts will cover the shared robot interface, the laptop and ESP32-S3 path, and build and release inputs. They will identify owners, version compatibility, and behavior on missing data, invalid commands, timeout, and retry. Exact timing values that require measurement will carry forward to design and verification. Neither option introduces a public web API.

## Q1. [Project owner] Who should assemble the physical laptop profile?

A. U3, Robot Integration, supplies the physical launch entry point and injects its adapter into the U2 laptop service. U2 owns the adapter interface and runs the simulation profile with U1 alone. U4 packages both entry points.
B. U2 owns both launch entry points and discovers the separately installed U3 adapter through a versioned plugin interface. U2 still builds and runs in simulation without U3. Physical startup stays stopped and reports an error if the plugin is missing or incompatible.
X. Other (please specify)

[Answer]:A

## Q2. [Project owner] How should the drive interface report an inhibition?

Both options keep the selected drive gate as the sole writer to the actuator path. A brief loss of required data must stay visible after traffic recovers, and motion stays blocked until the operator explicitly resumes with valid inputs.

A. Publish a fault event with a monotonic fault identifier and expose the current inhibition state for resynchronization. Preserve the unresolved fault until the coordinator observes it. This gives prompt notifications and requires an acknowledgement path.
B. Expose a latched fault identifier and cause in each authoritative health update. Preserve the fault until the coordinator observes it. This gives consumers one status surface and requires health updates to meet the fault-reporting bound.
X. Other (please specify)

[Answer]:A

## Consolidated Summary Confirmation

- U3 owns the physical launch entry point and injects its robot adapter through the interface owned by U2. The U2 simulation profile runs with U1 alone, and U4 packages both entry points.
- The selected drive gate remains the sole writer to the actuator path. It publishes each inhibition as a fault event with a monotonic ID and exposes the current inhibition state for resynchronization. It retains unresolved faults until the coordinator acknowledges observing them. Motion stays blocked until the operator explicitly resumes with valid inputs.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
