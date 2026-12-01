# U3 Robot Integration Reliability Requirements

## Requirements

| ID | Requirement | Target / Bound | Verification | Source |
| --- | --- | --- | --- | --- |
| NFR6.1 | Develop U3 laptop adapter, protocol logic, and ESP32-S3 controller state machine via strict TDD, retaining the repository's 90% application Python line+branch coverage floor (`ros2_ws/.coveragerc`), adding host-compiled C++17 unit tests for `RobotController`, and keeping U1/U2 regressions green. | >= 90% Python branch+line coverage; 100% passing host-compiled C++17 `RobotController` unit tests and firmware syntax/build check; 0 regressions in U1/U2 tests | `colcon build`, `colcon test`, `coverage report`, and C++17 host test runner | NFR6, [technology-stack.md](../../../../../codekb/auto-mobile-robot/technology-stack.md) |
| NFR7.4 | Guarantee fail-safe stopped startup, independent controller-local stopping on WiFi/command loss, deterministic transient-loss vs. link-drop thresholds, bounded reconnect backoff, and persistent fault latching across reconnections until exact `(gateEpoch, faultId)` acknowledgement and explicit U2 resume. | Safe default `stopped`; tolerate single dropped telemetry UDP packet while stream stays within freshness bound; inhibit immediately once any required stream exceeds freshness bound or 3 consecutive `controllerHealth` heartbeats (300 ms) are missed; reconnect exponential backoff 250 ms → 500 ms → 1 s → 2 s cap; 0 automatic motion resumes after fault | Physical-link and physical-profile fault-injection fixtures; supervised hardware commissioning recorded separately | FR7, NFR7, BR2.1–BR2.3, [rules.md](../functional-design/rules.md) |

## Graceful Degradation and Recovery

- **WiFi drop or packet loss:** Controller stops MKE-M18 outputs within watchdog bound (250 ms timeout + <= 100 ms cutoff); laptop latches `inhibited` and retains `unresolvedEvents` across reconnects.
- **ESP32-S3 reboot:** Boots with motor outputs disabled (`stopped`), mints a fresh `controllerEpoch`, and rejects any stale `connectionEpoch` or `controllerIssuedWindowId`.

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
