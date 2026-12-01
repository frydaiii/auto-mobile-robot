# U3 Robot Integration Reliability Design

## Independent Local Stopping, UDP Ack/Retry, Fault Latching, and Verification

- **NFR7.4 (fail-safe stop, UDP ack/retry, transient loss tolerance, and reconnect latch):**
  - `RobotController` boots in `driveState=stopped` with MKE-M18 PWM pinned to zero. A single dropped telemetry UDP packet is tolerated while the stream remains inside its freshness bound (`lidar` 500 ms, `wheel_feedback`/`imu` 200 ms).
  - **UDP control ack/retry policy:**
    - `drivePermission`: laptop retries every 50 ms up to 6 attempts (300 ms total, fitting inside the 500 ms renewal lead window) until matching `ack(requestSeq, controllerIssuedWindowId)` arrives. Controller treats duplicate `(sessionId, authorizationId, requestSeq)` idempotently and returns the same `controllerIssuedWindowId`.
    - `stop`: laptop retries every 20 ms up to 5 attempts (100 ms total) until `ack(requestSeq)` arrives; controller handles duplicate `stop` idempotently (keeping all windows revoked and MKE-M18 PWM at zero). Even if all UDP `stop` frames are lost, the 250 ms controller watchdog stops MKE-M18 outputs independently.
  - Hard link-drop inhibition triggers immediately if any required stream exceeds its freshness bound or 3 consecutive `controllerHealth` heartbeats (300 ms) are missed.
  - Reconnect attempts use bounded exponential backoff (`250 ms -> 500 ms -> 1000 ms -> 2000 ms` cap), authenticate via fresh 3-way `hello`, mint a fresh `connectionEpoch`, invalidate all prior `ControllerDriveWindow` instances, and preserve the laptop `gateEpoch` `inhibited` state and `unresolvedEvents` until exact `(gateEpoch, faultId)` acknowledgement and explicit U2 resume.
  - `sourceEpoch` on C1 maps to `connectionEpoch` so per-stream sequence numbers reset cleanly on each new authenticated connection without causing false sequence rejections.
- **NFR6.1 (TDD and dual-language verification):**
  - Python laptop adapter, C3 binary codec, and physical-profile composition are developed test-first under pytest with `ros2_ws/.coveragerc` (>= 90% branch+line coverage).
  - ESP32-S3 `RobotController` C++17 core state machine (framing, HMAC check, window/watchdog expiry, zero-PWM stop) is compiled and unit-tested on the host via CMake/ctest alongside `colcon test`.

## Sources

- [U3 reliability requirements](../nfr-requirements/reliability-requirements.md), [performance requirements](../nfr-requirements/performance-requirements.md), [tech stack](../nfr-requirements/tech-stack-decisions.md), [functional spec](../functional-design/functional-spec.md), and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
