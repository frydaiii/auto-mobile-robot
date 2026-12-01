# U3 Robot Integration Performance Requirements

## Requirements

| ID | Requirement | Target / Bound | Verification | Source |
| --- | --- | --- | --- | --- |
| NFR1.1 | Sustain physical sensor acquisition and WiFi forwarding (LD14 LiDAR, wheel encoders, MPU6050 IMU) continuously for a 2-hour mapping session within bounded ESP32-S3 and laptop resource envelopes. | 2-hour continuous stream cadence; ESP32-S3 static SRAM <= 128 KiB with zero dynamic heap allocation in the motor-control/watchdog loop; laptop adapter <= 5% single-core CPU and <= 128 MiB RSS | Software-fixture sustained-load soak test; physical-robot commissioning recorded separately | NFR1, FR9, [functional-spec.md](../functional-design/functional-spec.md) |
| NFR1.2 | Enforce concrete startup, freshness, window-renewal, watchdog, and fault-notification timing bounds on both laptop adapter and ESP32-S3 controller. | C2 startup/handshake timeout <= 5 s; freshness bounds: `lidar` <= 500 ms (10 Hz), `wheel_feedback` <= 200 ms (50 Hz), `imu` <= 200 ms (50 Hz), `drive` command <= 250 ms (20 Hz); `ControllerDriveWindow` duration 2.0 s with renewal lead time 500 ms; controller watchdog expiry 250 ms with zero MKE-M18 PWM within <= 100 ms of expiry or fault; `controllerHealth` cadence 10 Hz (100 ms); C1 inhibition event notification <= 50 ms from detection | Software-fixture monotonic-clock timing tests; supervised physical stopping measurement | NFR1, FR7, [rules.md](../functional-design/rules.md) |

## Resource and Latency Budgets

- **ESP32-S3 acquisition & transport:** Fixed-size static ring buffers for LD14 UART frames, encoder quadrature ticks, and MPU6050 I2C reads; zero dynamic allocation in the motor-control and watchdog loop.
- **Laptop physical adapter:** Non-blocking UDP socket I/O with monotonic deadline checks; frame authentication, parsing, and C1 health updates complete within 10 ms p95 on the target laptop.

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
