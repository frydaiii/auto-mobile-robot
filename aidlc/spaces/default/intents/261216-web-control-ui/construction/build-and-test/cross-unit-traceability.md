# Cross-Unit Traceability Report — `web-control-ui`

## Verdict

- **Result**: **PASS** (`"pass": true`)
- **Command**: `aidlc engine sensor-traceability --stage build-and-test`
- **Uncovered Requirements / Acceptance Criteria / UX Decisions**: **0** (`"uncovered": []`)
- **Handed-Off Orphaned IDs**: **0**
- **Browser Evidence Scope Disclosure**: All `web-control-ui` (`U3`) interactive, rendering, and accessibility checks ran in **Node.js with a minimal DOM/Canvas test double** (integration evidence, not a real browser engine such as Chromium/Playwright).

## Functional Requirements Coverage (`FR1.1`–`FR7.2`)

| ID | Status | Traced Acceptance Criteria |
| --- | --- | --- |
| `FR1.1` | Covered | `AC2.1.1`, `AC2.1.2`, `AC2.1.3`, `AC2.1.4` |
| `FR1.2` | Covered | `AC2.2.1`, `AC2.2.2`, `AC2.2.3` |
| `FR1.3` | Covered | `AC2.3.1`, `AC2.3.2`, `AC2.3.3` |
| `FR1.4` | Covered | `AC2.4.1`, `AC2.4.2`, `AC2.4.3` |
| `FR2.1` | Covered | `AC3.1.1`, `AC3.1.2`, `AC3.1.3`, `AC3.1.4` |
| `FR2.2` | Covered | `AC3.1.1`, `AC3.1.2`, `AC3.1.3`, `AC3.1.4` |
| `FR2.3` | Covered | `AC3.2.1`, `AC3.2.2`, `AC3.2.3` |
| `FR2.4` | Covered | `AC3.2.1`, `AC3.2.2`, `AC3.2.3` |
| `FR3.1` | Covered | `AC4.1.1`, `AC4.1.2`, `AC4.1.3`, `AC4.1.4` |
| `FR3.2` | Covered | `AC4.2.1`, `AC4.2.2`, `AC4.2.3`, `AC4.2.4` |
| `FR3.3` | Covered | `AC4.2.1`, `AC4.2.2`, `AC4.2.3`, `AC4.2.4` |
| `FR3.4` | Covered | `AC4.2.1`, `AC4.2.2`, `AC4.2.3`, `AC4.2.4` |
| `FR4.1` | Covered | `AC5.1.1`, `AC5.1.2`, `AC5.1.3`, `AC5.1.4`, `AC5.1.5` |
| `FR4.2` | Covered | `AC5.1.1`, `AC5.1.2`, `AC5.1.3`, `AC5.1.4`, `AC5.1.5` |
| `FR4.3` | Covered | `AC5.1.1`, `AC5.1.2`, `AC5.1.3`, `AC5.1.4`, `AC5.1.5` |
| `FR4.4` | Covered | `AC5.2.1`, `AC5.2.2`, `AC5.2.3` |
| `FR5.1` | Covered | `AC2.5.1`, `AC2.5.2`, `AC2.5.3` |
| `FR5.2` | Covered | `AC4.3.1`, `AC4.3.2`, `AC4.3.3` |
| `FR5.3` | Covered | `AC1.5.1`, `AC1.5.2`, `AC1.5.3` |
| `FR6.1` | Covered | `AC1.1.1`, `AC1.1.2`, `AC1.1.3`, `AC1.1.4` |
| `FR6.2` | Covered | `AC1.2.1`, `AC1.2.2`, `AC1.2.3` |
| `FR6.3` | Covered | `AC1.3.1`, `AC1.3.2`, `AC1.3.3` |
| `FR6.4` | Covered | `AC1.4.1`, `AC1.4.2`, `AC1.4.3` |
| `FR7.1` | Covered | `AC5.3.1`, `AC5.3.2`, `AC5.3.3` |
| `FR7.2` | Covered | `AC5.3.1`, `AC5.3.2`, `AC5.3.3` |

## Non-Functional Requirements Coverage (`NFR1`–`NFR9`)

| ID | Status | Owning Units & NFR Specs |
| --- | --- | --- |
| `NFR1` | Covered | `u1-robot-runtime-bridges` (`NFR1.1`, `NFR1.2`), `u2-web-control-gateway` (`NFR1.1`, `NFR1.2`), `u3-web-control-ui` (`NFR1.1`, `NFR1.2`), `u4-launch-and-packaging` (`NFR1.1`, `NFR1.2`) |
| `NFR2` | Covered | `u1-robot-runtime-bridges` (`NFR2.1`, `NFR2.2`), `u2-web-control-gateway` (`NFR2.1`, `NFR2.2`), `u3-web-control-ui` (`NFR2.1`, `NFR2.2`, `NFR2.3`), `u4-launch-and-packaging` (`NFR2.1`) |
| `NFR3` | Covered | `u1-robot-runtime-bridges` (`NFR3.1`–`NFR3.3`), `u2-web-control-gateway` (`NFR3.1`–`NFR3.3`), `u3-web-control-ui` (`NFR3.1`–`NFR3.4`), `u4-launch-and-packaging` (`NFR3.1`–`NFR3.3`) |
| `NFR4` | Covered | `u1-robot-runtime-bridges` (`NFR4.1`, `NFR4.2`), `u2-web-control-gateway` (`NFR4.1`, `NFR4.2`), `u3-web-control-ui` (`NFR4.1`, `NFR4.2`), `u4-launch-and-packaging` (`NFR4.1`) |
| `NFR5` | Covered | `u1-robot-runtime-bridges` (`NFR5.1`), `u2-web-control-gateway` (`NFR5.1`, `NFR5.2`), `u3-web-control-ui` (`NFR5.1`), `u4-launch-and-packaging` (`NFR5.1`, `NFR5.2`) |
| `NFR6` | Covered | `u1-robot-runtime-bridges` (`NFR6.1`, `NFR6.2`) + whole-codebase coverage gates in `u2`, `u3`, `u4` (`scripts/amr_release_checks.sh`) |
| `NFR7` | Covered | `u1-robot-runtime-bridges` (`NFR7.1`) + zero-dependency permissive OSS across `U1`–`U4` |
| `NFR8` | Covered | `u1-robot-runtime-bridges` (`NFR8.1`), `u2-web-control-gateway` (`NFR8.1`), `u3-web-control-ui` (`NFR8.1`), `u4-launch-and-packaging` (`NFR8.1`) |
| `NFR9` | Covered | `u1-robot-runtime-bridges` (`NFR9.1`), `u2-web-control-gateway` (`NFR9.1`), `u3-web-control-ui` (`NFR9.1`), `u4-launch-and-packaging` (`NFR9.1`) |

## Acceptance Criteria Coverage (`AC1.1.1`–`AC5.3.3`)

| ID | Status | Owning Units & Target Files |
| --- | --- | --- |
| `AC1.1.1` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` |
| `AC1.1.2` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` |
| `AC1.1.3` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` |
| `AC1.1.4` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `scripts/amr_release_checks.sh` |
| `AC1.2.1` | Covered | `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/physical_mapping.launch.py` |
| `AC1.2.2` | Covered | `u1-robot-runtime-bridges`: `ros2_ws/src/amr_bringup/amr_bringup/simulation_profile_node.py`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/physical_mapping.launch.py` |
| `AC1.2.3` | Covered | `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/test/test_u4_web_control_launches.py` |
| `AC1.3.1` | Covered | `u1-robot-runtime-bridges`: `ros2_ws/src/amr_bringup/amr_bringup/physical_mapping_node.py`; `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `scripts/amr_release_checks.sh` |
| `AC1.3.2` | Covered | `u1-robot-runtime-bridges`: `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py`; `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py`; `u4-launch-and-packaging`: `scripts/release_archive.py` |
| `AC1.3.3` | Covered | `u1-robot-runtime-bridges`: `ros2_ws/src/amr_bringup/amr_bringup/physical_robot_adapter.py`; `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u4-launch-and-packaging`: `scripts/amr_release.py` |
| `AC1.4.1` | Covered | `u3-web-control-ui`: `web-control-ui/scripts/build.mjs`; `u4-launch-and-packaging`: `.agents/skills/run-amr-project/scripts/run.sh` |
| `AC1.4.2` | Covered | `u3-web-control-ui`: `web-control-ui/scripts/lint.mjs`; `u4-launch-and-packaging`: `.agents/skills/run-amr-project/SKILL.md` |
| `AC1.4.3` | Covered | `u3-web-control-ui`: `web-control-ui/src/styles.css`; `u4-launch-and-packaging`: `README.md` |
| `AC1.5.1` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` |
| `AC1.5.2` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u3-web-control-ui`: `web-control-ui/src/app.js`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/laptop_mapping.launch.py` |
| `AC1.5.3` | Covered | `u2-web-control-gateway`: `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py`; `u3-web-control-ui`: `web-control-ui/src/store.js`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/launch/physical_mapping.launch.py` |
| `AC2.1.1` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC2.1.2` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC2.1.3` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/index.html` (Node DOM/Canvas double) |
| `AC2.1.4` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` (Node DOM/Canvas double) |
| `AC2.2.1` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC2.2.2` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_backend.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/protocol.js` |
| `AC2.2.3` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC2.3.1` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC2.3.2` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/camera.js` |
| `AC2.3.3` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/protocol.js` |
| `AC2.4.1` | Covered | `u3-web-control-ui`: `web-control-ui/src/camera.js` |
| `AC2.4.2` | Covered | `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC2.4.3` | Covered | `u3-web-control-ui`: `web-control-ui/src/camera.js` |
| `AC2.5.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC2.5.2` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC2.5.3` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC3.1.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC3.1.2` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC3.1.3` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC3.1.4` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC3.2.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC3.2.2` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC3.2.3` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC4.1.1` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC4.1.2` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_node.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC4.1.3` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC4.1.4` | Covered | `u1-robot-runtime-bridges`: `laptop_mapping_session.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC4.2.1` | Covered | `u1-robot-runtime-bridges`: `simulation_mode_gate.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC4.2.2` | Covered | `u1-robot-runtime-bridges`: `physical_robot_adapter.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC4.2.3` | Covered | `u1-robot-runtime-bridges`: `simulation_profile_node.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC4.2.4` | Covered | `u1-robot-runtime-bridges`: `physical_mapping_node.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC4.3.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `AC4.3.2` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/protocol.js` |
| `AC4.3.3` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC5.1.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/drive_controller.js` |
| `AC5.1.2` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/drive_controller.js` |
| `AC5.1.3` | Covered | `u1-robot-runtime-bridges`: `simulation_profile_node.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/drive_controller.js` |
| `AC5.1.4` | Covered | `u1-robot-runtime-bridges`: `physical_robot_adapter.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC5.1.5` | Covered | `u1-robot-runtime-bridges`: `physical_robot_adapter.py`; `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/index.html` (Node DOM/Canvas double) |
| `AC5.2.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `AC5.2.2` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/app.js` (Node DOM/Canvas double) |
| `AC5.2.3` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/index.html` |
| `AC5.3.1` | Covered | `u3-web-control-ui`: `web-control-ui/src/styles.css`; `u4-launch-and-packaging`: `scripts/amr_release_checks.sh` |
| `AC5.3.2` | Covered | `u3-web-control-ui`: `web-control-ui/src/styles.css`; `u4-launch-and-packaging`: `docs/release-packaging.md` |
| `AC5.3.3` | Covered | `u3-web-control-ui`: `web-control-ui/src/index.html`; `u4-launch-and-packaging`: `tests/test_release_evidence.py` |

## Experience Decisions Coverage (`UX0.0.1`–`UX5.3.1`)

| ID | Status | Owning Units & Target Files |
| --- | --- | --- |
| `UX0.0.1` | Covered | `u2-web-control-gateway`: `web_control/server.py`; `u3-web-control-ui`: `web-control-ui/src/styles.css`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/web_static/index.html` |
| `UX0.0.2` | Covered | `u2-web-control-gateway`: `web_control/server.py`; `u3-web-control-ui`: `web-control-ui/src/styles.css`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/web_static/styles.css` |
| `UX0.0.3` | Covered | `u2-web-control-gateway`: `web_control/server.py`; `u3-web-control-ui`: `web-control-ui/scripts/build.mjs`; `u4-launch-and-packaging`: `ros2_ws/src/amr_bringup/web_static/app.js` |
| `UX1.5.1` | Covered | `u2-web-control-gateway`: `web_control/server.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `UX2.1.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX2.2.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX2.3.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX2.4.1` | Covered | `u3-web-control-ui`: `web-control-ui/src/camera.js` |
| `UX2.5.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX3.1.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX3.2.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `UX4.1.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX4.2.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/store.js` |
| `UX4.3.1` | Covered | `u2-web-control-gateway`: `web_control/projector.py`; `u3-web-control-ui`: `web-control-ui/src/renderer.js` (Node DOM/Canvas double) |
| `UX5.1.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/drive_controller.js` |
| `UX5.2.1` | Covered | `u2-web-control-gateway`: `web_control/coordinator.py`; `u3-web-control-ui`: `web-control-ui/src/index.html` |
| `UX5.3.1` | Covered | `u3-web-control-ui`: `web-control-ui/src/styles.css` |

## Manual Accessibility & Real-Browser Checks Not Exercised by Automated Tests

Per `accessibility-checklist.md` §5, the following visual/real-browser checks were not executed in a real browser engine during automated Build and Test and remain for human visual review against `inception/refined-mockups/mockups-preview.html`:
- Live keyboard-only focus walkthrough (`Tab` order, `:focus-visible` `2 px #38BDF8` ring, `Stop Mapping` -> `Switch to Manual` focus handoff, `Spacebar` halt) in a real browser.
- Viewport and zoom reflow visual inspection (`360x740` mobile portrait, `768x1024` tablet, `1440x900` desktop at `100%` and `200%` zoom, `>= 48x48 px` touch target spacing).
- Color-vision simulation (protanopia, deuteranopia, grayscale) across all 5 header badges and 2D occupancy map layers.
