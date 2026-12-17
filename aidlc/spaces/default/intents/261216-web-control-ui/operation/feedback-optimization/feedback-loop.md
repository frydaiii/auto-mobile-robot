# Continuous Feedback Loop & Next-Iteration Roadmap — `web-control-ui`

## Upstream Provenance

Closes the Operation -> Ideation feedback loop using evidence from `slo-report.md`, `cost-analysis.md`, `drift-report.md`, `operation/observability-setup/{dashboards,alarms,slo-config}.md`, `operation/deployment-execution/deployment-log.md`, `operation/performance-validation/test-results.md`, and `operation/incident-response/incident-plan.md`.

## Delivery Summary (Intent `261216-web-control-ui`)

- **Delivered**: A 100% local, offline, dark-mode responsive Web Control & Live 2D Map UI (`web-control-ui/` + `amr_web_gateway` + `U1` runtime bridges + `U4` unified simulation/physical launch & release packaging) with:
  - Automatic `Known Map` / `Discovering Map` / `No Map Loaded` classification and fixed-world ROS-to-Canvas robot pose display (`Auto-Follow` + manual pan/zoom + `Re-center on Robot` + `Pose Unavailable` non-`(0, 0)` safety).
  - Exclusive single-tab control ownership (`Take Control` / `Release Control`, stationary takeover, `3.0 s` stale-tab revocation) alongside `5+` concurrent `Read-Only Viewing` tabs.
  - Context-aware active-mapping `Stop Mapping` -> `Switch to Manual` / `Resume` flow and stationary `Switch to Auto`, plus deadman 4-way D-Pad + keyboard (`W/A/S/D`, Arrows, `Spacebar` `STOP`) with `Slow`/`Normal` presets and dual browser + host + physical C3 safety interlocks.
  - Whole-codebase **`>= 90%` automated test coverage** enforced across Python (`ros2_ws/` `92.83%`, `scripts/` `98%`), frontend JS (`web-control-ui/` `97.19%` line / `90.71%` branch / `96.58%` func), and C++17 (`firmware/` `97.60%`, `amr_simulation/` `100.00%`).

## Immediate Operator Next Actions (Post-Workflow)

1. **Live Visual & Real-Browser Spot-Check**: Run `.agents/skills/run-amr-project/scripts/run.sh web` on the Ubuntu 26.04 laptop, open `http://localhost:8080/` (desktop) and `http://<lan-ip>:8080/` (phone), and verify visual polish against `inception/refined-mockups/mockups-preview.html` plus the manual keyboard/zoom/color-vision items in `accessibility-checklist.md` §5.
2. **Release Qualification (`workflow_dispatch`)**: Push changes to `main` and dispatch `.github/workflows/amr-release.yml` to run `lint`, `quick`, `c4`, `c5` (2-hour `unshare --net`), `c6` (ESP-IDF `v6.1.1` + 2-hour C3 loopback), and assemble a versioned `amr-<version>.tar.gz`.
3. **Supervised Physical Robot Commissioning (`NFR9`)**: Follow `firmware/esp32_robot_controller/COMMISSIONING.md` (bench wheels-off-floor -> low-speed floor verification) before operating physical hardware via `physical_mapping.launch.py with_web_gateway:=true`.

## Prioritized Feedback Backlog for Next Ideation Cycle (`v2` Candidates)

| Priority | Proposal | Origin / Signal | Expected Impact |
| --- | --- | --- | --- |
| **P1 (Quality)** | Add optional offline headless Chromium/Playwright browser E2E & WCAG audit job in CI | `build-and-test` & `performance-validation` Node.js DOM-double disclosure | Upgrades browser rendering, `200%` zoom reflow, and real-DOM `fetch`/WebSocket verification from manual spot-check to automated CI |
| **P2 (Toil Reduction)** | Add `scripts/collect_web_diagnostics.sh` one-command incident evidence bundler (redacted logs + `/api/v1/health` + manifest hashes) | `incident-response/incident-plan.md` | Cuts incident evidence collection time from minutes to `< 5 s` with guaranteed `robot.psk` exclusion |
| **P2 (Operator UX)** | Idle dirty-flag Canvas repaint suppression in `web-control-ui/src/renderer.js` | `cost-analysis.md` mobile battery efficiency | Reduces phone/tablet GPU wakeups while viewing a stationary map |
| **P3 (Feature Scope)** | Controlled browser saved-map lifecycle (`create-map` / `select-map` / rename — lifting `EX-01`) and live `/scan` laser overlay | `scope-document.md` v1 exclusions | Eliminates remaining terminal CLI trips during multi-room mapping sessions |
| **P3 (Feature Scope)** | Click-to-navigate 2D goal pose on `Known Map` (`EX-02` follow-up) | `scope-document.md` v1 exclusions | Extends the existing map canvas from supervision + manual driving into autonomous waypoint dispatch |
