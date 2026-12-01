# Release Packaging Technology Decisions

| Requirement | Decision | Rationale |
| --- | --- | --- |
| NFR7.1 | Use one versioned compressed tar archive for the approved combined download. Store the release manifest inside the archive and put the archive SHA-256 alongside it. Partition contents by ROS/simulation, firmware, and documentation within the same archive. | Q1 A calls for one download. Tar preserves POSIX permissions and symlinks required by the ROS distribution. Keeping the archive digest outside the archive avoids a circular digest. |
| NFR6.1 | Assemble the manifest from C4–C6 inputs and build evidence for a single source revision. Use Python 3 standard library support for JSON, SHA-256, and archive checks. | A small local verifier can share its checks with CI without adding an application service. |
| NFR6.2 | Reuse Ubuntu and ROS 2 Lyrical, colcon, the existing pytest and coverage configuration, CMake/CTest for the firmware host fixture, and the pinned ESP-IDF target toolchain. Invoke the same local build and validation entry points from CI. | Existing toolchains already define the runtime boundaries and coverage denominator. The build environment and exact checks belong in infrastructure and CI design. |
| NFR7.2, NFR7.3 | Package only explicit outputs and operator instructions. Keep private configuration local and store profile and environment in every evidence record. | The archive must remain installable under operator control and distinguish software evidence from physical commissioning. |

## Upstream evidence boundary

The packaging Unit has no separate `functional-spec` or `rules` artifacts. Its functional behavior comes from FR10 and the C4–C6 release input contract, including input rejection and preserving the previous artifact on failure.

U4 validates the provenance and availability of provider evidence. U2 supplies evidence for the 100 m² and two-hour mapping workload, three restart cycles, unexpected-shutdown recovery, fixed-wall accuracy, and automatic relocalization. The C6 two-hour transport fixture is separate from the C5 mapping workload. Release packaging cannot infer the latter from the former.

## Sources

- [Requirements](../../../inception/requirements-analysis/requirements.md)
- [Release input contract](../../../inception/contract-design/contract-summary.md)
- [Bundle layout decision](nfr-requirements-questions.md)
