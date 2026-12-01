# U3 Robot Integration Code Generation Plan

## Summary

- Builds: Offline physical mapping profile, authenticated laptop-to-ESP32-S3 link, and controller-local motion stopping.
- Touches: `ros2_ws/src/amr_bringup/` and `firmware/esp32_robot_controller/`.
- Tests: Five to eight tests per component, plus physical-profile and physical-link integration fixtures and a two-hour software workload.

## Implementation

- [x] **Step 1. Establish the test runners.** Verify existing pytest and ROS 2 prerequisites. Add the new firmware host CMake and CTest targets, shared wire vectors, and the pytest test file layout in the test instructions. Prove both runners discover a deliberately failing case before implementing behavior. Record per-slice Red and Green commands and results in the build evidence. FR10, NFR6.1, US5.1.
- [x] **Step 2. Develop the C3 codec and peer session.** Red: add paired Python and C++ tests for the same golden bytes, wrong length/version/key, truncated and oversized frames, changed epoch, delayed or out-of-order frames, and incomplete or replayed handshakes. Green: implement `physical_link.py` and the matching firmware codec, the 24-byte frame header (`protocolVersion`, `messageKind`, `flags`, `payloadLen`, `connectionEpoch`, `sequence`), typed payload and authentication tag, and the three-message handshake. Bind `PhysicalLinkSession` fields `connectionEpoch`, `gateEpoch`, `peerIdentity`, `protocolVersion`, `linkState`, `requiredStreams`, and `faultCause` to C1–C3 and BR1.1/BR2.3. Share the byte-level vectors across implementations. Refactor and rerun both codec suites. US5.1, AC5.1.1, FR9, NFR7.1–NFR7.3.
- [x] **Step 3. Develop the portable controller core.** Red: test stopped startup, compatible activation, bounded permission renewal and duplicate request handling, rejection of wrong epochs or old commands, independent watchdog, local input faults, zero output and reconnect. Green: implement `ControllerDriveWindow` with `controllerIssuedWindowId`, `connectionEpoch`, `sessionId`, `authorizationId`, `lastAcceptedDriveSequence`, `expiresAt`, and `windowState`; implement `ControllerHealthSnapshot` with `connectionEpoch`, `controllerEpoch`, `moduleHealth`, `driveState`, and `cause`. Drive admission and revocation use the controller's monotonic clock. Delayed/repeated drive cannot extend a watchdog or window. Refactor with controller tests green. US4.2, US5.1, AC4.2.1–AC4.2.2, AC5.1.2–AC5.1.3, BR2.1–BR2.3, NFR1.2, NFR7.4.
- [x] **Step 4. Develop firmware acquisition and target bindings.** Red: use fake peripherals to test LD14 scan assembly, partial/invalid input, signed encoder conversion, MPU6050 samples, bounded queues, control priority, and fail-safe output when input or initialization fails. Green: implement `PhysicalObservationFrame` with `connectionEpoch`, `stream`, `sequence`, `sampledAt`, `frameId`, and typed `payload`. Connect the tested core to ESP32-S3 UART, encoder inputs, I2C, local Wi-Fi/NVS, and the existing hardware's motor control interface. Keep PWM zero during initialization and on any required peripheral fault. Use documented hardware settings and validated commissioning configuration for installation-specific values. Pin the ESP-IDF target build, keep deterministic host GPIO substitutes, and build an ESP32-S3 image without flashing. Refactor with the host suite green. US5.1, AC5.1.1–AC5.1.3, BR1.2, BR2.2, NFR1.1–NFR1.3.
- [x] **Step 5. Develop the laptop adapter and gate.** Red: test fresh, missing, invalid, stale and out-of-order observation handling, scan reassembly, epoch reset, exact acknowledgement and resync, stale commands and reconnect without motion. Green: implement `physical_robot_adapter.py` as the C1 boundary, mapping age and source sequence to C1 health. Use the 2 ms poll cadence, bounded queues, and local monotonic timing in the NFR design. Bind `PhysicalInhibitionEvent` fields `gateEpoch`, `faultId`, `sessionId`, `cause`, `detectedAt`, and `acknowledged` and retain unresolved events until exact acknowledgement. Bridge C1 drive to C3 permission renewal, stop and ack/retry. Test that transient packet loss within freshness bounds does not imply hard link loss. Refactor while the adapter and core tests stay green. US4.2, US5.1, AC4.2.1–AC4.2.3, AC5.1.1–AC5.1.2, BR1.2, BR2.1–BR2.3, NFR1.1–NFR1.3, NFR7.1–NFR7.5.
- [x] **Step 6. Develop physical launch and U2 composition.** Red: add tests for missing adapter, invalid permissions/config, incompatible peer, handshake timeout, stopped startup and shutdown, and rejected resume with unresolved fault, invalid pose or failed map state. Green: add `physical_mapping_node.py`, `physical_mapping.launch.py`, and an uncredentialed settings template. Update `setup.py` to register the executable. Change `laptop_mapping_node.py` only as needed to accept the real physical gate through its existing injection point and prevent its generic CLI from launching a placeholder physical adapter. Keep simulation as a separately buildable entry point and physical charging return disabled. Refactor with C2 tests and existing simulation behavior passing. US4.2, US5.1, AC4.2.3, AC5.1.1–AC5.1.2, BR1.1, BR2.3, NFR7.1, NFR7.3.
- [x] **Step 7. Verify integration and prepare C6 inputs.** Red: add executable fixture expectations for combined C2 startup and C3 traffic, delayed/duplicated deliveries, independent watchdog timing, stopped reconnect, and explicit resume. Add test coverage for `CommissioningRecord` fields `recordId`, `check`, `profile`, `environment`, `sourceRevision`, `interfaceVersions`, and `outcome`. Green: supply those fixtures and revision-bound evidence, the target build entry, and operator commissioning instructions. Separately verify the two-hour mixed workload against the specified laptop CPU/RSS/latency and controller buffer budgets before C6 acceptance. Report unavailable checks as such. For onsite setup, join both peers to the dedicated access point with its uplink disconnected, check peer reachability, and then verify the C3 handshake while stopped. Keep physical Wi-Fi, sensor timing, motor drive and stopping evidence pending supervised commissioning. Refactor fixture code and rerun the scoped checks. US4.2, US5.1, AC4.2.1–AC4.2.3, AC5.1.1–AC5.1.3, BR3.1, NFR1.1, NFR6.1, NFR7.4–NFR7.5.

## Sources

- [Functional spec](../functional-design/functional-spec.md), [rules](../functional-design/rules.md), and [entities](../functional-design/entities.md)
- [Performance design](../nfr-design/performance-design.md), [security design](../nfr-design/security-design.md), and [reliability design](../nfr-design/reliability-design.md)
- [Infrastructure specification](../infrastructure-design/infrastructure-specification.md), [monitoring](../infrastructure-design/monitoring-design.md), and [CI/CD](../infrastructure-design/cicd-pipeline.md)
- [Contracts](../../../inception/contract-design/contract-summary.md) and [user stories](../../../inception/user-stories/stories.md)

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
