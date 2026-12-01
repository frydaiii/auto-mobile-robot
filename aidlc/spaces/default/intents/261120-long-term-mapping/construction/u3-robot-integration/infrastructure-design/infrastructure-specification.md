# U3 Robot Integration Infrastructure Specification

## Deployment

| Facet | Choice | Rationale |
| --- | --- | --- |
| Compute model | Native ROS 2 physical profile on the target Ubuntu x86-64 laptop, with C++17 firmware on the ESP32-S3 | U3 injects its adapter through C2. The controller retains independent authority over its watchdog and motor output. |
| Network | Dedicated local router or access point selected in Q1. Connect both peers to its local network. Configure stable peer addresses and verify that peer traffic works with the uplink disconnected. Bind C3 UDP to the local interface and restrict laptop ROS discovery to loopback. | The physical profile works offline. The C3 authentication and replay checks still apply on the dedicated network. |
| Storage | U2 owns the map root. U3 uses an owner-only laptop directory for settings, the peer key and rotated diagnostics. Provision the controller key locally in its NVS partition. | U3 does not gain write access to the map store through the transport. Keep key material out of packages, fixtures, and evidence. |
| Environments | Development and CI use the same C3 version and a local fixture peer with test credentials. Physical commissioning uses the release candidate on the target laptop and listed controller on the dedicated access point. | Each environment uses the same boundary contracts. Record actual Wi-Fi and stopping results during supervised commissioning. |
| Configuration | Version the build manifests and configuration schema, including placeholders for peer settings. Record the actual toolchain, interface versions and artifacts at build time. Set device addresses and provision credentials at installation. Keep physical startup operator-controlled. | The same release can be reproduced and commissioned without a provisioning service. |
| Resource sizing | Reserve at most 64 KiB for controller buffers. Check the laptop adapter against its 128 MiB RSS and 5% single-core CPU budgets. Use 16-slot control queues and 32/64-slot controller/laptop telemetry queues, with C3 datagrams capped at 1200 bytes. | These limits support the NFR1.1 two-hour load and bound backlog under NFR1.3. |

## Infrastructure Services

| Service | Role | Configuration | Notes |
| --- | --- | --- | --- |
| Dedicated local router or access point | Local Wi-Fi transport | Both endpoints on a peer-reachable local network. Use address reservations or static local addresses and verify isolation from external networks before commissioning. | Loss of the access point inhibits the laptop profile. Controller-local stopping remains independent of the link. |
| Local configuration and diagnostics | Laptop settings, key storage and bounded log retention | Owner-only directories at `0700`, key file at `0600`, and log rotation capped at three 10 MiB files. Reject unsafe key ownership or permissions. | The operator provisions the physical peer key outside CI. |
| Controller NVS | Local peer key and boot-counter storage | Provision per commissioning, preserve the stored key on compatible firmware updates, and keep the controller stopped if security state cannot be read or initialized. | The boot counter and controller random nonce contribute to fresh epochs per the security design. |

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
| --- | --- | --- | --- |
| Laptop profile runtime and map root | U2 Laptop mapping | U3 Robot integration | U3 injects the physical adapter only through C2. Map access and map-version authority stay with U2. |
| Versioned release and evidence collection | U4 Release packaging | U3 Robot integration | U3 supplies C6 files and evidence. U4 validates and packages them without receiving physical keys or opening the robot network. |

## Sources

- [Commissioning network choice](infrastructure-design-questions.md)
- [U3 performance](../nfr-design/performance-design.md), [security](../nfr-design/security-design.md), [scalability](../nfr-design/scalability-design.md), and [reliability](../nfr-design/reliability-design.md) designs
- [C2, C3 and C6](../../../inception/contract-design/contract-summary.md)
- [Domain component catalogue](../../../inception/domain-design/components.md)
