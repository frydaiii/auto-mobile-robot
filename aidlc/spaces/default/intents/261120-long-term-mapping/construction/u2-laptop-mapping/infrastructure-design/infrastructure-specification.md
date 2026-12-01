# U2 Laptop Mapping Infrastructure Specification

## Deployment

| Facet | Choice | Rationale |
| --- | --- | --- |
| Compute | Native per-user ROS 2 nodes on the documented Ubuntu target laptop, using existing Gazebo simulation and optional RViz. | Retains the current simulator integration and supports local operator-controlled operation. |
| Networking | Run simulation with a dedicated local ROS domain and loopback discovery. Bind trusted operator and coordinator control to separate private local IPC endpoints. | Simulation operation needs no remote transport. U3 isolates robot WiFi traffic at the physical adapter boundary. |
| Storage | Use a configurable private persistent directory on a local filesystem that supports the required flush and rename semantics. Keep staged and committed generations on the same filesystem. | Preserve named-map isolation and interrupted-write recovery. Test the filesystem used by the endurance fixture. |
| Environments | Separate development, automated simulation, and target-laptop verification using unique runtime directories, map roots and ROS domains. | Prevent cross-run observations, state and drive proposals. Production hardware remains an operator-controlled U3 profile. |
| Provisioning | Reuse versioned ROS launch/configuration and repository dependency setup. Start every profile stopped and validate the adapter, private IPC and store before enabling work. | Repeatable startup without services outside the laptop. |
| Resource sizing | Record target-laptop model, RAM, free space and storage device. Reserve room for the previous complete map generation and a staged replacement, or fail the checkpoint while stopped. | Endurance measures CPU, memory and storage. Start or continue only when capacity for safe durable publication is available. |

## Infrastructure Services

| Service | Role | Configuration | Notes |
| --- | --- | --- | --- |
| Map store | Durable file-backed state | Per-map directories, immutable version pairs and one current-generation reference. Acquire an exclusive cross-process lock for the canonical store root before startup validation or cleanup and hold it until the service closes. Refuse a second owner without touching the store. Verify lock release and atomic recovery after process termination. | Enforce the checkpoint lag cutoff and retain previous valid state. |
| Local runtime transport | Control and observation boundaries | Private IPC for trusted commands, deadline-aware admission and role checks. Give coordinator and actuator peers separate inherited endpoint capabilities distributed by the supervisor. Same-UID authentication alone cannot admit grant or actuator requests. Do not pass those capabilities to the operator CLI, status client or mapping worker. Read-only status is exposed independently. | Operator access confers no direct drive or grant access. Gate authority expires when control or required data are stale. |
| Simulation return provider | Optional evidence | Opt in on the qualified simulation profile. C7 Pause or Stop accepts an optional charging intent that defaults false. An ordinary request never issues a return token. Require gate-local receive expiry and the mapped source-sampled expiry, whichever occurs first. Reject unavailable source-clock mapping, old epochs and non-increasing sequences. | Existing commands and older adapters remain compatible. Test capture and admission with late support heartbeats, ordinary Stop and explicit charging mode. Legacy physical profiles have automatic charge-return disabled. |
| Simulation fixtures | Repeatable evidence | Isolate wall, temporary obstacle, open and limited-clearance recovery, ambiguous recovery and loaded endurance inputs. Use independent reference data with no grant access. | Profile qualification status and scenario results are recorded separately. |

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
| --- | --- | --- | --- |
| C1 simulation adapter and ROS fixtures | U1 | U2 | Isolated ROS profile and private gate IPC. Existing manual simulation retains its separate behavior. |
| C2 laptop launch and optional placement provider | U2 | U3 | U3 injects a compatible adapter and supplies separately qualified physical evidence before enabling automatic return. |
| C5 release inputs | U2 | U4 | Revisioned build and test metadata, software artifacts and evidence. No live robot endpoint is exposed to CI. |

## Sources

- [U2 NFR design](../nfr-design/logical-components.md), [reliability and placement](../nfr-design/reliability-design.md), and [performance](../nfr-design/performance-design.md)
- [U2 NFR design review](../nfr-design/reviews/review-02.md) and [robot and release contracts](../../../inception/contract-design/contract-summary.md)
- [Component ownership](../../../inception/domain-design/components.md) and [functional workflows](../functional-design/functional-spec.md)
