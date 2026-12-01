# U1 Simulation Adapters Code Generation Plan

## Summary

- Builds: Shared robot observations and test fixture, switchable simulation with stopped handover and fault-aware resume, and receiver-side stop enforcement.
- Touches: ROS bringup, simulation plugin and model wiring, and U1 test files. Existing standalone manual launch and its behavior are retained.
- Tests: Five to eight focused cases per component, ROS and Gazebo integration checks, existing regressions, and target-laptop timing and gate-stall checks.

## Scope and source impact

U1 implements the adapter, deterministic fixture, and mode-enabled simulation host. U2 will supply the real mapping-session coordinator and autonomous proposals. Use the fixture for U1 end-to-end checks. U3 owns physical transport. U4 owns repository CI and release automation.

| Workspace source | Planned change and impact |
| --- | --- |
| `ros2_ws/src/amr_bringup/amr_bringup/simulation_adapter.py`, `simulation_fixture.py` | Shared observations, health, robot adapter and deterministic fixture consumed by U2 and reusable in U3 conformance. |
| `ros2_ws/src/amr_bringup/amr_bringup/simulation_mode_gate.py`, `simulation_profile_node.py`, `simulation_operator.py` | Local switch/resume authority, scoped drive admission, status and ROS/IPC boundary. New profile only. |
| `ros2_ws/src/amr_bringup/launch/simulation_profiles.launch.py`, `ros2_ws/src/amr_bringup/setup.py`, `ros2_ws/src/amr_bringup/package.xml` | Register and install the mode-enabled profile and entry points. Existing launch needs no edit. Change manifest dependencies only when required by a named boundary. |
| `ros2_ws/src/amr_simulation/src/mode_profile_system.cpp`, `ros2_ws/src/amr_simulation/CMakeLists.txt`, `ros2_ws/src/amr_simulation/package.xml`, `ros2_ws/src/amr_description/urdf/amr.urdf.xacro` | Add and wire the acquisition/actuator receiver in the opt-in model branch. The shared model and native build are necessary changes. Default model and native bumper plugin stay on their existing path. |
| `ros2_ws/src/amr_bringup/test/test_simulation_adapter.py`, `test_simulation_mode_gate.py`, `test_simulation_profile.py` in the same test directory | Add fixture, policy, profile, build/evidence, and live boundary tests to the existing runner. No coverage exclusion or threshold change. |

## Implementation steps

- [x] Step 1. Verify runner and baseline. Verify the existing target environment and run the exact unit command with the existing matching files, then run the approved repository-wide Construction verification command before modifying application files. Record results and any existing failures. Confirm the current model's drive output and acquisition paths that the opt-in profile must replace or wrap. NFR6.1, C1.
- [x] Step 2. Observation and fixture Red. Add `test_simulation_adapter.py` with failing cases for accepted data, malformed or unavailable samples, same-stream duplicate/out-of-order sequences, old epoch, queued capture through pause or rate change, reset, and expiry equality. Use an injected steady clock and deterministic fixtures. Record Red. US1.2, US3.1, BR1.1, NFR7.4–7.5.
- [x] Step 3. Observation and fixture Green. Implement `simulation_adapter.py` and `simulation_fixture.py`. Define Observation fields `sourceEpoch`, `stream`, `sequence`, `sampledAt`, `frameId`, `payload` and acquisition-side steady timestamp, with typed LiDAR, wheel and IMU payloads. Use an explicit per-stream health status and last accepted sample, and the age-adjusted steady deadline. Export the deterministic test adapter as a separate C4 input to U4. Run Green. US1.2, US3.1, BR1.1, NFR7.4–7.5, C1, C4.
- [x] Step 4. Observation and fixture Refactor. Consolidate validation and time-bound checks without changing their behavior. Keep adapter policy independent of ROS. Re-run Green. BR1.1, NFR6.1.
- [x] Step 5. Gate policy Red. In `test_simulation_mode_gate.py` cover selected-source admission, stale drive after switching away and back, stopped confirmation before two seconds and failure at the deadline, intentional stop versus unexpected control loss, delayed fault delivery and acknowledgement, same-ID newer fault before resume commit, and gate restart. Record Red. US1.2, US3.1, BR1.2–BR1.4, NFR7.1–7.6.
- [x] Step 6. Gate policy Green. Implement `simulation_mode_gate.py`: GateState (`gateEpoch`, `modeGeneration`, mode, forwarding state, active fault and latch), ModeDriveAdmission (epoch, generation, source mode, sequence and expiry), and FaultEvent (epoch, ID, revision, cause, detection time and optional session). Implement C1 state read, exact acknowledgement, resume request and result with request/session/authorization identity and replay handling. Zero output on stopped, switch-failed and inhibited transitions. Preserve separate simulation and U2 responsibilities. Run Green. BR1.2–BR1.4, NFR7.1–7.6, C1.
- [x] Step 7. Gate policy Refactor. Keep one serialized state transition path for drive, mode switch, feedback expiry and resume. Re-run Green and retain the fault-versus-acknowledgement checks. BR1.2–BR1.4, NFR6.1.
- [x] Step 8. Boundary Red. Add failing cases in `test_simulation_profile.py` for launch and install isolation, trusted acquisition timestamps from each live source, unauthorized caller on the correct endpoint, stale input on the actual receiving path, actuator lease expiry during kill/stall, receiver-exclusive gate replacement with an older instance recovering, and existing manual/bumper behavior. Retain loaded measurement cases including stationary confirmation success and timeout. Record Red. US1.2, US3.1, BR1.1–BR1.4, NFR7.1–7.6.
- [x] Step 9. Boundary Green. Implement the profile node, operator CLI, launch/registration and the opt-in simulation plugin and model wiring. Bind command sources at composition, check local operator credentials on the switch boundary, and use a separate trusted coordinator channel. Acquire each stream's sample-bound steady capture stamp before queueing. The receiver accepts only an exclusively granted current binding; replacement invalidates the previous instance before the new one can send nonzero leases. Retain one actuator drive path and measure the full 100 ms budget from gate stall/crash injection or earlier input expiry/detection through receiver zero application. Reserve part of the budget for receiver scheduling by setting a shorter lease limit, and enforce expiry before actuation including resumed simulation. Test the complete opt-in profile with the fixture. If a real acquisition/receiver boundary cannot meet its requirement, leave autonomous drive inhibited and report the failure. US1.2, US3.1, BR1.1–BR1.4, NFR7.1–7.6.
- [x] Step 10. Boundary Refactor. Check that profile selection creates only one actuator writer. Re-run the new integration cases and manual regressions. Preserve existing test configuration and fail floors. NFR6.1, C1.
- [x] Step 11. Verification, evidence and handoff. Run the scoped and assembled checks. Run timing under representative target-laptop load when that environment is available. Record test revision, profile, toolchain, digests of the simulation adapter and deterministic test adapter, clean-build identity, pass/fail and elapsed times measured from the injected fault through applied zero. A missing, mismatched or failing timing result leaves acceptance pending. Document new entry points and limits in the code summary, list claimed source paths, and map the stories, rules and NFRs to actual code or tests. NFR6.1, NFR7.2, NFR7.5, C4.

## Sources

- [Functional design](../functional-design/functional-spec.md), [data model](../functional-design/entities.md) and [rules](../functional-design/rules.md)
- [Detailed requirements](../nfr-requirements/security-requirements.md), [NFR design](../nfr-design/security-design.md) and [infrastructure design](../infrastructure-design/cicd-pipeline.md)
- [NFR design review](../nfr-design/reviews/review-02.md) and [infrastructure review](../infrastructure-design/reviews/review-01.md)
- [Unit assignment](../../../inception/units-generation/unit-of-work-story-map.md), [contracts C1 and C4](../../../inception/contract-design/contract-summary.md)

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
  "input_sha256": "sha256:58eeee95e01c9b41f55364ac457e4a06e343b2cf936f01e80cb6e7f0a1303029",
  "contract_sha256": "sha256:adb6e611c3c375589d803597a242a515cb598bb719331c4ca47afe797e742ad9"
}
```
