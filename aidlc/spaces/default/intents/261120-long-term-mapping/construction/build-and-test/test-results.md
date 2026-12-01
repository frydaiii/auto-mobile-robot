# Build and Test Results

## Commands and Outcomes

| Check | Result |
| --- | --- |
| Recorded Construction Verification Command | Exit 0. 34 repository unittest passed (0.089 s). All three ROS packages (`amr_description`, `amr_simulation`, `amr_bringup`) built and tested via `colcon test` with 0 failures. Direct coverage run: 182 passed, 4 skipped (9.81 s). Application branch coverage: 93.14% (3,260 stmts, 996 branches) against the unchanged 90% floor (`ros2_ws/.coveragerc`). |
| U1 scoped simulation | Exit 0. 56 passed, 2 skipped, 128 deselected in 2.00 s. |
| U2 focused model, map store, backend, session and gate | Exit 0. 37 passed in 1.33 s. |
| U2 ROS profile and integration | Exit 0. 10 passed in 0.83 s. |
| U2 live acceptance fast suite (`test_u2_laptop_mapping_live_acceptance.py -k "not two_hour"`) | Exit 0. 6 passed, 1 deselected in 4.29 s. Verified live ROS 2 `slam_toolbox` (`online_async_launch.py`) pipeline and gated drive, 3 restart cycles + named-map isolation, separate obstacle avoidance and persistent clearing, open/tight/ambiguous scan-to-map relocalization and ordinary stop, crash durability + U3 adapter parity, and 100 m² simulated workload + periodic checkpointing + client-latency bounds. |
| U3 Python link, adapter and commissioning | Exit 0. 41 passed in 0.38 s. |
| U3 native controller, codec and acquisition | Exit 0. CMake host build and 3/3 CTest groups (`u3_codec`, `u3_controller`, `u3_acquisition`) passed in 0.01 s. |
| U3 ROS composition and profile | Exit 0. 43 passed, 1 endurance case deselected in 2.68 s. |
| U3 two-hour transport software endurance (prior unchanged U3 source run) | Exit 0. One passed in 7,200.49 s. Measured workload 7,200.002 s, 864,002 datagrams, 144,001/144,001 drive admissions, 0.3 ms p95, 1.836% adapter CPU, 2.978% process CPU, 105.05 MiB peak RSS, and 46,080 B controller buffers. |
| U4 focused release tests | Exit 0. 32 passed in 0.076 s. |
| C4 live simulation diagnostics (`ROS_DOMAIN_ID=179`) | Exit 0. 17 shared conformance checks (0.38 s), 3 live profile/manual checks (8.70 s), and 2 bumper/receiver-stop checks (4.53 s) passed. |
| C5 release qualification (`ROS_DOMAIN_ID=180`) | Exit 1. `test_u2_laptop_mapping_live_acceptance.py` is present; `build_host` (3/3 CTest), `build_ros` (3 packages), and `coverage` (182 passed, 4 skipped, 93.14% branch coverage) all passed. Failed at offline namespace isolation: `unshare: write failed /proc/self/uid_map: Operation not permitted` (`kernel.apparmor_restrict_unprivileged_userns = 1`). Full 7,200 s (two-hour) offline target-laptop endurance (`test_c5_two_hour_100m2_live_mapping_endurance`) remains unexecuted in this environment. |
| Cross-unit traceability check | Exit 0. `pass: true`, 53/53 requirement/NFR/AC IDs mapped, 0 uncovered. |
| Release inclusion and integrity | Relocated fixture archive verified in U4 Code Generation and unit suite (`32 passed`). No hosted production candidate upload has been executed yet (`ci-pipeline` is next). |
| ESP32-S3 candidate firmware build (ESP-IDF v6.1.1) | Exit 0. Built `amr_robot_controller.elf`/`.bin` (`0xca3a0` bytes, 21% free), `bootloader.bin` (`0x50b0` bytes, 37% free), and `partition-table.bin` for `esp32s3`. Total static DRAM `.bss` (63,072 B) + `.data` (21,003 B) = 84,075 B (~82.1 KiB ≤ 128 KiB). Controller `libmain.a` static SRAM = 45,848 B (~44.8 KiB) with 0 dynamic-allocation symbols (`nm -u`). SHA-256: `amr_robot_controller.bin` `64e8a44e33b35d25bc751343416eb092805a283df073b5fc16cce77e65c9ade7`, `bootloader.bin` `a762b63377c02eb7f8d89ac226354384bff0d258407a37a57c6bc783aa0cf781`, `partition-table.bin` `7f00b6c042a89b15b0cac534f82ed988caf29278ff5700b0c511eb1b5bb7c820`. |
| Physical commissioning | No physical robot or flashing used. Wi-Fi timing, sensor cadence, wheel output, and hardware stopping remain pending supervised target work. |

## Current Failure

Loop-Back 1 resolved the missing `test_u2_laptop_mapping_live_acceptance.py` entry and wired live scan/odometry ingestion, scan-to-map relocalization, planner-to-gate drive forwarding, periodic checkpointing, and live ROS 2 `slam_toolbox` fast acceptance (`6/6` passed). Updating the ESP32-S3 firmware to ESP-IDF v6.1.1 (using ESP-IDF's zero-allocation hardware SHA-256 block API in `firmware/esp32_robot_controller/core/codec.hpp`) also verified the target firmware build, static SRAM budget (84,075 B total / 45,848 B `libmain.a` ≤ 128 KiB), and zero dynamic allocation in `libmain.a`. However, Build and Test still has remaining environment and hardware constraints that cannot be resolved inside this sandbox without weakening required quality targets:

1. `scripts/amr_release_checks.sh c5` exits 1 at `unshare --user --map-root-user --net` (`unshare: write failed /proc/self/uid_map: Operation not permitted`) and requires a full 7,200 s (two-hour) offline wall-clock run on the target laptop.
2. No physical AMR hardware is attached, leaving the four supervised physical commissioning checks pending.
3. Hosted CI execution, production archive upload, and qualification runner isolation belong to `ci-pipeline` and repository/organization configuration.

Additionally, U2's Loop-Back 1 checkpoint was approved while its Code Generation review did not finish (the reviewer subagent lacked file-write and shell tools); its unrecorded message flagged follow-up runtime/architectural items in U2 (`laptop_mapping_node.py` `main()` event loop and ROS launch args, `submit_recovery_scan()` when `return_provider=None`, `slam_toolbox` pose-graph serialization, synchronous persistence/matching on the control path, `SimulationModeGate` support-revision enforcement, BFS waypoint following, `inspect-map` > 16 KB framing, and U3 test import coupling) that should be tracked before target-laptop C5 promotion.

## Evidence

- [Build instructions](build-instructions.md)
- [Target Verification Matrix](build-and-test-summary.md#target-verification-matrix)
- [Cross-unit mappings](cross-unit-traceability.md)

## Loop-Back Log

### Loop-back 1 — 2026-12-01T03:50:14Z

- **Diagnosis** — C5 exits before qualification because the live acceptance entry is missing. The existing laptop mapping tick polls IPC, return and coordinator state without consuming live observations or forwarding planner outputs. The backend and integration fixtures use supplied map updates and poses. The C6 transport workload passed independently.
- **Root-cause stage** — Code Generation, `u2-laptop-mapping`. Start with the existing C1 adapter and C2 runtime boundary. Keep physical commissioning and release-runner provisioning in their respective scopes.
- **Planned fix** — Wire live simulation scan and odometry inputs to the existing ROS SLAM Toolbox path. Feed current map and pose snapshots into the U2 coordinator, send planner outputs only through existing gate authority, and enforce bounded periodic checkpointing. Add fail-closed C5 live acceptance for the 100 m²/two-hour scenario, obstacle clearing, three restart cycles, durability and relocalization. Keep the same U2 runtime usable by the physical adapter so C3 transport and safety policies remain within their existing interface.
- **Estimated impact** — Roughly two to four engineering days plus at least two hours of wall-clock qualification. No new service fees or hardware purchases expected for the simulation repair. Principal risks are mismatched frames or timestamps, stale authority reaching drive, storage latency blocking safety, and fixture flakiness. Mitigate with measured timing and independent ground truth, explicit stopped/error behavior, and test-first production-boundary checks. Target firmware, physical commissioning, and release runner isolation remain separate prerequisites.
