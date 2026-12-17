# Frontend Component Architecture — `u3-web-control-ui`

## 1. Component Hierarchy & Data Flow

```mermaid
flowchart TD
    App["WebControlApp (app.js)"] --> Store["AppStore (store.js)"]
    App --> Drive["ManualDriveController (drive_controller.js)"]
    App --> Cam["ViewportCamera (camera.js)"]
    App --> Shell["AppShellLayout"]
    Shell --> Skip["SkipLink (#control-dock)"]
    Shell --> Header["TopStatusHeader (5 StatusBadge pills)"]
    Shell --> Banner["InhibitBanner (alert / status)"]
    Shell --> MapMain["Main 2D Map Workspace"]
    MapMain --> Canvas["MapViewportCanvas + RobotPoseOverlay"]
    MapMain --> Hud["PoseTelemetryHud"]
    MapMain --> CamCtrl["MapCameraControls (Zoom +, Zoom -, Re-center)"]
    Shell --> Dock["ControlDock"]
    Dock --> Owner["ControlOwnershipCard (Take/Release Control)"]
    Dock --> Session["SessionModeCard (Stop Mapping / Resume / Switch Manual / Switch Auto)"]
    Dock --> Speed["SpeedPresetToggle (Slow 50% / Normal 100%)"]
    Dock --> Pad["ManualDrivePad (4-way D-Pad)"]
    Dock --> StopBtn["ManualStopButton (STOP / Stop Drive)"]
```
<!-- Text fallback: WebControlApp coordinates AppStore, ManualDriveController, ViewportCamera, and AppShellLayout. AppShellLayout renders the SkipLink, TopStatusHeader with 5 paired icon-and-text StatusBadge pills, InhibitBanner, the main 2D map workspace containing MapViewportCanvas with RobotPoseOverlay, PoseTelemetryHud, and MapCameraControls, and the ControlDock containing ControlOwnershipCard, SessionModeCard, SpeedPresetToggle, ManualDrivePad, and ManualStopButton. -->

---

## 2. Complete Experience Decision Mapping (`UX0.0.1`–`UX5.3.1`)

| UX ID | Owning Component(s) | Exact Implementation Contract |
| --- | --- | --- |
| `UX0.0.1` | `AppShellLayout`, `ControlDock` | CSS Grid responsive shell: Desktop `>= 1024 px` (`1fr 340px` right rail, `>= 65%` map width), Tablet `768–1023 px` (`1fr 300px`, `>= 60%` map width), Mobile `360–767 px` vertical stack (`>= 55%` map height, bottom thumb dock, `overflow-x: hidden`, zero horizontal overflow; dock scrolls vertically only if mobile viewport height `< 810 px` while keeping `STOP` pinned at the bottom). |
| `UX0.0.2` | `DesignTokens`, `StatusBadge` | Slate-dark tokens (`--bg-app: #0B1017`, `--bg-surface: #131A24`, `--bg-elevated: #1B2432`, `--border-control: #5B7290` `>= 3.4:1`, `--text-primary: #E6EDF3` `14.9:1`, `--text-secondary: #9FB0C4` `7.5:1`), paired inline SVG icons (`aria-hidden="true"`) + visible text, `>= 48x48 px` hit targets. |
| `UX0.0.3` | `AppShellLayout`, `styles.css` | Zero external `http://`/`https://` URLs, system sans/mono font stacks only, CSS-class-only styling (zero inline `<script>`, `<style>`, `style="..."`, or `data:` URIs for strict CSP `default-src 'self'`), and `@media (prefers-reduced-motion: reduce)` disabling transitions (`0ms`). |
| `UX1.5.1` | `TopStatusHeader`, `InhibitBanner`, `AppStore` | Immediate hold-timer cancellation and control lockout on disconnect, coral-red `Reconnecting` / `Disconnected` (after 3 failed retries) pill, capped jittered backoff (`0.5 s -> 1 s -> 2 s -> 5 s`), `/api/v1/snapshot` fallback, and safe resync into `Read-Only Viewing`. |
| `UX2.1.1` | `StatusBadge`, `MapViewportCanvas` | Host-derived `Known Map` / `Discovering Map` / `No Map Loaded` badge plus three distinct map panel views: `Loading` skeleton, `No Map Loaded` empty state with `laptop_mapping_operator` guidance (clearing any prior map when `mapClassification === 'none'`), and `Error` state. |
| `UX2.2.1` | `MapViewportCanvas`, `protocol.js` | Fixed-world ROS-to-Canvas (`+Y` up -> `+Y` down) 2D Canvas rendering `#161D27` unknown, `#273447` free, and `#F0F6FC` walls projected by `origin {x, y, yaw}` and `resolution`; caches offscreen bitmap per `mapRevision`, resets revision on reconnect, preserves pan/zoom across updates, and retains last valid map on malformed frames. |
| `UX2.3.1` | `RobotPoseOverlay`, `PoseTelemetryHud` | Cyan `#38BDF8` body + `#FFFFFF` heading chevron rotated by `-pose.yaw` updated at `>= 5 Hz` during autonomous and manual modes; when `poseValid === false` (or non-finite/null pose), shows `Pose Unavailable` badge, `n/a` coordinates, and ghost/hidden marker (never snapping to `(0, 0)`). |
| `UX2.4.1` | `MapCameraControls`, `ViewportCamera` | Auto-Follow enabled by default; immediately disengaged on pointer drag, wheel zoom, or two-finger pinch; bottom-right `48x48 px` `Zoom +`, `Zoom -`, and `Re-center on Robot` buttons (fit-bounds fallback when `poseValid === false`). |
| `UX2.5.1` | `TopStatusHeader`, `PoseTelemetryHud` | Persistent 5-badge header (Connection, Map State, Mode, Control Ownership, Pose Status) + bottom-left `tabular-nums` HUD (`x`, `y` in `m`; `yaw` in `deg` converted from rad; `v` in `m/s`; `w` in `rad/s`; `n/a` when unknown) + independent `"Last updated Xs ago"` staleness (`> 1.0 s` effective pose age incl. silent socket; `> 3.0 s` active discovery map age ONLY when `discovering` + `running`/`recovering`). |
| `UX3.1.1` | `ControlOwnershipCard` | Safe `Read-Only Viewing` initial state with disabled mutation/drive buttons; `Take Control` button when not controlling; `Release Control` button when controlling (sends `drive_stop` if holding + `release_control`). |
| `UX3.2.1` | `ControlOwnershipCard`, `InhibitBanner` | Displays `Controlled Elsewhere` badge when another tab holds control, allows stationary `Take Control` takeover, renders plain-language `ROBOT_MOVING` rejection or `control_demoted` banner without erasure by `5 Hz` `status` ticks, and reflects `3.0 s` stale-tab revocation automatically. |
| `UX4.1.1` | `SessionModeCard` | Placed below Control Ownership and above Speed/D-Pad: shows `Stop Mapping` (hiding `Switch to Manual` & `Resume`) when `running`/`recovering`, disabled `Pausing...` when `saving`, `Switch to Manual` + `Resume` when paused & `canResumeMapping === true`, and hides `Resume` when idle/non-resumable/faulted. |
| `UX4.2.1` | `SessionModeCard`, `InhibitBanner` | `Switch to Manual` (disabled on `gateTransitionState === 'faulted'`, `driveInhibited`, `HARDWARE_INHIBITED`, or `mappingPhase === 'faulted'`; resets speed preset to `Slow`), disabled `Switching...` state during `gateTransitionState === 'transitioning'`, and `Switch to Auto` (stationary verification, returning to paused autonomous state). |
| `UX4.3.1` | `InhibitBanner` | Directly below `TopStatusHeader`, prioritized (`offline` > `host_inhibit` > `demotion_notice` > `command_rejection`), using `role="alert"` (`aria-live="assertive"`) for offline/faults and `role="status"` (`aria-live="polite"`) for info/warning notices, strictly escaped via `textContent`, wraps cleanly at `360 px`, and auto-clears deterministically when resolved. |
| `UX5.1.1` | `ManualDrivePad`, `ManualStopButton`, `ManualDriveController` | 4-way D-Pad (`Forward`, `Reverse`, `Turn Left`, `Turn Right`, `touch-action: none`) + `W/A/S/D` & Arrow holds (REP-103 signs, immediate `t = 0` + `100 ms` hold heartbeat, shared per-epoch `seq`) + prominent software **`STOP`** (`aria-label="Stop Drive"`, global `Spacebar` `preventDefault()` in `Controlling + Manual`, never `EMERGENCY STOP`), opposing/multi-hold conflict zeroing, post-stop held-key safety latch, and `<= 50 ms` release/`blur`/`visibilitychange`/`pagehide`/`pointercancel` stop. |
| `UX5.2.1` | `SpeedPresetToggle` | `<div role="group" aria-label="Manual speed preset">` with two native `<button aria-pressed>` controls (`Slow 50% · 0.075 m/s` and `Normal 100% · 0.15 m/s`) avoiding Arrow-key conflicts with manual turning, sending `set_speed_preset`, defaulting to `Slow` on every entry into `manual`, and disabled outside `Controlling + Manual`. |
| `UX5.3.1` | `ControlDock`, `ManualDrivePad`, `ManualStopButton` | Responsive mobile portrait (`360x740`) bottom thumb dock (`>= 48x48 px` buttons, `56x56 px` D-Pad with `8 px` gaps, `64 px` height sticky `STOP`), `"Skip to robot controls"` link, logical Tab order, `2 px solid #38BDF8` `:focus-visible` rings, and distinct ARIA names (`Stop Mapping` vs. `Stop Drive`). |

---

## 3. Accessibility & Visual Token Guarantees

- **Text Contrast (`WCAG 1.4.3`)**: `#E6EDF3` on `#131A24` (`14.9:1`), `#9FB0C4` on `#131A24` (`7.5:1`), `#0B1017` on `#F87171` (`7.3:1`), `#0B1017` on `#38BDF8` (`8.9:1`), `#0B1017` on `#FBBF24` (`11.2:1`), `#FDE68A` on `#2D2310` (`11.1:1`), `#FECACA` on `#311519` (`10.8:1`).
- **Non-Text Contrast (`WCAG 1.4.11`)**: Interactive control borders use `#5B7290` on `#131A24` (`>= 3.4:1`), map walls `#F0F6FC` vs. free `#273447` (`11.6:1`), robot marker `#38BDF8` vs. `#273447` (`6.3:1`), and focus outline `#38BDF8` vs. `#131A24` (`7.8:1`).
- **Focus Management**: When `Stop Mapping` completes and swaps to `Switch to Manual` + `Resume`, focus transfers programmatically to `Switch to Manual` if `Stop Mapping` had focus, preventing focus loss on keyboard-only workflows.
