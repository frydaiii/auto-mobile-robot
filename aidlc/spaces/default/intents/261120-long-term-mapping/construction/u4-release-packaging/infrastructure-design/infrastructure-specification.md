# Release Packaging Infrastructure Specification

## Deployment

| Facet | Choice | Rationale |
| --- | --- | --- |
| Compute | GitHub Actions runs the checked-in CI workflow for the GitHub repository. Use an isolated, pinned Ubuntu and ROS 2 Lyrical environment and build ESP32-S3 firmware using the pinned ESP-IDF toolchain. The same verification entry points run on the target laptop when hardware or target-specific measurements are needed. | Reuse the repository host and runtime toolchain. Keep fixture execution separate from operator-controlled robot operation. |
| Networking | Allow dependency retrieval during environment setup. Run the local-operation verification with external services inaccessible. The physical robot and laptop use their dedicated local link during supervised commissioning. | CI can install its declared dependencies, while delivered software can operate locally. |
| Storage | Store job logs, machine-readable verification records, and the validated versioned archive as run-scoped CI artifacts. A verified package carries the release manifest. Keep its archive and manifest digests together in the accompanying release evidence. | A run can be diagnosed and reproduced from the associated revision and toolchain. |
| Environments | Local development and verification on a clean CI candidate. Operators install from a selected archived version on the target laptop. | C4–C6 are software delivery boundaries. |
| Configuration | Version the workflow and entry points with the application source. Use read-only repository access for verification and grant artifact upload only where required. | Untrusted changes should have no deployment credentials. |
| Sizing | Keep a short check path for normal changes and budget at least 150 minutes for a release verification job that runs a two-hour test. Enforce the existing 90% Python coverage floor and carry provider performance thresholds through unchanged. | Timeouts must allow the agreed checks to complete. |

## Infrastructure Services

| Service | Role | Configuration | Notes |
| --- | --- | --- | --- |
| Repository CI | Build and verify | Clean revision checkout, pinned build environment, scoped job permissions. | The ReleaseVerification component consumes revision-specific C4–C6 inputs. |
| CI artifact storage | Retain evidence and deliverables | One versioned archive and matching evidence published together after verification. Failed runs retain only diagnostics. | Operators select an earlier successful archive when a candidate fails. |

## Shared Infrastructure

| Shared Resource | Owner Unit | Consumer Units | Access Boundary |
| --- | --- | --- | --- |
| Release workflow and evidence store | U4 | U1, U2, U3 | Providers contribute declared inputs. The release job validates them and exclusively publishes the combined download. |

Packaging has no separate `performance-design`, `scalability-design`, `reliability-design`, `observability-design`, `logical-components`, or `functional-spec` artifact. The following sources allocate the responsibilities.

## Sources

- [Security design](../nfr-design/security-design.md)
- [Component catalogue](../../../inception/domain-design/components.md)
- [C4–C6 release input contract](../../../inception/contract-design/contract-summary.md)
