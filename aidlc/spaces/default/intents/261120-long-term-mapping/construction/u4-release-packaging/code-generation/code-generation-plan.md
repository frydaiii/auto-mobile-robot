# Release Packaging Implementation Plan

## Summary

- Builds: one verified versioned archive containing ROS and simulation software, ESP32-S3 firmware, and commissioning instructions.
- Touches: release tools and tests, GitHub Actions workflow, and release instructions.
- Tests: approximately 20 focused tests covering evidence validation, archive integrity, and release gating, plus the existing required regressions.

## Implementation Steps

- [x] **Step 1. Verify the test runner.** Confirm Python's existing unittest discovery, repository test layout, and configuration. Record the passing probe and exact U4 test command in the verification evidence before writing failing checks. FR10, NFR6, US5.3.
- [x] **Step 2. Validate versioned inputs and evidence.** Red: add `tests/test_release_evidence.py` and verify failures for absent C4/C5/C6 inputs, wrong revision, unsupported interface version, a mismatched CI run or attempt, a missing required result, and a failed or timed-out software check submitted as pending hardware. Green: implement `scripts/release_evidence.py` with `validate_release_inputs(inputs, revision, run_identity)` returning validated, normalized provider records. Validate C4–C6 field names `unit`, `sourceRevision`, `profile`, `toolchain`, `interfaceVersions`, `buildEntry`, `verificationEntries`, `outputs`, and `evidence` under the declared schema version. Evidence uses `check`, `profile`, `environment`, `sourceRevision`, `interfaceVersions`, and `outcome`. Bind trusted automation evidence to its workflow run and attempt, including when target-laptop results enter through a dedicated job associated with the same candidate. Accept pending supervised results only for explicitly classified physical checks. Refactor and rerun named cases. NFR6.1, NFR7.3, AC5.2.3, AC5.3.3.
- [x] **Step 3. Assemble and verify the archive.** Red: add `tests/test_release_archive.py` with successful round-trip coverage and failure cases for tampering, duplicate members, unsafe paths and links, missing link targets, and private data outside the allowlist. Green: implement `scripts/release_archive.py` with `write_archive(staging_dir, archive, release_inputs)` and `verify_archive(archive, evidence)`. Use a versioned tar.gz, one internal manifest, SHA-256 for payloads and approved links recorded by target, and an accompanying record containing archive and exact manifest digests. Stage only allowlisted ROS, simulation, ESP32-S3 firmware, and commissioning files. Build the packaged ROS install without symlink-install and verify it can relocate to a clean extracted directory. Reject reserved, duplicate, unsupported, or escaping archive members before extraction. Refactor while the tests remain green. FR10, NFR7.1–NFR7.2, AC5.2.1–AC5.2.2.
- [x] **Step 4. Integrate the release command and gate.** Red: add `tests/test_release_cli.py` covering successful integrated output, bad evidence, interrupted staging, a failed clean smoke test, and preservation of a prior validated candidate. Green: implement `scripts/amr_release.py` with `build` and `verify` subcommands. Keep private candidate staging separate from final outputs, verify before promoting the release archive and evidence as one candidate, and fail if a required record is unavailable. Run a clean-extraction ROS entry-point smoke test outside the build workspace. Bind output to an exact Git commit and reject dirty production inputs for release; fixtures may identify simulated inputs clearly. Refactor and repeat red-green checks. FR10, NFR6.1, NFR7.1, AC5.2.1–AC5.2.3.
- [x] **Step 5. Add automated verification and packaging.** Add `scripts/amr_release_checks.sh` and `.github/workflows/amr-release.yml`. Reuse the ROS 2 Lyrical, colcon, pytest/coverage, native CMake/CTest, and pinned ESP-IDF entry points. Run quick verification on changes and use a trusted release-candidate trigger for long tests and publish. Record test-first evidence and enforce the 90% branch-aware application coverage configuration. Give each independent two-hour qualification its own budget of at least 150 minutes, or provision an equivalent combined budget if serial. The verified target-laptop checks require an isolated runner for trusted candidate code, with no robot keys or production access. Bind all required software results, including C5 integrated local mapping and C6 transport endurance, to the release revision. No release artifact is produced while any required result is missing, skipped, or failed. Run the workflow and command validation, including a failed check fixture and the subsequent upload gate. FR10, NFR6.1–NFR6.2, NFR7.1–NFR7.3, AC5.3.1–AC5.3.3.
- [x] **Step 6. Document and verify delivery.** Add `docs/release-packaging.md` with exact local commands, verification against the internal manifest and supplied digests, known-good archive retention for rollback, and operator-controlled install, launch, flashing, and commissioning. Link the existing firmware instructions. Report real check outcomes and unavailable checks explicitly, including missing live-mapping evidence, ESP32-S3 target build, and supervised commissioning where they remain open. Validate the archive using fixture inputs and run assembled checks on the available environment. Use a clean extraction and make clear which commissioning checks still need physical observations. FR10, NFR6, NFR7, AC5.2.1–AC5.2.3.

## Scope and Verification Boundaries

The release verifies provider-owned behavior through C4–C6. It does not implement the live physical mapping loop. C5 integrated acceptance and C6 transport qualification are separately required. A passing fixture proves the packaging path for the fixture, while real release eligibility depends on the candidate's real evidence. Installation, firmware flashing, and hardware operation remain operator actions.

## Sources

- [Security design](../nfr-design/security-design.md)
- [Infrastructure specification](../infrastructure-design/infrastructure-specification.md)
- [CI pipeline design](../infrastructure-design/cicd-pipeline.md)
- [C4–C6 release input contracts](../../../inception/contract-design/contract-summary.md)
- [GitHub Actions limits](https://docs.github.com/en/actions/reference/limits)
- [GitHub Actions workflow artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data)

## Testing Contract

```json
{
  "version": 1,
  "methodology": "tdd",
  "source": "team",
  "ordering": "Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.",
  "scope": "mvp",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: tdd\n- **Methodology evidence**: the owner selected Q4 B and confirmed the consolidated summary. Existing test presence alone did not establish this ordering.\n- **Ordering**: Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.\n- We retain the existing 90% Python coverage floor configured in `ros2_ws/.coveragerc`, with branch measurement enabled. Its application Python and launch source set does not cover the native C++ plugin or model/configuration assets.\n- We retain relevant existing checks and verify new behavior under the active test strategy. Current tooling includes unittest/pytest, coverage.py, real ROS boundary tests, model/launch checks, and runner tests.\n- Automated build/test checks belong to the planned CI work. This discovery ran no tests, builds, or fresh coverage measurements."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Meet an 80% line-coverage floor.",
      "Run the selected tests in CI before merge."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "tdd",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Data model / database behavior - Red: write the failing tests and record the failing command output.",
      "Data model / database behavior - Green: implement only enough behavior to pass.",
      "Data model / database behavior - Refactor: improve the implementation while tests stay green.",
      "Repository / data access - Red: write the failing tests and record the failing command output.",
      "Repository / data access - Green: implement only enough behavior to pass.",
      "Repository / data access - Refactor: improve the implementation while tests stay green.",
      "Business logic - Red: write the failing tests and record the failing command output.",
      "Business logic - Green: implement only enough behavior to pass.",
      "Business logic - Refactor: improve the implementation while tests stay green.",
      "API / endpoint - Red: write the failing tests and record the failing command output.",
      "API / endpoint - Green: implement only enough behavior to pass.",
      "API / endpoint - Refactor: improve the implementation while tests stay green.",
      "Frontend behavior - Red: write the failing tests and record the failing command output.",
      "Frontend behavior - Green: implement only enough behavior to pass.",
      "Frontend behavior - Refactor: improve the implementation while tests stay green.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:b1a931a68eb8a716c8ac0c08fcb79c5e7e2c1761cf11cd62c2be3ef76bb58ed1",
  "contract_sha256": "sha256:07acca1e0b6231e699dbd424878e69a14da9337037cdbc047b7c851c7232ba32"
}
```
