# Interaction & Component Specification — `web-control-ui`

## Upstream Sources

Grounded in `mockups.md`, `stories.md` (`US1.1`–`US5.3`), `requirements.md` (`FR1`–`FR7`, `NFR1`–`NFR9`), `wireframes.md`, `user-flow.md`, `team-practices.md`, `component-inventory.md`, and `refined-mockups-questions.md` (`[Q1 A]`, `[Q2 A]`, `[Q3 A]`).

---

## Experience Decisions

Every story-keyed `UX{x}.{y}.{n}` ID below traces directly to `US{x}.{y}` in `stories.md` (and `UX0.0.{n}` marks app-wide decisions owed by every UI Unit).

| ID | Decision | Component | States | Source |
|---|---|---|---|---|
| UX0.0.1 | Single-screen responsive layout with right control rail on desktop (`>= 1024 px`), compact split on tablet (`768–1023 px`), and thumb-reachable bottom dock on mobile portrait (`360–767 px`) with zero horizontal overflow | `AppShellLayout` | default, mobile, tablet, desktop | `[Q3]`, `requirements.md` (`FR7.1`), `wireframes.md` |
| UX0.0.2 | Slate-dark utility theme tokens (`#0B1017` canvas, `#131A24` surfaces, `#E6EDF3` primary text) with WCAG 2.1 AA contrast (`>= 4.5:1` text, `>= 3:1` UI), paired icon + text badges, and `>= 48x48 px` touch targets | `DesignTokens` | default, hover, focus, active, disabled | `[Q3]`, `requirements.md` (`FR7.2`) |
| UX0.0.3 | 100% offline static asset rendering (CSP `default-src 'self'`, zero external fonts/CDNs) and `prefers-reduced-motion` support (`<= 200 ms` or disabled transitions) | `AppShellLayout` | default, reduced-motion | `team-practices.md`, `requirements.md` (`NFR3`) |
| UX1.5.1 | Immediate control lockout, local hold timer cancellation, `Reconnecting` / `Disconnected` banner, capped backoff reconnection (`0.5 s`–`5 s`), and safe resync into `Read-Only Viewing` | `ConnectionStatusBanner` | connected, reconnecting, disconnected, resynced | `stories.md` (`US1.5`) |
| UX2.1.1 | Automatic `Known Map` / `Discovering Map` / `No Map Loaded` classification badge and three distinct map states (`Loading` skeleton, `No Map Loaded` empty guidance, `Error` alert) | `MapStatusBadge`, `MapViewportCanvas` | loading, empty, known-map, discovering-map, error | `stories.md` (`US2.1`) |
| UX2.2.1 | Fixed-world 2D occupancy grid canvas (`#161D27` unknown, `#273447` free, `#F0F6FC` obstacles) projected via map `origin (x, y)` and `resolution`, preserving viewport on incremental updates and retaining last valid map on malformed frames | `MapViewportCanvas` | populated, updating, stale, malformed-fallback | `[Q3]`, `stories.md` (`US2.2`) |
| UX2.3.1 | Directional cyan robot marker (`#38BDF8` + white chevron) continuously updated at `>= 5 Hz` during both autonomous and paused-mapping `manual` driving; `Pose Unavailable` ghost/hidden marker and `n/a` readouts whenever `poseValid = false` (never snapping to `(0, 0)`) | `RobotPoseOverlay` | localized, manual-moving, pose-unavailable, stale | `[Q3]`, `stories.md` (`US2.3`) |
| UX2.4.1 | Auto-Follow camera enabled by default, disengaged immediately on mouse/touch pan or wheel/pinch zoom, with bottom-right floating `Zoom +`, `Zoom -`, and `Re-center on Robot` (`>= 48x48 px`) controls | `MapCameraControls` | auto-following, manual-pan, recenter-highlighted | `[Q2]`, `stories.md` (`US2.4`), `user-flow.md` |
| UX2.5.1 | Persistent 5-badge top status header (Connection, Mode, Control Ownership, Map State, Pose Status) plus bottom-left numeric pose/velocity HUD chip (`m`, `deg`, `m/s`, `rad/s`) and `"Last updated Xs ago"` staleness indicator (`> 1.0 s` pose / `> 3.0 s` active map) | `TopStatusHeader`, `PoseTelemetryHud` | live, stale, unknown-n-a, mobile-compact | `[Q2]`, `stories.md` (`US2.5`) |
| UX3.1.1 | Every new or reloaded tab opens in `Read-Only Viewing` with all mutation/drive controls disabled; `ControlOwnershipCard` offers `Take Control` (immediate when `No Active Controller`) or `Release Control` (zeroes velocity and returns to `Read-Only Viewing`) | `ControlOwnershipCard` | read-only-free, read-only-other-controller, controlling, busy | `stories.md` (`US3.1`), `wireframes.md` |
| UX3.2.1 | Stationary multi-tab `Take Control` takeover with immediate displaced-tab demotion notice, moving-robot rejection banner, and automatic `No Active Controller` update after `3.0 s` stale-tab heartbeat expiry | `ControlOwnershipCard`, `InhibitBanner` | takeover-allowed, takeover-blocked-moving, demoted, stale-expired | `stories.md` (`US3.2`) |
| UX4.1.1 | Dedicated **Session & Mode** card placed below Control Ownership and above Speed/D-Pad: shows `Stop Mapping` (hiding `Switch to Manual` & `Resume`) when mapping is `running`/`recovering`, shows pending `Pausing...` during `saving`, reveals `Switch to Manual` + `Resume` once cleanly paused, and hides `Resume` when idle/non-resumable/faulted | `SessionModeCard` | mapping-running, mapping-saving, mapping-paused, auto-idle, faulted, read-only-disabled | `[Q1]`, `stories.md` (`US4.1`) |
| UX4.2.1 | `Switch to Manual` (verifying stationary + cleanly pausing active mapping, resetting speed preset to `Slow`) and `Switch to Auto` (verifying stationary, returning to paused autonomous state without unexpected motion) with fail-fast rejection feedback | `SessionModeCard` | auto-ready, switching, manual-active, rejected-moving, hardware-inhibited | `[Q1]`, `stories.md` (`US4.2`) |
| UX4.3.1 | Read-only plain-language host inhibit & fault banner directly below the top status header using `role="alert"`, strictly escaped plain text, mobile text wrapping, and automatic clear when resolved | `InhibitBanner` | hidden, warning-inhibit, error-fault, offline-cutoff | `stories.md` (`US4.3`) |
| UX5.1.1 | 4-way hold-to-move D-Pad (`Forward`, `Reverse`, `Turn Left`, `Turn Right`) + desktop `WASD`/Arrow hold bindings + prominent manual-drive `STOP` (`aria-label="Stop Drive"`, `Spacebar`, never labeled `EMERGENCY STOP`), with `touch-action: none`, opposing/multi-hold zeroing, and `<= 50 ms` release/blur/visibility/pagehide stop emission | `ManualDrivePad`, `ManualStopButton` | disabled-readonly, disabled-auto, ready-manual, holding-direction, conflict-zero, stopped | `stories.md` (`US5.1`), `wireframes.md` |
| UX5.2.1 | Two-tier segmented speed preset selector (`Slow 50%` = `0.075 m/s`, `0.30 rad/s`; `Normal 100%` = `0.15 m/s`, `0.60 rad/s`), defaulting to `Slow` on every entry into `manual` mode and disabled outside `Controlling + Manual` | `SpeedPresetToggle` | slow-selected, normal-selected, disabled | `stories.md` (`US5.2`) |
| UX5.3.1 | Mobile portrait (`360 px`) bottom thumb dock ergonomics (`>= 48x48 px` targets, `>= 8 px` gaps, `64 px` height `STOP`), full keyboard Tab order, visible `2 px` focus rings, and distinct ARIA labels (`Stop Mapping` vs. `Stop Drive`) | `ControlDock`, `ManualDrivePad` | mobile-portrait, tablet-split, desktop-rail, keyboard-focus | `stories.md` (`US5.3`) |

---

## Component Specifications

### `TopStatusHeader`

| Field | Value |
|---|---|
| Component | `TopStatusHeader` |
| Description | Persistent top status bar displaying Connection, Map State, Operating Mode, Control Ownership, and Pose Validity with paired icons and text. |
| Category | feedback / navigation |

#### States

| State | Description | Trigger |
|---|---|---|
| default (connected) | All 5 semantic pills live with paired icons + text | WebSocket connected & telemetry fresh |
| loading | `Connecting...` + `Map Pending` neutral pills | Initial page load |
| stale | Freshness pill highlights `"Last updated Xs ago"` | Pose age `> 1.0 s` or active map age `> 3.0 s` |
| error (offline) | Coral-red `Reconnecting` / `Disconnected` pill | WebSocket closed or heartbeat failed |

#### Props / Inputs

| Prop | Type | Required | Default | Description |
|---|---|---|---|---|
| `connectionState` | `'connecting' \| 'connected' \| 'reconnecting' \| 'disconnected'` | yes | `'connecting'` | Live transport status |
| `mapClassification` | `'known' \| 'discovering' \| 'none'` | yes | `'none'` | Authoritative host map classification |
| `robotMode` | `'autonomous' \| 'manual' \| 'unknown'` | yes | `'unknown'` | Active motion gate mode |
| `controlRole` | `'controlling' \| 'read-only-free' \| 'read-only-other'` | yes | `'read-only-free'` | This tab's role + host lock summary |
| `poseValid` | `boolean` | yes | `false` | Whether live robot pose is valid |

#### Responsive Behaviour

| Breakpoint | Behaviour |
|---|---|
| mobile (`<768px`) | Two compact wrapping rows with concise labels (`Connected`, `Known Map`, `Manual`, `Controlling`, `Localized`), zero horizontal overflow |
| tablet (`768–1023px`) | Single wrapping row (`>= 52 px` height) |
| desktop (`>=1024px`) | Single `56 px` row with subtle `1 px` bottom divider (`#243041`) |

#### Accessibility

| Requirement | Implementation |
|---|---|
| ARIA role | `<header role="banner">` with `role="status"` `aria-live="polite"` summary region |
| Keyboard interaction | Non-interactive read-only status badges; skip link precedes header |
| Label / aria-label | Visible icon (`aria-hidden="true"`) + explicit text label on every pill |
| Contrast ratio | WCAG AA (`>= 4.5:1` badge text against tinted dark pill background) |
| Screen reader | Announces mode, ownership, and connection transitions politely |
| Focus management | Does not steal focus during telemetry updates |

---

### `MapViewportCanvas` (with `PoseTelemetryHud` & `MapCameraControls`)

| Field | Value |
|---|---|
| Component | `MapViewportCanvas` |
| Description | Dominant fixed-world 2D occupancy grid canvas with live directional robot marker, bottom-left pose/velocity HUD chip, and bottom-right camera controls. |
| Category | display / interactive |

#### States

| State | Description | Trigger |
|---|---|---|
| loading | Subtle dark skeleton grid + `"Connecting to local robot gateway..."` | Initial socket connect |
| empty | Distinct `"No Map Loaded"` panel with `laptop_mapping_operator` CLI hint | Connected, `mapClassification === 'none'` |
| populated (Known / Discovering) | Live 2D occupancy canvas (`#161D27` / `#273447` / `#F0F6FC`) + cyan `#38BDF8` robot chevron | Valid occupancy grid received |
| manual-pan | Auto-Follow disengaged; `Re-center on Robot` highlights in sky-blue | User drags, scrolls, or pinches canvas |
| pose-unavailable | Marker hidden or ghosted at last valid point; HUD shows `n/a` | `poseValid === false` |
| stale / error | Dimmed canvas with `"Last updated Xs ago"` badge; retains last valid map on corrupt grid | Malformed grid or disconnect |

#### Props / Inputs

| Prop | Type | Required | Default | Description |
|---|---|---|---|---|
| `grid` | `OccupancyGridSnapshot \| null` | yes | `null` | Grid `{width, height, resolution, origin: {x, y, yaw}, occupancy}` |
| `pose` | `RobotPose \| null` | yes | `null` | Live `{x, y, yaw, linearVel, angularVel, poseValid}` |
| `autoFollow` | `boolean` | yes | `true` | Whether camera centers on robot pose automatically |
| `staleSeconds` | `number \| null` | no | `null` | Elapsed seconds since last fresh pose/map frame |
| `onViewportChange` | `(vp: ViewportState) => void` | yes | — | Fires on manual pan/zoom to pause Auto-Follow |
| `onRecenter` | `() => void` | yes | — | Re-engages Auto-Follow and snaps to robot pose |

#### Responsive Behaviour

| Breakpoint | Behaviour |
|---|---|
| mobile (`<768px`) | Occupies `>= 55%` viewport height; single-finger pan and two-finger pinch zoom; compact bottom-left HUD and `48x48 px` bottom-right camera buttons |
| tablet (`768–1023px`) | Occupies `>= 60%` viewport width left of control rail |
| desktop (`>=1024px`) | Occupies `>= 65%` viewport width left of `340 px` control rail; mouse drag pan + scroll-wheel zoom |

#### Accessibility

| Requirement | Implementation |
|---|---|
| ARIA role | `<main>` containing `<canvas role="img" aria-label="2D robot map">` + accessible text summary in `PoseTelemetryHud` |
| Keyboard interaction | `Zoom +`, `Zoom -`, and `Re-center on Robot` are native `<button>` elements (`Enter`/`Space` activation) |
| Label / aria-label | `Zoom in map`, `Zoom out map`, `Re-center on Robot` |
| Contrast ratio | Walls `#F0F6FC` on free `#273447` (`11.6:1`); robot `#38BDF8` on free `#273447` (`6.3:1`) |
| Screen reader | Announces `PoseTelemetryHud` units (`m`, `deg`, `m/s`) and `Auto-Follow` state change |
| Focus management | Clicking `Re-center on Robot` keeps focus on the button while announcing `"Map centered on robot"` |

---

### `SessionModeCard` & `ControlOwnershipCard`

| Field | Value |
|---|---|
| Component | `SessionModeCard` & `ControlOwnershipCard` |
| Description | Top two workflow cards in the control dock handling single-tab `Take Control`/`Release Control`, active-mapping `Stop Mapping`/`Resume`, and stationary `Switch to Manual`/`Switch to Auto`. |
| Category | input / navigation |

#### States

| State | Description | Trigger |
|---|---|---|
| read-only-disabled | `Take Control` enabled (or disabled if offline); Session & Mode buttons disabled | New tab, released, or demoted |
| mapping-running | `Release Control` + **`Stop Mapping`** visible; `Switch to Manual` and `Resume` hidden | `Controlling` + `autonomous` + session `running`/`recovering` |
| mapping-saving | `Stop Mapping` shows disabled `Pausing...` | `Stop Mapping` clicked while checkpoint saves |
| mapping-paused | `Release Control` + **`Switch to Manual`** + **`Resume`** visible | `Controlling` + `autonomous` + session `paused` |
| auto-idle / non-resumable | `Release Control` + **`Switch to Manual`** visible; `Resume` hidden | `Controlling` + `autonomous` + `stopped`/`ready`/`AutoIdle`/`faulted` |
| manual-active | `Release Control` + **`Switch to Auto`** visible | `Controlling` + `manual` |
| error / rejected | Action remains in prior state; `InhibitBanner` displays host reason | Robot moving or hardware inhibited |

#### Props / Inputs

| Prop | Type | Required | Default | Description |
|---|---|---|---|---|
| `isControlling` | `boolean` | yes | `false` | Whether this tab holds host `control_epoch` |
| `otherControllerActive` | `boolean` | yes | `false` | Whether another tab currently holds control |
| `robotMode` | `'autonomous' \| 'manual'` | yes | `'autonomous'` | Authoritative host operating mode |
| `mappingPhase` | `'none' \| 'ready' \| 'running' \| 'recovering' \| 'saving' \| 'paused' \| 'stopped' \| 'faulted'` | yes | `'none'` | Authoritative `LaptopMappingService` phase |
| `canResumeMapping` | `boolean` | yes | `false` | True only when a paused resumable session exists |
| `isConnected` | `boolean` | yes | `false` | Disables all mutations when offline |
| `onTakeControl` / `onReleaseControl` | `() => void` | yes | — | Ownership commands |
| `onStopMapping` / `onResumeMapping` | `() => void` | yes | — | Active mapping session commands |
| `onSwitchToManual` / `onSwitchToAuto` | `() => void` | yes | — | Stationary mode switch commands |

#### Responsive Behaviour

| Breakpoint | Behaviour |
|---|---|
| mobile (`<768px`) | Compact horizontal button pairs (`>= 48 px` height, `8 px` gap) at top of bottom thumb dock |
| tablet / desktop (`>=768px`) | Stacked cards in upper half of right control rail, visually separated from Speed & D-Pad |

#### Accessibility

| Requirement | Implementation |
|---|---|
| ARIA role | Native `<button>` elements grouped in `<section aria-labelledby="session-mode-heading">` |
| Keyboard interaction | `Tab` to focus, `Enter` or `Space` to activate; disabled buttons stay in DOM with `disabled` attribute |
| Label / aria-label | Distinct labels: `Take Control`, `Release Control`, `Stop Mapping`, `Resume Mapping`, `Switch to Manual`, `Switch to Auto` |
| Contrast ratio | WCAG AA (`>= 4.5:1` label text, `>= 3:1` focus outline and borders) |
| Screen reader | Announces ownership and mode changes via `aria-live="polite"` status region |
| Focus management | When `Stop Mapping` transitions to `Switch to Manual` + `Resume`, focus moves cleanly to `Switch to Manual` so keyboard focus is never lost |

---

### `ManualDrivePad`, `SpeedPresetToggle` & `ManualStopButton`

| Field | Value |
|---|---|
| Component | `ManualDrivePad`, `SpeedPresetToggle`, `ManualStopButton` |
| Description | Hold-to-move 4-way D-Pad (`Forward`, `Reverse`, `Turn Left`, `Turn Right`), `Slow`/`Normal` speed selector, and prominent software manual-drive `STOP` button (`Stop Drive`). |
| Category | input |

#### States

| State | Description | Trigger |
|---|---|---|
| disabled | Muted visual state, `disabled` attribute, keyboard shortcuts inactive | Not `Controlling`, not `manual`, offline, or hardware inhibited |
| ready-manual | Active D-Pad + `Slow (50%)` selected by default + prominent coral-red `STOP` bar | Entered `manual` mode as `Controlling` tab |
| holding-direction | Pressed directional button highlighted in amber (`#FBBF24` border/fill); `100 ms` heartbeat active | Pointer down, touch hold, or `WASD`/Arrow keydown |
| conflict-zero | Neutral highlight + zero velocity commanded | Any 2+ simultaneous directional keys/buttons held |
| stopped | Immediate release of all held state + `<= 50 ms` explicit zero-velocity stop frame | Release, `STOP`/`Spacebar`, `blur`, `visibilitychange`, `pagehide`, `pointercancel` |

#### Props / Inputs

| Prop | Type | Required | Default | Description |
|---|---|---|---|---|
| `enabled` | `boolean` | yes | `false` | True iff `isConnected && isControlling && robotMode === 'manual' && !driveInhibited` |
| `speedPreset` | `'slow' \| 'normal'` | yes | `'slow'` | Active preset (`slow`: `0.075 m/s`, `0.30 rad/s`; `normal`: `0.15 m/s`, `0.60 rad/s`) |
| `activeDirection` | `'forward' \| 'reverse' \| 'left' \| 'right' \| null` | yes | `null` | Currently commanded single direction |
| `onSpeedPresetChange` | `(preset: 'slow' \| 'normal') => void` | yes | — | Updates active manual speed preset |
| `onDriveCommand` | `(linear: number, angular: number) => void` | yes | — | Streams `100 ms` deadman hold frames |
| `onStopDrive` | `() => void` | yes | — | Emits immediate `<= 50 ms` explicit zero-velocity stop |

#### Responsive Behaviour

| Breakpoint | Behaviour |
|---|---|
| mobile (`<768px`) | Centered cross D-Pad (`56x56 px` buttons, `8 px` gap, `touch-action: none; user-select: none`) above full-width `64 px`-tall `STOP` bar; desktop keyboard hint hidden |
| tablet / desktop (`>=768px`) | Docked in lower half of right rail with inline `Hold W/A/S/D or Arrows · Spacebar STOP` legend above `56 px`-tall `STOP` bar |

#### Accessibility

| Requirement | Implementation |
|---|---|
| ARIA role | Speed toggle uses `role="radiogroup"` / `aria-checked`; D-Pad and `STOP` use native `<button>` elements |
| Keyboard interaction | Global `W/A/S/D` & Arrow hold keys + `Spacebar` `STOP` active ONLY when `enabled === true` and focus is not inside a text control |
| Label / aria-label | `Drive Forward`, `Drive Reverse`, `Turn Left`, `Turn Right`, `Stop Drive` (visible text `STOP`, never `EMERGENCY STOP`) |
| Contrast ratio | `STOP` text `#0B1017` on `#F87171` (`7.3:1`); D-Pad icons `#E6EDF3` on `#1B2432` (`13.2:1`) |
| Screen reader | Announces speed preset change (`"Speed preset Slow, 50 percent"`) and `"Manual drive stopped"` |
| Focus management | Pressing `STOP` or `Spacebar` cancels any active hold without trapping keyboard focus |

---

### `InhibitBanner`

| Field | Value |
|---|---|
| Component | `InhibitBanner` |
| Description | Read-only plain-language host safety inhibit, rejection, and connection-loss banner directly below `TopStatusHeader`. |
| Category | feedback |

#### States

| State | Description | Trigger |
|---|---|---|
| hidden | Collapsed (`0 px` height) | No active inhibit, rejection, or link fault |
| warning-inhibit | Amber-tinted banner with warning icon + plain-language action hint | Stationary check rejected mode switch or takeover; displaced tab notice |
| error-fault | Coral-red banner with alert icon + plain-language cause | Physical C3 `inhibited`/`faulted`, mapping `faulted`, or Wi-Fi disconnected |

#### Accessibility

| Requirement | Implementation |
|---|---|
| ARIA role | `role="alert"` (`aria-live="assertive"` for disconnect/fault cutoffs; `role="status"` `aria-live="polite"` for info notices) |
| Label / aria-label | Strictly text-escaped (`textContent` / JSX text node — never raw HTML) |
| Contrast ratio | `#FDE68A` on `#2D2310` (`11.1:1`) and `#FECACA` on `#311519` (`10.8:1`) |
