## Review

**Verdict:** NOT-READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-01T01:37:03Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Critical | scripts/amr_release.py > _build, _verify and main | The production command checks Git HEAD and compares run identifiers in its input JSON, but the caller supplies both the expected identifiers and the records that assert a pass. The caller also supplies the payload directory. Neither the production builder nor the download verifier checks that the provider results came from the qualification workflow or binds the staged firmware bytes to those results. The workflow's normal artifact handoff supplies that context, but the same public CLI can emit a non-fixture archive without it. Its checks prove consistency between files, not that the candidate was qualified, as required by NFR6.1 and NFR7.1. | Require a trusted qualification handoff for production assembly and bind the provider evidence and required payload digests to it. Keep arbitrary local inputs on the explicitly marked fixture path. Verify the production bindings before promotion and test rejection of unqualified records and substituted payloads. | Resolved (reviewer) |
| R-02 | Major | scripts/amr_release_checks.sh > provider_record and .github/workflows/amr-release.yml > quick, c4, c5 and c6 | The jobs retain pass labels on the success path but do not attach a durable link to the test-first record or publish the generated check reports for candidate diagnosis. The normalized provider records carry check names, outcomes and run identity, but no test-report or immutable Red/Green evidence references. NFR6.2 expressly asks for the immutable test-first record in release evidence and the release design asks to retain failure outcomes. | Carry an immutable source-change test-first reference in the release evidence. Retain machine-readable per-check reports and coverage outcomes with the run, including when a candidate fails, without allowing the failed candidate archive to publish. | Resolved (reviewer) |
| R-03 | Major | scripts/release_evidence.py > _evidence | C6 generation normally emits the four pending supervised checks. The validator only requires the software check names, so a C6 record that omits all four physical checks can still validate and be presented as a complete release record. That hides the pending Wi-Fi, sensor timing, motor output and stopping checks from the manifest under NFR7.3. | Require the separately identified physical outcomes for C6, defaulting them to pending in the trusted software producer, and test that omission cannot silently remove those checks from the release record. | Resolved (reviewer) |
| R-04 | Critical | .github/workflows/amr-release.yml > jobs.c5.runs-on and jobs.c6.runs-on | Both qualification jobs select a repository-accessible self-hosted runner by label. The setup instructions depend on a runner group restricted to this workflow, while the production repository pinned in `scripts/release_evidence.py` is public and user-owned. GitHub documents managed runner groups for organizations. The job environment gates these jobs but does not isolate a repository-level runner from other workflows. With the described setup unavailable, a persistent runner cannot be treated as a trusted source of C5/C6 evidence. [Repository metadata](https://api.github.com/repos/frydaiii/auto-mobile-robot), [runner-group scope](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access), [runner isolation guidance](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners). | Choose a qualification deployment the pinned repository can enforce. Route the target-laptop jobs through an explicitly selected and workflow-restricted runner group in a supported repository, or provide independently isolated, clean per-job qualification with an enforced trusted-job admission boundary. Update the setup and verify that ordinary workflows cannot schedule qualification runner jobs or leave state for them. | New |

> R-01 Reviewer note: Production assembly rejects caller-supplied records and staging, checks the pinned workflow and exact run attempt through GitHub's API, and verifies the downloaded qualification ZIPs and all three packaged firmware digests before promotion. Offline verification documents its reliance on the trusted download for provenance.

> R-02 Reviewer note: The workflow retains available job reports on failure and withholds candidate publication. Release evidence links run-scoped reports and the candidate commit's test-first record.

> R-03 Reviewer note: The C6 validator requires all four physical checks. The software producer marks every one pending, and a focused regression covers each omission.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| Focused release test command | `python3 -m unittest discover -s tests -p 'test_release_*.py' -v` exited 0 with 32 tests passed. | Covers mocked GitHub qualification responses, invalid or substituted input, omitted supervised checks, and fixture archive integrity. |
| Recorded Construction Verification Command | Exited 0. Repository discovery passed 34 tests and Colcon built three packages. Colcon's aggregate reported no errors or failures. The direct ROS suite reported 167 passed, three skipped, and 93.03% branch-aware coverage. | The local aggregate passed and exceeded the 90% coverage floor. No hosted qualification or physical evidence was produced. |
| GitHub API and official documentation | The pinned repository owner type is `User`, the repository is public, and the default branch is `main`. GitHub documents runner-group access controls at the organization level and states that environments do not isolate self-hosted jobs. | The qualification deployment assumed by the current instructions cannot be established at the pinned repository's account scope. |

### Summary

The repaired packaging code binds artifacts to a qualifying run, retains evidence, and records the four supervised outcomes separately. Production qualification still needs an enforceable runner boundary before its results can support publication.
