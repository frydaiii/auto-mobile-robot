# U3 Robot Integration Scalability Design

## Isolated Bounded Queues and LD14 Sector Reassembly

- **NFR1.3 (bounded queues & control prioritization):**
  - **Control queue (strict priority):** Fixed 16-frame capacity (256 B per slot) on both ESP32-S3 and laptop for `hello_*`, `drivePermission`, `drive`, `stop`, `ack`, and `controllerHealth`. Always drained before any telemetry frame.
  - **Telemetry queue (drop-oldest on overflow):** Fixed 32-frame capacity on ESP32-S3 and 64-frame capacity on laptop (1200 B per slot) for `observation` frames.
  - **LD14 scan aggregation & reassembly:** ESP32-S3 aggregates each 10 Hz LD14 360-degree revolution into at most 2 MTU-safe (<= 1200-byte) sector datagrams carrying `(scanId, sectorIndex, totalSectors)`. `PhysicalRobotAdapter` reassembles complete scans by `scanId`, discards incomplete scans when a newer `scanId` arrives (never publishing partial scans to C1), and advances the C1 `lidar` per-stream `sequence` once per complete reassembled scan. Combined datagram rate stays <= 120 datagrams/s (20 LiDAR + 50 encoder + 50 IMU), well within the 32/64-frame queue budgets.

## Sources

- [U3 scalability requirements](../nfr-requirements/scalability-requirements.md), [performance requirements](../nfr-requirements/performance-requirements.md), [tech stack](../nfr-requirements/tech-stack-decisions.md), and [functional spec](../functional-design/functional-spec.md)
