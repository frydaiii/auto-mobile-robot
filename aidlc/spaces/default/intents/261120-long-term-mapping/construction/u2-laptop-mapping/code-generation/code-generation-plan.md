# U2 Laptop Mapping Code Generation Plan

## Summary

- Builds: Named-map persistence, autonomous simulation exploration, obstacle clearing and automatic relocalization after an explicitly selected charging interruption.
- Touches: ROS bringup policy and adapter modules, opt-in simulation launch and gate integration, map fixtures, and U2 tests.
- Tests: Five to eight cases per component plus integrated simulation, interrupted-save, fault, recovery accuracy, and target-laptop endurance checks.

## Scope and source impact

Use the existing ROS packages. New application and test files live in `ros2_ws/src/amr_bringup`. The opt-in simulator integration may require changes to `simulation_mode_gate.py`, `simulation_profile_node.py`, `simulation_profiles.launch.py`, `ros2_ws/src/amr_simulation/src/mode_profile_system.cpp`, and related focused tests. Change `setup.py`, package metadata and simulation build registration only to register required entry points or dependencies. Keep the pre-existing standalone manual launch and bumper options. C2 remains adapter-injected, with no U3 code or hardware launch required. U4 owns the release pipeline and receives C5 evidence.

The ordinary Pause and Stop paths stay stopped. The charging option is a separate pre-lift intent within the existing C7 commands. Once the operator sees charging-ready, a qualified return can start relocalization without a pose or another Resume. Disabling automatic return where no qualified provider is available preserves stopped startup. Source-sampled heartbeat expiry prevents queued positive observations from extending motion. These provisions carry the open review findings into explicit implementation and regression work.

## Implementation steps

- [x] Step 1. Verify the scoped existing gate regression and the repository Python and ROS test configuration before writing behavior. Establish the assembled baseline using the recorded Construction Verification Command after Plan Approval. Record baseline results and any pre-existing failures. NFR6.1.
- [x] Step 2. Domain-model Red. Add `test_u2_laptop_mapping_models.py` for immutable MapVersion pairs, cross-map identity rejection, one active session and matching recovery context, authorization ordering, command idempotency and expiry. Record the failing check before adding behavior. US1.1, US2.1, US4.1–US4.2.
- [x] Step 3. Domain-model Green. Add `laptop_mapping_models.py` with NamedMap (`mapId`, `displayName`, `currentVersionId`), MapVersion (`versionId`, `mapId`, `committedAt`, `coveredThrough`, `occupancySnapshot`, `resumeState`), MappingSession (`sessionId`, `mapId`, `phase`, `resumeRequired`, `faultReason`, `lastCommittedVersionId`), LiveMap (`liveMapId`, `mapId`, `occupancy`, `mappingState`, `poseEstimate`, `observationTime`), RecoveryAttempt (`attemptId`, `sessionId`, `mapId`, `startedAt`, `deadline`, `outcome`, `candidatePose`), and MotionAuthorization (`authorizationId`, `sessionId`, `issuedAt`, `expiresAt`, `authorizationState`). Use the existing C1 command and fault contracts. Run Green. BR1.1, BR2.1–BR2.2, BR4.1–BR4.3.
- [x] Step 4. Domain-model Refactor. Share validation of current identity and bounded context across consumers while preserving distinct owners and immutable committed generations. Re-run the scoped tests. BR2.1, NFR6.1.
- [x] Step 5. Map-store Red. Add `test_u2_laptop_mapping_store.py` for name isolation, checkpoint and terminal ordering, stale writers, cross-process ownership, malformed pairs, aborted publication, unflushed-write equivalence, and stopped retry. Record Red. US1.1, US1.3, US2.1–US2.2.
- [x] Step 6. Map-store Green. Add `laptop_mapping_store.py`. Implement per-map store selection, exclusive lifetime owner lock, version staging, explicit flush boundaries, paired capture validation, atomic current-generation publication and stopped validation/retry. Use the 20-second capture cadence plus 20-second publication target, the 45-second progress admission cutoff and the 60-second acceptance bound. Revoke independently of disk and protect the prior committed generation throughout. Run Green. BR1.3, BR2.1–BR2.2, NFR2.1, NFR3.1–NFR3.2.
- [x] Step 7. Map-store Refactor. Keep disk operations off the control path and centralize committed metadata handling without swallowing errors or changing the stop cutoff. Re-run exact interruption and cross-process ownership checks. NFR3.1–NFR3.2, NFR6.1.
- [x] Step 8. Backend and exploration Red. Add `test_u2_laptop_mapping_backend.py` for current-map capture, saved-map extension, live route interruption on fresh evidence, waiting with no safe path, proven exhaustion, observed clearing, and fixed walls after reload. Include a test with clean exported occupancy and stale backend state that could regenerate the obstacle. Record Red. US1.2, US2.1, US3.1–US3.2.
- [x] Step 9. Backend and exploration Green. Add `laptop_mapping_backend.py` and `laptop_mapping_planner.py`, using existing SLAM Toolbox integration as the first implementation behind the backend adapter. Keep live obstacles and persistent occupancy distinct and verify restored state never reintroduces a cleared footprint on resumed mapping. Admit clear reachable-frontier proposals through the gate and withdraw blocked ones. Compare corresponding wall edges within 0.15 m after reload. If the backend cannot meet persistence or recovery, report the measured gap and invoke the approved backend reassessment before claiming acceptance. Run Green. BR1.2, BR2.1, BR3.1–BR3.2, NFR4.1.
- [x] Step 10. Backend and exploration Refactor. Separate observation processing, occupancy updates and proposal selection. Keep blocking backend calls outside the control path. Re-run distinct obstacle avoidance and persistence checks. NFR1.2, NFR4.1, NFR6.1.
- [x] Step 11. Session, recovery and gate Red. Add `test_u2_laptop_mapping_session.py` and extend `test_simulation_mode_gate.py` for terminal saves, cancelled pending returns before freshness, late match after Stop, cancellation while arming, ordinary Stop versus charging opt-in, second lift, delayed support samples, ambiguity, fault superseding explicit resume and unexpected authorization expiry while the drive is still valid. Record Red. US1.3, US4.1–US4.2, C1.
- [x] Step 12. Session, recovery and gate Green. Add `laptop_mapping_session.py` and `laptop_mapping_recovery.py`. Implement one ordered session generation, charging interruption token (`profileEpoch`, `sessionId`, `mapId`, `transitionGeneration`), and support observation (`supportRevision`, `sequence`, `sampledAt`, current support state) from the approved NFR and infrastructure design. Acknowledge requests independently of terminal results. Require single-use current return evidence and live placement through matching, arming and support-based forwarding. Use the earlier of mapped source age and receipt age for support expiry. Rotate eligibility and revoke before acknowledging Pause or Stop. Preserve the fault latch and explicit-resume path. Repair the expiry-first case in the existing `simulation_mode_gate.py` and keep U1 manual and bumper behavior. Apply a current reliable pose before requesting fresh permission. Run Green. BR1.3, BR4.1–BR4.3, NFR5.1–NFR5.3, NFR7.2–NFR7.5, C1.
- [x] Step 13. Session, recovery and gate Refactor. Keep gate revocation and timed health independent of the map worker and optional reporting. Rerun the generation, chronology, expiry-first and replay regressions. NFR6.1, NFR7.2–NFR7.5.
- [x] Step 14. Operator and profile Red. Add `test_u2_laptop_mapping_profile.py` for legacy C7 requests, unsupported requested charging intent, accepted charging intent without ready status, separate charging-ready, unauthorized local callers, legacy C2 injection with no provider, failed startup, and offline operator/RViz status. Exercise deterministic fixture and trusted simulator return evidence without passing simulator pose to the mapper. Record Red. US1.1–US1.3, US4.1–US4.2, C2, C7.
- [x] Step 15. Operator and profile Green. Add `laptop_mapping_node.py`, `laptop_mapping_operator.py`, `laptop_mapping.launch.py` and `laptop_mapping.yaml`. Extend `setup.py` and package metadata for entry points and dependencies. Wire private coordinator and actuator capabilities into the existing opt-in simulation profile and the native simulation system only as needed for this boundary. Retain the previous operator and manual simulation commands. Use additive C7 1.1 optional `chargingIntent` on Pause or Stop, default false. Confirm support before sending the option and reject or report unsupported charging with no token. Older callers' ordinary operations never opt in. Distinguish accepted intent from charging-ready after durable stopped eligibility in the status interface. Use optional C2 local profile composition for qualified support and keep unsupported profiles stopped. Keep raw simulator truth out of mapper and operator control paths. Run Green. NFR5.3, NFR7.1–NFR7.7, C1, C2, C7.
- [x] Step 16. Operator and profile Refactor. Reuse shared boundary validation and launch helpers where appropriate. Exercise old and current client/service combinations and assert the private gate admits one output writer. Re-run targeted boundary and existing manual regressions. NFR6.1, NFR7.1–NFR7.4.
- [x] Step 17. Integrated acceptance Red. Add `test_u2_laptop_mapping_integration.py` and version-controlled simulation fixture assets/config for named maps, manual charging return, independent open and tighter-clearance pose truth, ambiguity, temporary obstacles and interrupted saves. Capture expected failures before completing the corresponding integration or environment wiring. US1.1–US4.2.
- [x] Step 18. Integrated acceptance Green and Refactor. Compose profile, fixture interfaces and status evidence in the dedicated simulation launch, then rerun at normal and fault timing boundaries. Prove both distinctive cases meet frozen errors and resume in 60 seconds, ambiguity remains stopped, heartbeat source expiry wins when delivery is delayed, and an ordinary Stop never opts in. Prove obstacle avoidance and durable clearance separately. Preserve the existing manual launch behavior. Run the assembled suite and the approved coverage command without changing the floor. C1, C2, C5, C7, NFR1.1, NFR2.1, NFR3.1, NFR4.1, NFR5.1–NFR5.3, NFR6.1.
- [x] Step 19. Verify and hand off. Record examined source revision, profile, fixture versions, elapsed metrics and commands. Supply C5 integrated-mapping evidence with separately named `laptop-endurance` and `laptop-recovery-pose` results for the same release revision. Missing or failed required software verification blocks release. Record any physical commissioning separately. Write the code summary with scope, known gaps and operator entry points, generate traceability to actual source and tests, and record every claimed application change in the source manifest before review. C5, NFR1.1, NFR5.1–NFR5.2, NFR6.1.

## Sources

- [U2 functional design](../functional-design/functional-spec.md), [entities](../functional-design/entities.md), and [rules](../functional-design/rules.md)
- [U2 NFR requirements decisions](../nfr-requirements/nfr-requirements-questions.md), [performance design](../nfr-design/performance-design.md), [security design](../nfr-design/security-design.md), and [reliability design](../nfr-design/reliability-design.md)
- [Infrastructure specification](../infrastructure-design/infrastructure-specification.md), [release integration](../infrastructure-design/cicd-pipeline.md), and [monitoring design](../infrastructure-design/monitoring-design.md)
- [NFR design review](../nfr-design/reviews/review-02.md), [infrastructure review](../infrastructure-design/reviews/review-02.md), and [functional review](../functional-design/reviews/review-02.md)
- [Story map](../../../inception/units-generation/unit-of-work-story-map.md), [requirements](../../../inception/requirements-analysis/requirements.md), and [contracts C1, C2, C5 and C7](../../../inception/contract-design/contract-summary.md)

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
