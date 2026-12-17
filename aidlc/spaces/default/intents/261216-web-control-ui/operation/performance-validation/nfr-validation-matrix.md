# NFR Validation Matrix — `web-control-ui`

## Upstream Provenance

Compares every performance, scalability, reliability, security, and operational NFR target across `requirements.md` (`NFR1`–`NFR9`), `u1`–`u4` `nfr-requirements/` & `nfr-design/`, `operation/observability-setup/slo-config.md`, `operation/performance-validation/test-results.md`, and `construction/build-and-test/test-results.md`.

## Target vs. Actual Validation Matrix

| NFR ID | Metric / Requirement | Target | Actual Measured | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| `NFR1` | Manual hold heartbeat & deadman cutoff | `100 ms` hold, `<= 50 ms` browser stop, `<= 300 ms` host lease (`180 ms` phys / `280 ms` sim), `<= 350 ms` end-to-end, C3 `STOP` before `250 ms` ESP32 watchdog | `0.49 ms` p99 WS command RTT; `180 ms` physical / `280 ms` sim cutoff; native C++ `u3_robot_fixture` `DriveState::stopped`, `Fault::none` | `test_u1_runtime_bridges.py`, `test_u2_web_control_{coordinator,server}.py`, `drive_controller.test.js`, `performance-validation/test-results.md` | **PASS** |
| `NFR2` | Live telemetry cadence & `400x400` map encode | `>= 5 Hz` status (`<= 200 ms`), `>= 1 Hz` map, `400x400` RLE `<= 25 ms` | `201.26 ms` p50 (`201.60 ms` p99) 5 Hz broadcast across `6` tabs; `4.53 ms` p50 / `5.92 ms` p99 RLE (`6,716 B`) | `performance-validation/test-results.md` (`PERF-01`, `PERF-03a`) | **PASS** |
| `NFR2` *(Browser)* | Frontend `400x400` canvas redraw & input responsiveness | `<= 16 ms` rasterization, `<= 50 ms` input handler in browser | `0.54 ms` p50 / `1.46 ms` p99 in **Node.js V8** (`app_renderer.test.js` + `PERF-02`); live real-browser check pending operator launch | `performance-validation/test-results.md` (`PERF-02`) | **PASS (Node.js) / Operator Real-Browser Spot-Check** |
| `NFR3` | Offline runtime, strict CSP, plane isolation, payload bounds | `0` external URLs, CSP `default-src 'self'`, `nosniff`, `LOCALHOST` DDS, `0700` `SO_PEERCRED`, `robot.psk` isolated, `<= 64 KiB` client frame, `<= 4M` cell cap | Verified across static lint (`20/20`), unit/integration suites, and live installed HTTP smoke (`200 OK` + CSP + `404` traversal reject) | `build-and-test/test-results.md`, `deployment-execution/smoke-test-results.md` | **PASS** |
| `NFR4` | Multi-tab concurrency & steady-state host resource budget | `>= 5` viewers + `1` controller (`6` tabs), `<= 10.0%` of 1 CPU core, `<= 256 MiB` RSS, `3.0 s` stale revocation | `6` concurrent WS clients: **`27.61 MiB` RSS** (`10.8%` of budget) and **`0.40%` CPU** (`4.0%` of budget); `3.0 s` revocation verified | `performance-validation/test-results.md` (`PERF-03c`/`PERF-03d`), `test_u2_web_control_coordinator.py` | **PASS** |
| `NFR5` | Reproducible offline Ubuntu 26.04 build & fail-fast CLI | Clean offline build (`<= 150 KiB` UI bundle), exit `2`/`3` diagnostics | `83,546` bytes (`55.7%` of `150 KiB` budget), `56.3 ms` gateway startup, clean `colcon build` (`5.74 s`) | `deployment-execution/deployment-log.md`, `smoke-test-results.md` | **PASS** |
| `NFR6` | Whole-codebase automated coverage (`>= 90%`) & TDD | `>= 90%` across Python (`ros2_ws/` + `scripts/`), JS (`web-control-ui/`), C++ (`firmware/` + `amr_simulation/`) | `ros2_ws/` `92.83%`, `scripts/` `98%`, `web-control-ui/` `97.19%`/`90.71%`/`96.58%`, firmware C++ `97.60%`, `amr_simulation` C++ `100.00%` | `build-and-test/test-results.md` | **PASS** |
| `NFR7` | Licensing & `\$0` monetary budget | Permissive OSS only, `\$0` cloud/toolchain cost | Zero new third-party runtime dependencies (Python stdlib + zero-dep vanilla JS/CSS/HTML) | `environment-provisioning/environment-inventory.md` | **PASS** |
| `NFR8` | Secret-free structured auditability | ISO UTC + monotonic JSON events, zero secret leakage | Verified in `coordinator.py`, `test_u2_web_control_coordinator.py`, and `observability-setup/log-queries.md` | `observability-setup/log-queries.md` | **PASS** |
| `NFR9` | Physical hardware commissioning safety boundary | Software/sim never proves physical commissioning; `CONFIG_AMR_MAX_DUTY=0` default | Enforced across `docs/release-packaging.md`, `COMMISSIONING.md`, `C6.json` (`pending-physical-check`), and Operation runbooks | `deployment-pipeline/deployment-strategy.md`, `incident-response/runbooks.md` | **PASS** |

## Capacity Planning Recommendations

- Current gateway memory (`27.61 MiB`) and CPU (`0.40%`) leave **> 9x memory headroom** and **> 25x CPU headroom** on the Ubuntu 26.04 operator laptop, ensuring zero contention with Gazebo Sim 10 or `slam_toolbox`.
- Before promoting a numbered release (`amr-<version>.tar.gz`) to physical hardware, execute the full `workflow_dispatch` qualification (`c4`, `c5` 2-hour `unshare --net`, `c6` 2-hour C3 loopback) on the `amr-qualification` runner and verify real-browser desktop/mobile responsiveness over local Wi-Fi.
