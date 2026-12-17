# Code Summary — `u3-web-control-ui`

## Upstream Provenance

Implemented against `code-generation-plan.md`, `unit-test-instructions.md`, `functional-spec.md`, `frontend-components.md`, `performance-design.md`, `security-design.md`, `logical-components.md`, `infrastructure-specification.md`, `contract-summary.md`, `unit-of-work.md`, `requirements.md`, `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## Files Created

| File | Responsibility |
| --- | --- |
| `web-control-ui/package.json` | Zero-dependency ESM (`"type": "module"`, Node `>= 24.0.0`) package manifest with offline `build`, `lint`, and `test` scripts. |
| `web-control-ui/scripts/build.mjs` | Zero-dependency offline bundler concatenating `src/*.js` -> `dist/app.js`, copying `index.html` + `styles.css`, checking `node --check`, enforcing strict offline/CSP/`STOP != EMERGENCY STOP`/`<= 150 KiB` invariants, and emitting deterministic `dist/asset-manifest.json` (`C-PKG-01`). |
| `web-control-ui/scripts/lint.mjs` | Offline linter validating syntax (`node --check`), LF line endings, trailing whitespace, line lengths, and static XSS/CSP/`STOP` invariants across `src/`, `dist/`, `scripts/`, and `test/`. |
| `web-control-ui/scripts/test.mjs` | Offline Node.js V8 test runner enforcing `>= 90%` line, branch, and function coverage across ALL `web-control-ui/src/**/*.js` files. |
| `web-control-ui/src/protocol.js` | Strict `C-UI-01` / `C-UI-02` validators (`apiVersion === "1.0.0"`), same-origin `buildWsUrl`/`buildSnapshotUrl`, `8 MiB` inbound raw cap, `<= 4,000,000` cell OOM guard, RLE `[uint16_le, int8]` decoder, `mapClassification === 'none'` clear, `<= 64 KiB` UTF-8 outbound cap, and plain-text sanitization. |
| `web-control-ui/src/store.js` | Deterministic `AppStore` state machine owning `Read-Only Viewing` safe entry/reconnect, `500 ms -> 5000 ms ±20%` backoff + `3`-retry `reconnecting -> disconnected`, `/api/v1/snapshot` fallback, `C-UI-01` session/mode gating, `Slow` reset on manual entry, prioritized `InhibitBanner` (`offline > host_inhibit > demotion_notice > command_rejection`), and `250 ms` local staleness (`> 1.0 s` silent-socket pose; `> 3.0 s` active-discovery-only map). |
| `web-control-ui/src/camera.js` | Fixed-world ROS (`+Y` up) -> Canvas (`+Y` down) projection (`origin {x, y, yaw}`, `-pose.yaw` heading), Auto-Follow, manual drag/wheel/pinch override, and `Re-center on Robot` (fit-bounds fallback when `poseValid === false`). |
| `web-control-ui/src/drive_controller.js` | Deadman `ManualDriveController` implementing REP-103 velocities, `t = 0` + `100 ms` `drive_hold`, `800 ms` `session_heartbeat`, shared monotonic per-epoch `seq >= 1`, opposing/multi-hold `conflict` zeroing, `suppressedSources` post-stop safety latch, global `Spacebar` `STOP`, and all 8 `drive_stop` reasons. |
| `web-control-ui/src/renderer.js` | Offscreen RGBA occupancy rasterizer (`400x400 <= 16 ms`, `imageSmoothingEnabled = false`, `drawImage(offscreenMap, 0, -height)`), robot pose/ghost overlay, 5 paired icon+text header badges, strict `textContent`-only rendering, `role="alert"` vs. `role="status"` banner, and `Stop Mapping` -> `Switch to Manual` focus transfer. |
| `web-control-ui/src/app.js` | `WebControlApp` lifecycle orchestrator wiring WebSocket, `/api/v1/snapshot` fallback, `250 ms` freshness tick, D-Pad pointer/keyboard bindings, canvas pan/zoom/pinch gestures, `blur`/`visibilitychange`/`pagehide`/`beforeunload` stops, and clean `destroy()`. |
| `web-control-ui/src/index.html` & `web-control-ui/src/styles.css` | Semantic WCAG 2.1 AA dark-mode responsive shell (`>= 65%` desktop, `>= 60%` tablet, `360x740` zero-horizontal-overflow mobile portrait with `>= 48x48 px` hit targets, `56x56 px` D-Pad, `64 px` sticky `STOP`, `role="group"` + `aria-pressed` speed buttons, `#5B7290` borders, `2 px #38BDF8` `:focus-visible`, `prefers-reduced-motion: reduce`, zero external URLs or inline scripts/styles). |
| `web-control-ui/dist/{index.html,styles.css,app.js,asset-manifest.json}` | Built offline static bundle (`82,771` bytes `<= 150 KiB`) ready for `U4` staging (`C-PKG-01`). |
| `web-control-ui/test/{protocol,store,camera,drive_controller,app_renderer}.test.js` | Fail-first TDD test suites (`26/26` tests passing; `97.16%` lines, `90.73%` branches, `96.58%` functions across all `src/*.js`). |

## Verification Results

- `node web-control-ui/scripts/build.mjs`: `Built web-control-ui/dist (3 files, 82771 bytes)` (`exit 0`).
- `node web-control-ui/scripts/lint.mjs`: `Lint passed (20 files checked)` (`exit 0`).
- `node web-control-ui/scripts/test.mjs`: `26/26` tests passed, `97.16%` line / `90.73%` branch / `96.58%` function coverage across all 6 `web-control-ui/src/*.js` files (`exit 0`).
- Zero edits made to `ros2_ws/` during `U3`.
