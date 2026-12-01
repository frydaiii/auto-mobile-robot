# Release Packaging CI Pipeline

| Order | Stage | Gate and evidence |
| --- | --- | --- |
| 1 | Resolve candidate | Checkout the exact source revision in a clean environment. Validate C4–C6 schemas, declared versions, and toolchain inputs. Bind subsequent evidence to this CI run and attempt. |
| 2 | Build and run routine checks | Invoke the repository build and regression entry points. Run ROS/simulation and native checks and enforce the branch-aware 90% Python coverage gate. Treat test failure, skipped required checks, and timeout as failed job outcomes. |
| 3 | Verify release inputs | Run the required C4 simulation conformance and regression checks, C5 integrated mapping acceptance and coverage, and C6 physical profile/link software fixtures. Retain separate records for integrated mapping and transport endurance. Run the ESP32-S3 target build and record its image digest. Preserve pending supervised hardware checks in their own records. |
| 4 | Assemble and verify | Create the selected single archive with ROS/simulation, firmware, and commissioning content. Validate members and links, test a clean extraction with the build workspace unavailable, and smoke-test the installed ROS entry points. Compare the archive and manifest digests before publication. |
| 5 | Publish validated CI artifact | Upload the verified archive and its matching release-evidence files in one run-scoped artifact. Use a release-candidate job for full validation. Keep PR verification diagnostic and retain previous successful outputs when a candidate fails. |

## Failure Recovery and Access

- A retry keeps the same source revision and C4–C6 inputs, with the new attempt distinguished in its evidence. A content or test failure needs a new verified candidate.
- Operators use a known-good version and its matching manifest for rollback. Installation, flashing, launch, and commissioning are operator actions.
- Checkout and verification use minimum permissions. Archive staging uses an explicit allowlist and uncredentialed templates. No robot or production credentials are needed.
- The C5 integrated mapping checks are release prerequisites. U3 passing the two-hour transport fixture supplies C6 software evidence.

## Sources

- [Security design](../nfr-design/security-design.md)
- [C4–C6 contract](../../../inception/contract-design/contract-summary.md)
