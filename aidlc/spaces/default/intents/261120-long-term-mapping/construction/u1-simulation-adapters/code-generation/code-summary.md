# U1 Simulation Adapters Code Summary

U1 delivers typed feedback and a deterministic fixture, an opt-in simulation profile with stopped mode handover, a local operator interface, and independent actuator lease expiry in Gazebo. The future U2 coordinator supplies live mapping authority and exploration proposals. U1 exercises the coordinator boundary using the fixture.

## Source changes

| Area | Files and behavior |
| --- | --- |
| Shared observations and test input | `simulation_adapter.py` and `simulation_fixture.py` validate typed LiDAR, wheel, and IMU samples, their capture timestamps, and stream health. |
| Policy and local interfaces | `simulation_mode_gate.py`, `simulation_profile_node.py`, and `simulation_operator.py` implement selected-source drive admission, local operator commands, fault-aware resume, and separate coordinator access. |
| Simulator boundary | `mode_profile_system.cpp`, the simulation CMake file, and the robot Xacro connect the opt-in profile to the receiver with expiring leases and an exclusive gate binding. The default model still selects its existing standalone drive path. |
| Launch and registration | `simulation_profiles.launch.py` and bringup `setup.py` register the opt-in profile and operator entry points. |
| Tests | `test_simulation_adapter.py`, `test_simulation_mode_gate.py`, and `test_simulation_profile.py` cover the added logic and live boundaries. |

See the [source manifest](source-manifest.json) for workspace-relative paths and [traceability](traceability.json) for criterion, rule, and requirement targets. The manifest reflects the actual changes. The planned package-manifest edits were unnecessary for the existing dependencies.

## Test evidence

| Run | Result |
| --- | --- |
| Pre-change suite | 2 runner tests, 3 packages built, 25 package tests, and 95.35% on the branch-enabled coverage report. ROS output initially needed a workspace log directory in the sandbox. |
| TDD | Adapter, policy, and profile tests were run red before their respective implementations. The initial live Green run exposed a fixture heartbeat and denied-socket reset issue, which were corrected before the passing run. |
| Review repair TDD | Four failing regressions reproduced retired authorization/manual-drive admission, missing fault push, and stale-socket restart failure before repair. |
| Exact scoped command after repair | 54 passed and two opt-in live Gazebo tests skipped. |
| Exact assembled verification after repair | 2 runner tests passed, 3 packages built, 54 colcon tests and 54 coverage pytest tests passed with two opt-in skips in each run. Branch-enabled coverage was 90.68%. |
| Fresh isolated non-symlink install after repair | 3 packages built and all 56 scoped tests passed with `AMR_U1_LIVE=1` and software rendering. The two receiver measurements below were taken from this install. The live test also replaced the actual profile process after SIGKILL in the same simulator and verified a new epoch, stopped output, and pending restart inhibition. |
| Source whitespace | `git diff --check -- ros2_ws/src` passed. |

### Target-laptop simulation measurements

Ubuntu 26.04.1 x86-64, AMD Ryzen 7 8745HS, Gazebo 10.5.0, GCC 15.2.0, Python 3.14.4. Unpaused bundled indoor scene, headless, software rendering. Measured from monotonic fault injection to the receiver applying zero. Budget was 100 ms.

| Scenario | Injected (ns) | Applied zero (ns) | Elapsed |
| --- | ---: | ---: | ---: |
| Gate stall | 793782381235 | 793842297651 | 59.92 ms |
| Gate killed | 793873564269 | 793875327937 | 1.76 ms |

The tested source was base revision `0f9434455dde9cbb472dcda53754473c7912b49f` with the U1 source changes in the manifest. SHA-256 of outputs from the isolated install:

| Output | SHA-256 |
| --- | --- |
| Simulation adapter | `9533fd57fb89551d1fd93c91633722d61dca83dbcd4320cf50920f6b394482a6` |
| Deterministic test adapter | `9e260a61789afced37107003d6c44d2bc295e3cc4e71ecf5a518aa7fe5a025c1` |
| Native receiver | `333a681c037cd6a536fbdcf12bacaf677cfac56ef3ba44a23a7c04acbf44f45a` |
| Mode gate | `e4ee5169e9111797a740102f8aed740abaf4139729d8826055a729c477896976` |
| Profile node | `298663d63ab5f4205e6ab2d09ff91fa59913a481b249b733670423393a971dec` |
| Profile hardware configuration | `d94ec43e843bb7d7a29918c5b2aa42c9d3ecc1a86e856ea08239a97fcd04114a` |

Additional stress-load timing was not run in this evidence. Physical commissioning and mapping with the live U2 service fall under later Units. A simulation clock rollback clears input freshness and keeps autonomous motion inhibited until the simulator is restarted, because queued messages can carry reused simulation ticks.

## Run the opt-in profile

After building and sourcing the workspace, launch `ros2 launch amr_bringup simulation_profiles.launch.py runtime_dir:=<short-absolute-owner-only-directory>`. Use `ros2 run amr_bringup simulation_operator <directory>/operator.sock` with `state`, `mode manual`, `mode autonomous`, `drive <linear> <angular>`, or `stop`. A successful mode switch requires stationary feedback. Live autonomous drive depends on the U2 coordinator integration.

The profile publishes JSON inhibition events on `/simulation_profile/fault` and exposes authoritative state and exact acknowledgement on the private coordinator channel. The operator endpoint permits one process at a time and safely reclaims a stale socket on restart. A revoke invalidates the previous generation. The coordinator may renew the current session and authorization ID, and must obtain the new generation before granting a different authorization.

[Approved plan](code-generation-plan.md) · [Scoped test instructions](unit-test-instructions.md)
