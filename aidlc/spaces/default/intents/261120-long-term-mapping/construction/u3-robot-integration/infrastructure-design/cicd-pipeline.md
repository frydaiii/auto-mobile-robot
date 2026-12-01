# U3 Robot Integration CI/CD Pipeline

## Build, Verification and Promotion

| Step | Activity | Gate and evidence |
| --- | --- | --- |
| 1. Prepare | Start from a recorded revision and locked dependencies. Resolve the documented Ubuntu/ROS toolchain, C++17 host toolchain and pinned ESP32-S3 firmware toolchain. Record actual versions and C1, C2, C3 and C6 interface versions. | Missing tools or incompatible versions fail the run. |
| 2. Build | Build laptop packages, the native firmware test target and the ESP32-S3 image independently. Keep separate build products and logs for host and target. | A host build cannot satisfy the target image build. Record the firmware image digest and build inputs for C6. |
| 3. Verify offline | Run Python adapter tests and native C++ controller tests. Run the C2 physical-profile fixture and paired C3 physical-link fixtures with deterministic keys and a local endpoint. Include command expiry, missing inputs, dropped or duplicated traffic, reconnect, watchdog and explicit resume. | CI fails on any required check failure or timeout. Preserve the existing 90% application Python line coverage floor with branch measurement on the established denominator. Record C++ test results independently. |
| 4. Package | Emit C6 with revision, physical profile, toolchain, supported interface versions, build entry, verification entries, output digests and per-check evidence. Include the adapter, physical launch entry point, firmware image and commissioning instructions. | U4 rejects a missing artifact, incompatible version, failed required check or fixture result from a different revision. Actual Wi-Fi, sensor timing and stopping checks remain pending for the physical robot. |
| 5. Commission | The operator installs and flashes the selected bundle, provisions peer settings on the dedicated offline network, then performs supervised checks with the robot initially stopped. | Record outcomes against the installed revision, interface versions and physical-robot environment. The release job has no path to install, flash, launch or arm the robot. |

## Recovery and Secrets

- Retry a transient CI failure with the same revision and inputs. An unsuccessful run leaves the prior published bundle available.
- If onsite verification fails, stop the physical profile and preserve the failure evidence. The operator can reinstall the previous compatible bundle as a matched laptop/firmware pair, then recheck stopped startup and the affected commissioning checks before enabling motion. Keep the existing map root intact.
- CI uses fixture keys only. Provision physical keys on the laptop and controller separately from the release bundle. Exclude keys and derived session credentials from all logs and uploaded evidence.

## Sources

- [C6 release input and evidence contract](../../../inception/contract-design/contract-summary.md)
- [U3 functional verification](../functional-design/functional-spec.md), [reliability design](../nfr-design/reliability-design.md), and [component inventory](../nfr-design/logical-components.md)
- [Commissioning network choice](infrastructure-design-questions.md)
