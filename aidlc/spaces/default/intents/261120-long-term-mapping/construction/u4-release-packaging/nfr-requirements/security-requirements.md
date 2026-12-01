# Release Packaging Security Requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| NFR6.1 | The release job checks C4, C5, and C6 inputs against the recorded source revision, supported schema, compatible interface versions, and required verification entries. Required software checks must pass before the job can publish an archive. An absent, failed, timed-out, or required-but-skipped check blocks publication. | Feed the job one bad input at a time and confirm failure before publication. Repeat a retryable infrastructure failure against the same revision and inputs. |
| NFR6.2 | CI retains test-first evidence and runs the approved build, ROS and simulation regression checks, and the existing application Python coverage gate with branch measurement enabled and a 90% floor. Failed tests and coverage failures appear in the job result. | Inspect CI output and run a failing regression and a coverage result below the threshold through the release gate. |
| NFR7.1 | Every successful run produces one versioned downloadable archive with the ROS software, simulator, firmware image, and commissioning instructions. A release manifest identifies the version, source revision, profile-specific inputs, toolchain and interface versions, required verification outcomes, and SHA-256 digests of the payloads. Provide the archive digest alongside the download. A failed build cannot replace a prior release. | Inspect one successful release and verify archive and payload digests. Corrupt a payload and confirm the verification fails. Check that an unsuccessful run leaves the previous artifact available. |
| NFR7.2 | Build inputs, logs, and release files exclude robot credentials, local key material, Wi-Fi secrets, and operator map data. The archive provides uncredentialed configuration templates. Installation, ROS launch, flashing, live motion, and commissioning remain operator-controlled. | Inspect the archive allowlist and build logs. Test with private runtime data present and confirm it is absent from the archive. Review the instructions against FR10. |
| NFR7.3 | Keep software outcomes and pending physical checks distinct. Record the check, profile, environment, source revision, interface versions, and outcome. Reserve `pending-physical-check` for supervised work on the physical robot. Document local operation, operator-visible status, and commissioning steps. | Reject software evidence labeled as pending physical work. Confirm that a software pass cannot mark physical Wi-Fi, sensor timing, wheel output, or stopping as passed. |

## Sources

- [Requirements](../../../inception/requirements-analysis/requirements.md)
- [C4–C6 release input contracts](../../../inception/contract-design/contract-summary.md)
- [Bundle layout decision](nfr-requirements-questions.md)
