# Unit-to-Story Map — `web-control-ui`

## Upstream Coverage & Screen Ownership Verification

Every user story (`US1.1`–`US5.3`) from `stories.md` is mapped below to its implementing Unit(s) from `unit-of-work.md`. Every screen, control, and `UX` decision in `mockups.md` and `interaction-spec.md` (`UX0.0.1`–`UX5.3.1`) is owned by `U3` (`u3-web-control-ui`, `kind: ui`), backed by `U2` (`u2-web-control-gateway`, `kind: service`) and `U1` (`u1-robot-runtime-bridges`, `kind: service`).

---

## Story-to-Unit Assignment Matrix

| Story ID | Units | Unit Directories | Reached through | Primary Responsibility Split |
|---|---|---|---|---|
| `US1.1` | `U2` | `u2-web-control-gateway` | `interface` | `U2` binds `0.0.0.0:8080` (`--host`/`--port`), prints `localhost` + LAN URLs, enforces CSP `default-src 'self'`, `<= 64 KiB` schema checks, and structured logs |
| `US1.2` | `U4; U1` | `u4-launch-and-packaging; u1-robot-runtime-bridges` | `existing: ros2 launch amr_bringup / .agents/skills/run-amr-project/scripts/run.sh` | `U4` provides unified simulation + web UI primary launch & `run.sh`; `U1` initializes stationary `autonomous` startup state cleanly |
| `US1.3` | `U4; U1; U2` | `u4-launch-and-packaging; u1-robot-runtime-bridges; u2-web-control-gateway` | `existing: ros2 launch amr_bringup physical_mapping.launch.py` | `U4` wires gateway into `physical_mapping.launch.py` / `laptop_mapping.launch.py`; `U1` isolates `robot.psk`/C3 UDP behind `physical_operator.sock`; `U2` redacts secrets |
| `US1.4` | `U4` | `u4-launch-and-packaging` | `existing: python3 -m scripts.amr_release build && scripts/amr_release_checks.sh` | `U4` updates `scripts/release_archive.py` allowlists, bundles `U3` static assets, and runs offline `unshare --net` smoke + `>= 90%` multi-language CI checks |
| `US1.5` | `U3; U2` | `u3-web-control-ui; u2-web-control-gateway` | `U3` browser app (`WebControlApp`) | `U3` detects drop, cancels holds, backs off (`0.5 s`–`5 s`), and resyncs in `Read-Only Viewing`; `U2` serves fresh full snapshot on reconnect |
| `US2.1` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`TopStatusHeader`, `MapViewportCanvas`) | `U1` exposes `sessionOrigin`, phase (`ready`/`paused`/`running`/`recovering`/`stopped`/`faulted`), and safe `No Map Loaded`; `U2` classifies `Known` vs `Discovering`; `U3` renders badges & Loading/Empty/Error views |
| `US2.2` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`MapViewportCanvas`) | `U1` includes `origin (x, y, yaw)` in `visualization_snapshot()`; `U2` validates & streams `>= 1 Hz` `MapViewSnapshot`; `U3` renders fixed-world 2D canvas without resetting pan/zoom |
| `US2.3` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`RobotPoseOverlay`) | `U1` streams `/map`-independent `>= 5 Hz` non-mutating pose while paused/manual; `U2` projects `poseValid`; `U3` renders cyan chevron and never snaps `Pose Unavailable` to `(0, 0)` |
| `US2.4` | `U3` | `u3-web-control-ui` | `U3` browser app (`MapCameraControls`) | `U3` manages Auto-Follow default, manual mouse/touch pan & wheel/pinch zoom override, and `Re-center on Robot` (including `poseValid = false` fit-bounds fallback) |
| `US2.5` | `U2; U3` | `u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`TopStatusHeader`, `PoseTelemetryHud`) | `U2` computes `OperatorStatusSnapshot` (`>= 5 Hz`, `mapClassification`, `ownershipState`, `poseAgeMs`, `mapAgeMs`); `U3` renders 5 paired icon+text badges, units, `n/a`, and staleness indicator |
| `US3.1` | `U2; U3` | `u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`ControlOwnershipCard`) | `U2` owns serialized single-tab `ControlLease` (`controlEpoch`) for `5+` viewers; `U3` defaults every new/reloaded tab to `Read-Only Viewing` with `Take Control` / `Release Control` |
| `US3.2` | `U2; U3` | `u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`ControlOwnershipCard`, `InhibitBanner`) | `U2` enforces stationary takeover, increments `controlEpoch`, rejects stale commands, and expires stale locks after `3.0 s`; `U3` sends `<= 1.0 s` session heartbeats and shows demotion/inhibit feedback |
| `US4.1` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`SessionModeCard`) | `U1` executes idempotent `pause`/`resume` & reports `saving`/`paused`/`faulted`; `U2` guards control epoch & resumability; `U3` shows `Stop Mapping` -> `Switch to Manual` + `Resume` (hiding `Resume` when non-resumable) |
| `US4.2` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`SessionModeCard`) | `U1` extends `SimulationProfile` & `PhysicalMotionGate` supervised manual mode + C3 `DRIVE_PERMISSION`/`STOP` + stationarity; `U2` runs fail-fast stationarity check & bridges transitions; `U3` exposes `Switch to Manual` / `Switch to Auto` |
| `US4.3` | `U2; U3` | `u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`InhibitBanner`) | `U2` translates gate/session/coordinator rejections and faults into plain-language codes/messages; `U3` renders HTML-escaped `role="alert"` banner that wraps on `360 px` and auto-clears |
| `US5.1` | `U1; U2; U3` | `u1-robot-runtime-bridges; u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`ManualDrivePad`, `ManualStopButton`) | `U3` handles 4-way D-Pad + `WASD`/Arrows + `Spacebar` `STOP` (`Stop Drive`) + `<= 50 ms` release/blur/visibility/pagehide cutoff; `U2` enforces `<= 200 ms` physical / `<= 300 ms` sim host lease & seq order; `U1` applies motor/C3 `STOP` |
| `US5.2` | `U2; U3` | `u2-web-control-gateway; u3-web-control-ui` | `U3` browser app (`SpeedPresetToggle`) | `U3` defaults to `Slow (50%)` on entering `manual` and toggles `Slow`/`Normal`; `U2` deterministically clamps finite commands to `CommandGate` (`±0.15 m/s`, `±0.60 rad/s`) and rejects non-finite values |
| `US5.3` | `U3` | `u3-web-control-ui` | `U3` browser app (`AppShellLayout`, `ControlDock`) | `U3` implements responsive dark-mode single-screen desktop/tablet/`360x740` mobile layout, `>= 48x48 px` targets, WCAG 2.1 AA contrast (including `>= 3:1` borders), keyboard Tab order, and distinct ARIA labels |

---

## Cross-Cutting Concerns Spanning Multiple Units

- **Safety Interlock & Stationarity (`US3.2`, `US4.2`, `US5.1`)**: Enforced in depth across `U3` (browser input lockout & `<= 50 ms` release cutoff), `U2` (trusted `controlEpoch`, `<= 200 ms`/`<= 300 ms` drive lease, `CommandGate` clamping, fail-fast stationarity pre-check), and `U1` (`SimulationModeGate` / `PhysicalMotionGate` hardware/sensor fault admission & C3 `STOP`).
- **Live Map & Continuous Manual Pose (`US2.1`, `US2.2`, `US2.3`)**: Produced in `U1` (`origin`, `sessionOrigin`, `/map`-independent `>= 5 Hz` non-mutating pose), normalized in `U2` (`MapViewSnapshot`, `OperatorStatusSnapshot`), and rendered in `U3` (`MapViewportCanvas`, `RobotPoseOverlay`).
- **Physical Security & Offline Isolation (`US1.1`, `US1.3`, `US1.4`)**: `U1` isolates `robot.psk` and C3 UDP inside `physical_mapping_node.py`, `U2` enforces CSP `default-src 'self'` and secret redaction, `U3` ships zero external CDN references, and `U4` verifies everything inside `unshare --net` release smoke tests.

---

## Internal Implementation Order Within Each Unit

- **`U1` (`u1-robot-runtime-bridges`)**: (1) `LaptopMappingRuntime` `origin`, `sessionOrigin`, `No Map Loaded`, and `/map`-independent `>= 5 Hz` non-mutating pose readout -> (2) `SimulationProfile` `operator.sock` velocity/stationarity/startup state -> (3) `PhysicalMotionGate` supervised manual mode (`_check_inputs()`, manual `DRIVE_PERMISSION`, `controller.hpp`-aligned C3 `STOP`, `confirm_stationary()`) + `physical_operator.sock`.
- **`U2` (`u2-web-control-gateway`)**: (1) Pure-Python `OperatorControlCoordinator` (`ControlLease`, `ManualDriveLease`, stationarity & `Stop Mapping`/`Resume` state machine) -> (2) Pure-Python `LiveMapTelemetryProjector` (`Known`/`Discovering` classification, grid validation, staleness, inhibits) -> (3) `SOCK_SEQPACKET` client adapters (`U1`) -> (4) Local HTTP/WS server (`0.0.0.0:8080`, CSP, schema/size validation, static serving, structured logs).
- **`U3` (`u3-web-control-ui`)**: (1) Offline build/test toolchain + design tokens (`>= 3:1` borders, WCAG AA palette) -> (2) WebSocket/HTTP state store + auto-reconnect + session/drive timers -> (3) `TopStatusHeader`, `InhibitBanner`, `MapViewportCanvas`, `RobotPoseOverlay`, `PoseTelemetryHud`, `MapCameraControls` -> (4) `ControlOwnershipCard`, `SessionModeCard`, `SpeedPresetToggle`, `ManualDrivePad`, `ManualStopButton` (`Spacebar` precedence) -> (5) Responsive `360x740` / `768px` / `1440px` layout & accessibility test suite (`>= 90%` coverage).
- **`U4` (`u4-launch-and-packaging`)**: (1) Unified primary simulation launch + `.agents/skills/run-amr-project/` update -> (2) `physical_mapping.launch.py` & `laptop_mapping.launch.py` web gateway wiring -> (3) `scripts/release_archive.py` allowlist & static asset bundling -> (4) `scripts/amr_release_checks.sh` + `.github/workflows/amr-release.yml` offline smoke & `>= 90%` multi-language coverage verification.

---

## Coverage Verification

- **Enumerated Stories Assigned**: `18 / 18` (`US1.1`–`US5.3`, zero unassigned stories).
- **Units With Assigned Stories**: `4 / 4` (`U1`: 8 stories, `U2`: 14 stories, `U3`: 14 stories, `U4`: 3 stories).
- **Packaging-Only Stories**: `US1.4` (`U4` only) explicitly specifies `Reached through: existing: python3 -m scripts.amr_release build && scripts/amr_release_checks.sh`.
