# U3 Robot Integration Code Summary

## Implementation

| Area | Implementation |
| --- | --- |
| Physical profile | `physical_mapping_node.py`, `physical_mapping.launch.py`, and the package entry point compose the live C3 adapter and C1 gate through U2's C2 interface. The generic laptop entry point rejects physical startup and points operators to the physical profile. |
| Laptop link | `physical_link.py` and `physical_robot_adapter.py` implement authenticated framing, per-stream freshness, bounded queues, retained fault events and exact acknowledgement, stop/retry, and the 2 ms steady poll. The laptop uses the authenticated controller expiry in permission acknowledgements to renew windows without accumulating retry delay. The gate rejects new authority while an authenticated heartbeat reports a controller output fault, even if required observations are fresh. |
| Firmware | `firmware/esp32_robot_controller/` contains the ESP-IDF target, host-portable codec and controller, LD14, wheel and MPU6050 acquisition, MKE-M18 I²C output, and host fixture. The independent controller watchdog and motor driver's time-limited requests bound stale output. The default image has zero permitted duty. |
| Commissioning | The firmware commissioning instructions cover the selected dedicated local network, local NVS and laptop key setup, stopped startup, and supervised checks. `commissioning_evidence.py` records the C6 source revision, interface versions, outcome and environment separately. |

[Source manifest](source-manifest.json) · [Traceability](traceability.json)

## Verification

| Check | Evidence |
| --- | --- |
| Test-first ordering | Runner probes observed intentional pytest and CTest failures. Codec, controller, acquisition, Python adapter, profile and evidence fixtures were added before their production modules. The initial acquisition test failed to assemble a full scan after a CRC error. The parser fix made the case pass. The native link fixture reproduced late command acceptance and renewal drift before the controller-local deadline and acknowledgement changes. |
| Native host | CMake built the C++17 host target, and CTest passed all three groups for codec, controller and acquisition. `rejects_unauthorized_motion_when_renewal_is_reordered` covers the prior failure: a retry for the current authority can arrive after newer drive traffic and obtain the successor window without lowering the drive and stop sequence fence. It also verifies idempotence and rejection after a stop. |
| ESP32-S3 target | A prior ESP-IDF v5.5.5 build with Xtensa GCC 14.2.0 produced a 790,480-byte image. SHA-256 `1a5cc11a9fbbcabffecb29b3a6fdd78aec534dbba4414d76ec01dfc320d7f844`. A target rebuild for the endurance candidate remains unverified. |
| ROS entry point | A fresh isolated `amr_bringup` build succeeded. `ros2 run amr_bringup physical_mapping --help` and `ros2 launch amr_bringup physical_mapping.launch.py --show-args` resolved the installed entry points. |
| Operator resume | With fresh required observations and an active controller output fault, the Unix operator request initially accepted Resume. The gate change made it reject the request before sending permission. An invalid pose keeps the gate stopped during recovery, and a failed map save rejects Resume while the save remains unresolved. The native controller fixture verifies that fresh traffic after a reconnect does not clear the latch and that only explicit Resume produces a new authority and admits renewed drive. The scoped suite reported 61 passed and 1 deselected. |
| Assembled verification | The recorded command passed both repository unittest cases, built all three ROS packages, and reported 167 pytest passes and 3 skips. Branch-aware application coverage was 93.03% against the 90% floor. Two Gazebo cases and the separately selected endurance test were skipped in this suite. |
| Two-hour software fixture, first run | Failed sustained drive admission. The controller did not acknowledge a renewal and the gate stayed inhibited. The fixture recorded 4,329 of 144,001 admissions, 864,002 datagrams, 0.3 ms p95, 1.798% adapter CPU, 104.09 MiB process RSS and 46,080 B of controller buffers. |
| Two-hour software fixture, candidate run | Started 2026-11-30 14:53:41 ICT on Ubuntu 26.04.1 LTS, Linux 7.0.0-43, x86-64 AMD Ryzen 7 8745HS, ROS 2 Lyrical. The workload uses 10 Hz LiDAR split into two datagrams per scan, 50 Hz each for wheel and IMU, and 20 Hz drive attempts. Candidate claimed-source digest `27009bbff9e27b4cd4068e3c88e95d7ab614732ce670795b6a6c0556047d0c81` is SHA-256 over the sorted compact JSON array of `[path, content SHA-256]` entries. Host controller executable SHA-256 `ce1009a0bebef3a8f15212696261672869ec8b0304c722863c5dcf97fc1754ee`. Passed in 7,200.49 s. The measured workload ran for 7,200.000 s and recorded 864,002 datagrams, 144,001 of 144,001 drive admissions, 0.3 ms p95 processing latency, 1.864% adapter CPU, 3.028% process CPU, 105.77 MiB peak RSS, and 46,080 B of controller buffers. |

## Acceptance limits

- C6 physical Wi-Fi, actual sensor timing, wheel output and hardware stopping require supervised commissioning. The target image was compiled with motion disabled and has not been flashed or run on a robot.
- Autonomous physical mapping remains open against FR1, FR3–FR6 and the mapping part of NFR1. `PhysicalRuntime.poll` receives C1 LiDAR, wheel and IMU observations and hands control to U2's `LaptopMappingService.step_once`. That tick polls operator IPC, the return provider and the coordinator. `SlamToolboxBackendAdapter.apply_observation` still needs a production source of localized poses and occupancy updates. The existing ROS SLAM Toolbox integration in `mapping.launch.py` runs on simulated scan and TF inputs. The physical profile has no corresponding scan and odometry/TF bridge. The tick also has no call to `ExplorationPlanner.propose` or path to submit a resulting command through the coordinator and physical gate. The physical link and resume fixtures exercise transport and gated authority. They supply no evidence of autonomous map growth, obstacle handling, durable progress, or relocalization from the live physical input path.
- The MKE-M18 firmware binding uses the vendor's time-limited I²C motor commands and stop commands. The documented baud rate for the LD14 is 115200. The software fixture tests the design's 10 Hz LiDAR workload.

## Sources

- [Approved test instructions](unit-test-instructions.md)
- [Infrastructure and commissioning design](../infrastructure-design/infrastructure-specification.md)
- [C1–C3 and C6 contracts](../../../inception/contract-design/contract-summary.md)
