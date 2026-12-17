# Build and Test Summary — Local Web Control & Live Map UI (`web-control-ui`)

## Upstream Provenance

Consolidates verification across all four Construction Units (`u1-robot-runtime-bridges`, `u2-web-control-gateway`, `u3-web-control-ui`, `u4-launch-and-packaging`) from `code-generation-plan.md`, `unit-test-instructions.md`, `code-summary.md`, per-unit `nfr-requirements/` and `nfr-design/` artifacts, `requirements.md`, and the approved `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## Overall Build Status & Prerequisites

- **Build Status**: **PASS** (`bash scripts/amr_release_checks.sh quick`, exit code `0`, `36 s`).
- **Offline Static Bundle (`U3` -> `U4`)**: `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` (`83,546` bytes `<= 150 KiB`, `20/20` lint clean) staged into `ros2_ws/src/amr_bringup/web_static/`.
- **C++17 & ROS 2 Build**: GCC 15.2.0 host firmware + `amr_simulation` suites and `colcon build --symlink-install` (`amr_description`, `amr_simulation`, `amr_bringup`) succeeded cleanly with zero warnings/errors.
- **Cross-Unit Traceability (`aidlc engine sensor-traceability --stage build-and-test`)**: **PASS** (`0` uncovered `FR`, `NFR`, `AC`, or `UX` IDs; see `cross-unit-traceability.md`).

## Test Type Inventory (`Standard` Test Strategy)

1. **Build Instructions**: `build-instructions.md`
2. **Per-Unit Test Instructions**: `u1`, `u2`, `u3`, `u4` `code-generation/unit-test-instructions.md`
3. **Cross-Unit Integration Test Instructions**: `integration-test-instructions.md` (`Standard` strategy)
4. **Execution Results & Coverage Report**: `test-results.md`
5. **Cross-Unit Traceability Report**: `cross-unit-traceability.md`

## Coverage Expectations & Actuals (`>= 90%` Whole-Codebase Mandate)

| Scope | Expected | Actual |
| --- | --- | --- |
| ROS 2 Python (`ros2_ws/src/amr_bringup/{amr_bringup,launch}`) | `>= 90%` branch | **`92.83%`** (`241 passed, 4 skipped`) |
| Root Python (`scripts/`) | `>= 90%` branch | **`98%`** (`40 passed`) |
| Frontend JS (`web-control-ui/src/*.js`) *(Node.js DOM/Canvas double)* | `>= 90%` line, branch, func | **`97.19%` line / `90.71%` branch / `96.58%` func** (`26 passed`) |
| Firmware C++17 (`firmware/esp32_robot_controller/core/*.hpp`) | `>= 90%` line | **`97.60%`** (`406/416`, `4/4` CTest) |
| Simulation C++17 (`ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp`) | `>= 90%` line | **`100.00%`** (`56/56`, `1/1` CTest) |
| `U1` Scoped Runtime Bridges | `>= 90%` branch | **`90.35%`** (`125 passed, 2 skipped`) |
| `U2` Scoped Web Control Gateway (`web_control/*`) | `>= 90%` branch | **`92.96%`** (`21 passed`, every file `>= 90%`) |

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `T-COV-ROS` | `team.md`, `requirements.md` (`NFR6`), `ros2_ws/.coveragerc` | `>= 90%` Python branch coverage across `ros2_ws/src/amr_bringup/{amr_bringup,launch}` | `92.83%` branch (`241 passed, 4 skipped`) | `bash scripts/amr_release_checks.sh quick` -> `ros2_ws/build/amr-release/reports/coverage.json`, `test-results.md` §1 | `build-and-test` | `Met` |
| `T-COV-SCRIPTS` | `team.md`, `requirements.md` (`NFR6`), `u4` `code-generation-plan.md` | `>= 90%` Python branch coverage across root `scripts/` | `98%` branch (`40 passed`) | `bash scripts/amr_release_checks.sh quick` -> `ros2_ws/build/amr-release/reports/scripts-coverage.json`, `test-results.md` §1 | `build-and-test` | `Met` |
| `T-COV-UI` | `team.md`, `requirements.md` (`NFR6`), `u3` `unit-test-instructions.md` | `>= 90%` JS line, branch, and function coverage across `web-control-ui/src/*.js` | `97.19%` line / `90.71%` branch / `96.58%` func (`26 passed` in Node.js with DOM/Canvas double) | `node web-control-ui/scripts/test.mjs` via `amr_release_checks.sh quick`, `test-results.md` §1–§2 | `build-and-test` | `Met` |
| `T-COV-FW-CPP` | `team.md`, `requirements.md` (`NFR6`), `u4` `code-generation-plan.md` | `>= 90%` C++ line coverage across `firmware/esp32_robot_controller/core/*.hpp` | `97.60%` line (`406/416`, `4/4` CTest) | GCC `--coverage` + `gcov` in `amr_release_checks.sh quick`, `test-results.md` §1 & §4 | `build-and-test` | `Met` |
| `T-COV-SIM-CPP` | `team.md`, `requirements.md` (`NFR6`), `u4` `code-generation-plan.md` | `>= 90%` C++ line coverage across `ros2_ws/src/amr_simulation/include/amr_simulation/profile_core.hpp` | `100.00%` line (`56/56`, `1/1` CTest) | GCC `--coverage` + `gcov` in `amr_release_checks.sh quick`, `test-results.md` §1 & §4 | `build-and-test` | `Met` |
| `T-COV-U1` | `u1-robot-runtime-bridges/code-generation/unit-test-instructions.md` | `>= 90%` branch coverage on `U1` runtime bridge modules | `90.35%` branch (`125 passed, 2 skipped`) | `U1` unit-scoped `coverage` run, `test-results.md` §2 | `build-and-test` | `Met` |
| `T-COV-U2` | `u2-web-control-gateway/code-generation/unit-test-instructions.md` | `>= 90%` branch coverage across `amr_bringup/web_control/*` | `92.96%` branch (`21 passed`, every file `>= 90%`) | `U2` unit-scoped `coverage` run, `test-results.md` §2 | `build-and-test` | `Met` |
| `T-COV-SCOPE` | `code-generation-plan.md` (`## Testing Contract` Scope Floor) | `>= 80%` line-coverage floor across changed code | All layers `92.83%`–`100.00%` | `bash scripts/amr_release_checks.sh quick`, `test-results.md` §1 | `build-and-test` | `Met` |
| `T-CI-MERGE` | `code-generation-plan.md` (`## Testing Contract` Scope Floor) | Run the selected tests in CI before merge | N/A | CI Pipeline, later in this plan, sets up CI to run these tests before merge | `ci-pipeline` | `N/A` |
| `T-NFR1-DEADMAN` | `requirements.md` (`NFR1`), `u1`/`u2`/`u3` `nfr-requirements/performance-requirements.md` | `100 ms` hold heartbeat, `<= 50 ms` explicit stop emit, `<= 300 ms` host cutoff (`180 ms` physical / `280 ms` sim), C3 `STOP` before `250 ms` ESP32 watchdog | Verified across deterministic clocks, live `asyncio` loopback, and native C++ `u3_robot_fixture` (`DriveState::stopped`, `Fault::none`) | `test_u1_runtime_bridges.py`, `test_u2_web_control_{coordinator,server}.py`, `drive_controller.test.js` (Node.js) | `build-and-test` | `Met` |
| `T-NFR2-HOST` | `requirements.md` (`NFR2`), `u1`/`u2` `nfr-requirements/performance-requirements.md` | `>= 5 Hz` status/pose broadcast, `>= 1 Hz` map updates, `400x400` RLE encode `<= 25 ms`, `<= 8 MiB` map cap | Verified (`400x400` RLE `< 25 ms`, live `5 Hz` broadcast over 6 WS clients, `<= 8 MiB` cap) | `test_u1_runtime_bridges.py`, `test_u2_web_control_{projector,server}.py`, live WS probe (`test-results.md` §3) | `build-and-test` | `Met` |
| `T-NFR2-BROWSER` | `requirements.md` (`NFR2`, `NFR5`, `FR7.1`, `FR7.2`), `u3` `nfr-requirements/performance-requirements.md` | Browser input `<= 50 ms`, `400x400` canvas redraw `<= 16 ms`, responsive dark-mode rendering & native browser behavior across `360x740`/`768x1024`/`1440x900` | `6.33 ms` `400x400` rasterization & full UI interaction verified in **Node.js with a minimal DOM/Canvas double** only; not executed in a real browser engine (Chromium/Playwright) | `web-control-ui/test/app_renderer.test.js` (Node.js DOM/Canvas double, integration evidence only); surfaced at Step 12 gate | `build-and-test` | `Unverified` |
| `T-NFR3-SECURITY` | `requirements.md` (`NFR3`), `u1`–`u4` `nfr-requirements/security-requirements.md` | `100%` offline zero external URLs, CSP `default-src 'self'` + `nosniff` + `no-store`, `LOCALHOST` DDS, `0700` `SO_PEERCRED` sockets, `robot.psk` isolation, `<= 64 KiB` client cap, `<= 4M` cell OOM guard | All static, unit, integration, and live HTTP smoke checks passed (`83,546` bytes `<= 150 KiB`, HTTP `200` with CSP) | `build.mjs`, `lint.mjs`, `test_u1_runtime_bridges.py`, `test_u2_web_control_{ipc,server}.py`, `test_u4_web_control_launches.py`, offline HTTP smoke (`test-results.md` §1) | `build-and-test` | `Met` |
| `T-NFR4-CONCURRENCY` | `requirements.md` (`NFR4`), `u2` `nfr-requirements/scalability-requirements.md` | `>= 5` read-only tabs + `1` controlling tab (`6` total), serialized mutations, `3.0 s` stale-tab revocation, steady-state `<= 10%` of 1 CPU core and `<= 256 MiB` RSS | `6` concurrent WS clients verified (`26.70 MiB` RSS, `0.48%` of 1 CPU core), concurrent takeover & `3.0 s` revocation verified | `test_u2_web_control_{coordinator,server}.py` + live 6-client `/proc` measurement (`test-results.md` §3) | `build-and-test` | `Met` |
| `T-NFR5-7-8-9` | `requirements.md` (`NFR5`, `NFR7`, `NFR8`, `NFR9`), `u4` `nfr-requirements/tech-stack-decisions.md` | Ubuntu 26.04 reproducible offline build, permissive OSS `\$0` deps, secret-free structured audit logs, fail-fast CLI diagnostics, explicit `NFR9` hardware commissioning boundary | Zero external runtime deps, fail-fast exit codes `2`/`3`, redacted JSON audit logs, release allowlists & `NFR9` docs verified | `amr_release_checks.sh quick`, `test_u2_web_control_{coordinator,server}.py`, `tests/test_release_*.py`, `docs/release-packaging.md` | `build-and-test` | `Met` |

## Readiness Assessment

- **Build-Ready**: **Yes** — Frontend bundle (`83,546` bytes), C++17 firmware & `amr_simulation` libraries, and ROS 2 workspace build cleanly and reproducibly offline.
- **Test-Ready**: **Yes** — `313/313` executed automated tests pass (`0` failures, `4` pre-existing release-endurance skips), every codebase layer exceeds the `90%` coverage floor (`92.83%`–`100.00%`), and cross-unit traceability reports `0` uncovered requirements/ACs/UX decisions. *(Note: `web-control-ui` interactive/canvas checks ran in Node.js with a minimal DOM/Canvas double, not in a real browser engine.)*
- **Deployment-Ready (Local Software / Simulation)**: **Pending CI Pipeline & Human Visual Review** — Ready to advance to `ci-pipeline` upon approval at this gate. Physical robot hardware commissioning remains explicitly gated by separate supervised bench and low-speed floor verification (`NFR9`).

## Known Limitations & Outstanding Items

1. **Real-Browser Engine Verification**: All `web-control-ui` DOM/Canvas/keyboard checks ran in **Node.js with a minimal DOM/Canvas test double**, not a real browser engine (Chromium/Firefox/Safari). Visual inspection of built screens (`web-control-ui/dist/index.html` via `amr_web_gateway`) against `inception/refined-mockups/mockups-preview.html` and the manual keyboard/zoom/color-vision checks in `accessibility-checklist.md` §5 remain for human judgement at the approval gate.
2. **Local Kernel `unshare --net`**: Unprivileged network namespaces are blocked on this local development kernel (`EPERM`); CI runners with userns enabled enforce strict `unshare --net` via `AMR_REQUIRE_UNSHARE=1` / `c5`.
3. **Host Static Linters (`ruff`, `shellcheck`, `clang-format`)**: Executed automatically in the `.github/workflows/amr-release.yml` Ubuntu 26.04 CI `lint` job; Python AST/line-length, JS `lint.mjs`, and `bash -n` checks passed locally.
