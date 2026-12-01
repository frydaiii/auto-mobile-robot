# Release Packaging Code Summary

## Implementation

| Area | Files and behavior |
| --- | --- |
| Evidence | `scripts/release_evidence.py` authenticates the provider handoff using the pinned repository's GitHub Actions API. It checks the candidate revision, workflow, run attempt, provider job outcomes, artifact IDs and ZIP digests. The normalized records require all four separately identified C6 physical commissioning outcomes. |
| Archive | `scripts/release_archive.py` stages explicit ROS, simulator, firmware, and documentation payloads in one versioned archive. It verifies member names, modes, contained link targets, payload SHA-256 values, and both archive and manifest digests. |
| Release command | `scripts/amr_release.py` rebuilds production ROS from the exact clean checkout and verifies all three firmware payload digests against the qualified C6 download. Caller-supplied records and staging are available only for fixture assembly. Before promotion, it verifies the archive and runs the extracted ROS smoke check. The offline verifier checks integrity and relies on the trusted Actions download for provenance. |
| CI | `.github/workflows/amr-release.yml` and `scripts/amr_release_checks.sh` gate release uploads on successful C4–C6 results. Target-laptop jobs have independent qualification and diagnostic upload budgets. Every qualification job retains available machine-readable progress. Release evidence links the provider artifacts, run diagnostics, and the test-first record at the candidate commit. |
| Instructions and tests | `docs/release-packaging.md` documents verification, rollback and operator-controlled install, launch, flashing and commissioning. The three `tests/test_release_*.py` files cover archive integrity and fail-closed operation. |

## Verification

| Check | Result |
| --- | --- |
| Test-first sequence | The exact U4 discovery command ran before the first test was added. Evidence validation and archive handling had independent Red and Green runs. Repair tests reproduced the caller-input and omitted-supervised-outcome findings before the production changes. The [test-first record](../../../../../../../../docs/release-packaging.md#test-first-evidence) describes those checks. |
| U4 focused tests | `python3 -m unittest discover -s tests -p 'test_release_*.py' -v` passed 32 tests. Tests exercise rejected caller inputs, unsuccessful or unrelated Actions jobs and artifacts, a mismatched ZIP digest, redirected-token handling, substituted firmware, and each omitted physical check. API fixtures model GitHub responses. |
| Assembled quick checks | `ROS_DOMAIN_ID=177 AMR_BUILD_DIR=ros2_ws/build/release-u4-repair-quick bash scripts/amr_release_checks.sh quick` passed 34 repository unittest cases, three native CTest groups, and three ROS package builds. The ROS coverage run reported 167 passed, three skipped, and 93.03% branch-aware application coverage. The run retained repository and coverage JSON, ROS and native JUnit reports, and check status. |
| Clean extraction | A fresh merged ROS build without symlink-install was packaged with explicitly synthetic firmware and provider records. After the repair, the same install was assembled and verified through the fixture CLI again, including all four extracted launch argument checks and default-config resolution. |
| Workflow control | Local YAML and shell syntax, protected-default-branch authorization, read-only Actions permissions, required publication dependencies, and failure-path report handling were verified. C5 exited 1 on the absent live acceptance entry and retained a failed status report. Hosted qualification was not run. |
| C4 simulation diagnostics | `ROS_DOMAIN_ID=178 AMR_BUILD_DIR=ros2_ws/build/release-u4-repair-c4 bash scripts/amr_release_checks.sh c4` passed 17 conformance, three live profile and manual launch, and two bumper and receiver-stop cases. The run retained three JUnit reports and check status. |
| Real release qualification | The C5 command exits 1 because the provider-owned integrated live mapping acceptance entry is absent. No production archive was published. Target firmware build, hosted CI execution and physical commissioning require separate evidence. The earlier C6 transport result is separate from C5 acceptance. |

## Sources

- [Approved test instructions](unit-test-instructions.md)
- [Source manifest](source-manifest.json)
- [Requirements traceability](traceability.json)
- [CI design](../infrastructure-design/cicd-pipeline.md)
