# U3 Robot Integration Performance Design

## Framing, Timing, and Resource Budgets

- **NFR1.1 (2-hour sustained streaming & memory ceiling):**
  - The ESP32-S3 `RobotController` uses static pre-allocated ring buffers with fixed-width 16-byte binary UUIDs for `sessionId`, `authorizationId`, `controllerIssuedWindowId`, `connectionEpoch`, and `controllerEpoch` (network byte order / big-endian) and 256-byte control frame slots: LD14 UART RX 2 KiB, encoder/IMU sample buffer 1 KiB, control RX/TX 16 frames x 256 B = 4 KiB, telemetry TX 32 frames x 1200 B = 38.4 KiB (total <= 64 KiB SRAM, well under the 128 KiB ceiling), with zero `malloc`/`new` inside the control and watchdog loop.
  - The laptop `PhysicalRobotAdapter` polls its non-blocking UDP socket inside a dedicated `rclpy` steady-time timer (2 ms tick / `select` non-blocking drain) so frame authentication, parsing, and C1 health updates complete within 10 ms p95 under 5% single-core CPU and 128 MiB RSS.
- **NFR1.2 (startup, freshness, renewal, watchdog, and fault latency):**
  - C2 startup and 3-way C3 `hello` handshake timeout: 5.0 s (retrying `hello` every 250 ms).
  - Per-stream laptop monotonic freshness limits: `lidar` <= 500 ms (10 Hz), `wheel_feedback` <= 200 ms (50 Hz), `imu` <= 200 ms (50 Hz), `drive` <= 250 ms (20 Hz). Epoch-local `sampledAt` offset is calibrated during the 3-way `hello` RTT midpoint (`offset = laptop_rx_ns - controller_sampled_ns - rtt_ns / 2`) and refreshed monotonically on `controllerHealth` frames; until calibrated, laptop receive-clock age enforces the same freshness bounds.
  - `ControllerDriveWindow`: 2.0 s controller-local monotonic TTL, renewed by the laptop at 500 ms remaining (1.5 s elapsed). The prior window stays valid until expiry or first accepted command on the successor window; `stop` or any fault revokes all active windows immediately.
  - Controller watchdog: 250 ms timeout from last accepted fresh `drive` command; zero MKE-M18 PWM applied within <= 100 ms of expiry or fault.
  - `controllerHealth` heartbeat emitted at 10 Hz (100 ms); C1 inhibition event published within <= 50 ms of detection.

## Sources

- [U3 performance requirements](../nfr-requirements/performance-requirements.md), [tech stack](../nfr-requirements/tech-stack-decisions.md), [functional spec](../functional-design/functional-spec.md), and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
