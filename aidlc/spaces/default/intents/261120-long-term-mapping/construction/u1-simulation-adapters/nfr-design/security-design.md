# U1 Simulation Adapter NFR Design

## Local control and authority

Requirements covered here and in the verification section are NFR7.1, NFR7.2, NFR7.3, NFR7.4, NFR7.5, NFR7.6, and NFR6.1. [Detailed requirements](../nfr-requirements/security-requirements.md)

In the mode-enabled profile, expose a local operator command for switching mode. Use a Unix-domain control socket in an owner-only runtime directory. At acceptance, check the operating-system peer identity against the configured operator identity. The operator command submits intent to switch or explicitly resume. For autonomous resume, the operator's request goes to the U2 coordinator, which validates the session and sends the gate an authorized request over private IPC provisioned at composition. Keep switch and coordinator channels separate from ordinary drive input. Reject a missing or unauthorized channel and keep the launch stopped. ROS discovery or a claimed source name is insufficient authority. Mode-enabled manual and autonomous producers enter through independently assigned ingress channels, using the epoch and generation supplied on those channels when stamping commands. Only the gate publishes the actuator input. The separately launched manual profile retains its existing gate and ROS command path.

Assume processes running with the project owner's account are trusted to act as that operator. The design protects against unauthorised local callers outside that account and rejects stale or malformed data from any source. Verification includes authorized and unauthorized calls on the real endpoints, as well as attempting the same operations from a drive-only channel. A denied request leaves mode, latch, and output unchanged.

## Observation age and stopped output

Use a steady-clock watchdog for each required stream and for control while motion is expected. In the same-host simulation, require the acquisition-side producer for LiDAR, wheel, and IMU feedback to attach a host monotonic timestamp at or before capture and before any queue or bridge delay. The stamp must belong to that sample and travels with its source epoch and sequence. Keep simulation time separately for map alignment. An arrival timestamp added by a bridge cannot replace the capture stamp. If a stream cannot supply a trusted same-host stamp or a measured conservative lower bound on capture time, it remains unavailable for autonomous arming until the acquisition boundary supplies it. At admission, validate epoch, sequence, frame, payload and timestamp, then compute conservative age as local steady time minus that capture bound. The deadline is the capture bound plus the stream age limit. A sample with an age of 400 ms under a 500 ms limit can refresh health for at most 100 ms. Reject future stamps and reject at equality. Simulator reset starts a new source epoch and invalidates previous samples; accept fresh stamped data only after that epoch is established. Test queued feedback across pause, simulation-rate changes, and reset. A rejected sample does not extend the last valid sample's lifetime.

Use bounds of at most 500 ms for required LiDAR, wheel, IMU, and expected control traffic, with shorter validated profile bounds where appropriate. Drive expiry uses the earlier of the approved command deadline and the control watchdog. After expiry or earlier fault detection, publish zero within 100 ms under the target simulation load. Run this work on a dedicated steady timer with priority over status delivery. The separate two-second switch deadline bounds stationary confirmation. The gate requests stopped output at switch acceptance and requires current stationary feedback strictly before that deadline. At equality or later, fail the switch, report the cause, and keep output stopped until a fresh request succeeds.

At the simulation actuator boundary, the receiver independently enforces bounded drive leases. It accepts only the bound gate identity, the current epoch, increasing sequence, and a gate-issued steady deadline no later than 100 ms after issuance or any earlier drive/input expiry. The receiver rejects delayed or replayed leases without refreshing the deadline and evaluates expiry before actuation, including the first update after a simulation pause. When the gate crashes or stalls, the existing lease expires without another message and the receiver commands zero. A replacement gate binds a fresh epoch with stopped output before obtaining any drive authority. Kill and stall the gate after nonzero output and measure receiver expiry under the target simulation load.

## Fault synchronization and restart

Retain the original event for an active episode until exact acknowledgement. Keep the active fault ID, current causes and a monotonic fault revision independently of both delivery state and diagnostic history. Increment the revision on each newly detected loss or invalidating change within the same episode. The coordinator reads current state on reconnect. A gate restart invalidates prior epochs and permissions and publishes an inhibited restart state with a new epoch and fault ID. A previously active autonomous session requires a fresh explicit operator resume after this restart.

### Shared resume interface for U2

Define a versioned C1 resume extension, version 1.0. It is required by any profile enabling autonomous resume. A peer without the extension remains stopped for autonomous operation. The shared types carry logical fields and leave transport to the profile.

| Operation | Shared fields |
| --- | --- |
| Read gate state | Gate epoch, current authorization generation, motion and inhibition state, active fault ID and revision, current causes, and unresolved delivery events |
| Acknowledge event | Gate epoch and exact fault ID |
| Submit explicit resume | Request ID, session ID, gate epoch, active fault ID and observed revision, current authorization ID and generation, and validated explicit-resume intent tied to the current session |
| Read resume result | Request ID, gate epoch, disposition (accepted, stale, ineligible, or unauthorized), and reason |

State remains readable after acknowledgement and still exposes the active ID and revision. Simulation maps these operations to its private coordinator channel. The physical adapter will implement the same logical surface through its profile boundary. Use common conformance cases for reconnect after acknowledgement, duplicated and conflicting request IDs, old epoch, and same-ID revision change. The extension is specified here for downstream U2/U3 design consumption alongside C1.

The gate serializes the final check with fault detection. Commit only after the corresponding acknowledgement and when epoch, ID, revision, current mode, generation, required input, and the coordinator's localization and session authorization all match. An input loss after submission invalidates the attempt even if input later recovers and the fault ID is unchanged. A matching retry returns its known disposition without repeating side effects, a conflicting reuse is rejected, and a request from an old epoch is stale. If a disposition is unavailable after reconnect, read current state and require fresh operator intent for any new attempt. Success clears the latch and output remains stopped until a fresh authorized drive command arrives.

## Verification

Write failing tests first, then exercise receipt plus age at the deadline, control expiry on a paused clock, stationary confirmation at two seconds, wrong caller, gate restart, and an input loss between resume submission and commit with unchanged fault ID. Test loss of coordinator, saturation of bounded diagnostics, and resynchronization without losing the unresolved event. Verify the mode-enabled and standalone manual launch paths and existing simulated bumper behavior. Use the approved build, regression and branch-coverage command, and record timing evidence separately under representative simulation load.

## Sources

- [Security and verification requirements](../nfr-requirements/security-requirements.md) and [technology decisions](../nfr-requirements/tech-stack-decisions.md)
- [Functional specification](../functional-design/functional-spec.md) and [shared robot contract](../../../inception/contract-design/contract-summary.md)
