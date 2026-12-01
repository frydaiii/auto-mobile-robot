# U3 Robot Integration Scalability Requirements

## Requirements

| ID | Requirement | Target / Bound | Verification | Source |
| --- | --- | --- | --- | --- |
| NFR1.3 | Support single-robot, single-operator local mapping sessions with bounded message rates across LD14 LiDAR (up to 10 Hz), wheel encoders (up to 50 Hz), IMU (up to 50 Hz), and drive commands (up to 20 Hz) using isolated, fixed-capacity queues so telemetry bursts cannot starve control or stop frames. | Separate control queue (`hello`, `drivePermission`, `drive`, `stop`, `controllerHealth`: 16 frames max, strict priority) and telemetry queue (`observation`: 32 frames max on ESP32-S3, 64 frames max on laptop, drop-oldest on overflow) | Software-fixture telemetry-burst and control-priority test | NFR1, FR9, [functional-spec.md](../functional-design/functional-spec.md) |

## Capacity Notes

- Multi-robot fleet scaling and cloud telemetry ingestion are explicitly out of scope per [requirements.md](../../../inception/requirements-analysis/requirements.md).
- Separate control and telemetry queues guarantee that 110 Hz combined sensor bursts cannot evict or delay `stop`, `drive`, or `controllerHealth` frames.

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
