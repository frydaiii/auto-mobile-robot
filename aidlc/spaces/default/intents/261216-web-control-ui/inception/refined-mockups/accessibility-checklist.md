# Accessibility Compliance Checklist (WCAG 2.1 AA) — `web-control-ui`

## Scope & Upstream Alignment

Validates every component in `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `mockups-preview.html` against WCAG 2.1 Level AA (`requirements.md` `FR7.2`, `stories.md` `US5.3`, `wireframes.md`, `user-flow.md`, `team-practices.md`, and `component-inventory.md`).

---

## 1. Perceivable

| Criterion | Standard | Design Verification | Trace |
|---|---|---|---|
| **1.1.1 Non-text Content** | Every meaningful graphic has a text alternative; decorative SVGs use `aria-hidden="true"` | Map `<canvas>` carries `role="img"` + dynamic `aria-label` summarizing map classification & pose; all badge icons use `aria-hidden="true"` beside visible text labels | `UX0.0.2`, `UX2.2.1` |
| **1.4.1 Use of Color** | Never rely on color alone for status, errors, or active state | Every header pill pairs distinct icon shape + explicit text (`Connected`, `Known Map`, `Discovering Map`, `Autonomous`, `Manual`, `Controlling`, `Read-Only`, `Localized`, `Pose Unavailable`); active speed preset uses `aria-checked="true"` + border + bold label | `UX0.0.2`, `UX2.5.1` |
| **1.4.3 Contrast (Minimum)** | Normal text `>= 4.5:1`; large text `>= 3:1` | `#E6EDF3` on `#131A24` (`14.9:1`); `#9FB0C4` on `#131A24` (`7.5:1`); `#0B1017` on `#F87171` `STOP` button (`7.3:1`); `#0B1017` on `#38BDF8` `Take Control` (`8.9:1`); `#0B1017` on `#FBBF24` `Switch to Manual` (`11.2:1`); `#FDE68A` on `#2D2310` warning banner (`11.1:1`) | `UX0.0.2`, `UX4.3.1`, `UX5.1.1` |
| **1.4.11 Non-text Contrast** | UI components & map graphics `>= 3:1` | Map walls `#F0F6FC` vs. free floor `#273447` (`11.6:1`); robot chevron `#38BDF8` vs. `#273447` (`6.3:1`); focus outline `#38BDF8` vs. `#131A24` (`7.8:1`); control borders `#3B4D66` vs. `#131A24` (`3.1:1`+) | `UX0.0.2`, `UX2.2.1`, `UX2.3.1` |
| **1.4.10 Reflow & Zoom** | Zero horizontal scroll at `360 px` mobile width and `200%` desktop zoom | Flex/grid single-screen layout reflows cleanly from `360 px` to `1920 px`; long host inhibit text wraps cleanly inside `InhibitBanner` | `UX0.0.1`, `UX4.3.1`, `UX5.3.1` |

---

## 2. Operable

| Criterion | Standard | Design Verification | Trace |
|---|---|---|---|
| **2.1.1 Keyboard** | All functionality operable via keyboard with zero keyboard traps | Native `<button>` controls reachable via `Tab`; `Enter`/`Space` activates ownership, session, mode, camera, and preset controls; `W/A/S/D` & Arrow hold keys + `Spacebar` `STOP` operate manual drive only when `Controlling + Manual` | `UX5.1.1`, `UX5.3.1` |
| **2.1.4 Character Key Shortcuts** | Single-key shortcuts active only in appropriate context | `W/A/S/D`, Arrows, and `Spacebar` drive shortcuts are completely inactive unless `isControlling && robotMode === 'manual'` and focus is not inside any text input | `UX5.1.1` |
| **2.4.1 Bypass Blocks** | Skip link as first focusable element | Visually hidden (shown on `:focus`) `"Skip to robot controls"` link jumps directly to `#control-dock` | `UX5.3.1` |
| **2.4.3 Focus Order** | Logical left-to-right, top-to-bottom sequence | Tab order: Skip link -> Map camera buttons (`Zoom +`, `Zoom -`, `Re-center on Robot`) -> Control Ownership (`Take/Release Control`) -> Session & Mode (`Stop Mapping` / `Switch to Manual` / `Resume` / `Switch to Auto`) -> Speed Preset (`Slow` / `Normal`) -> 4-way D-Pad -> Manual `STOP` | `UX5.3.1` |
| **2.4.7 Focus Visible** | Unmistakable focus indicator on every interactive element | `2 px solid #38BDF8` with `2 px` offset on `:focus-visible`; never suppresses outline | `UX0.0.2`, `UX5.3.1` |
| **2.5.5 Target Size (Enhanced)** | Touch targets `>= 48x48 px` with `>= 8 px` spacing | Every button (`Take/Release Control`, `Stop Mapping`, `Resume`, `Switch to Manual`, `Switch to Auto`, `Slow`/`Normal`, `Zoom +/-`, `Re-center`) is `>= 48x48 px`; D-Pad buttons `56x56 px` (`8 px` gap); mobile `STOP` bar `64 px` height | `UX0.0.2`, `UX5.3.1` |
| **2.3.1 & 2.3.3 Motion** | No flashing `> 3 Hz`; honor `prefers-reduced-motion` | Zero flashing elements; transitions `<= 150 ms` disabled automatically under `prefers-reduced-motion: reduce` | `UX0.0.3` |

---

## 3. Understandable

| Criterion | Standard | Design Verification | Trace |
|---|---|---|---|
| **3.1.1 Language of Page** | Explicit `lang` attribute | `<html lang="en">` on main app and `mockups-preview.html` | `UX0.0.1` |
| **3.2.2 On Input / Predictability** | No unexpected motion or context change | Entering `Read-Only Viewing` locks controls; `Switch to Manual` defaults to `Slow` (50%) with zero motion; `Switch to Auto` keeps paused mapping sessions paused until `Resume` is clicked | `UX3.1.1`, `UX4.2.1`, `UX5.2.1` |
| **3.2.4 Consistent Identification** | Distinct, unambiguous names for distinct controls | Autonomous mapping pause is always **`Stop Mapping`** (`aria-label="Stop Mapping"`); manual-drive stop is always **`STOP`** (`aria-label="Stop Drive"`, never `EMERGENCY STOP`) | `UX4.1.1`, `UX5.1.1`, `UX5.3.1` |
| **3.3.1 & 3.3.3 Error Identification & Suggestion** | Plain-language cause + next action | `InhibitBanner` explains exact cause and fix (e.g., `"Robot is moving — stop before switching to Auto"`, `"Host connection lost — manual driving stopped, reconnecting..."`); never displays raw stack traces | `UX1.5.1`, `UX4.3.1` |

---

## 4. Robust

| Criterion | Standard | Design Verification | Trace |
|---|---|---|---|
| **4.1.2 Name, Role, Value** | Native semantic HTML + proper ARIA states | Semantic `<header>`, `<main>`, `<aside>` landmarks; `<h1 class="sr-only">`, `<h2>` section headings; native `<button disabled>`; `role="radiogroup"` + `aria-checked` for `Slow`/`Normal`; `aria-pressed` on active D-Pad direction | `UX5.1.1`, `UX5.2.1`, `UX5.3.1` |
| **4.1.3 Status Messages** | Dynamic changes announced without moving focus | `aria-live="assertive"` (`role="alert"`) for disconnect, fault, and deadman cutoff banners; `aria-live="polite"` (`role="status"`) for mode, ownership, map classification, and re-center confirmations | `UX2.5.1`, `UX4.3.1` |

---

## 5. Automated & Manual Verification Plan (TDD / Construction)

1. **Automated Unit & Component Tests (`web-control-ui`, part of `>= 90%` coverage)**: Assert ARIA roles, unique accessible names (`Stop Mapping` vs. `Stop Drive`), `disabled` attributes across every mode/ownership state, keyboard `W/A/S/D`/Arrow/`Spacebar` gating, `role="alert"` escaping of `<script>` strings, and `n/a` rendering when `poseValid = false`.
2. **Keyboard-Only Walkthrough**: Tab through every control in all states, verify `Stop Mapping` -> `Switch to Manual` focus handoff, verify `Spacebar` halts manual driving immediately, and verify zero keyboard traps.
3. **Viewport & Zoom Verification**: Check `360x740` (mobile portrait), `768x1024` (tablet), and `1440x900` (desktop at `100%` and `200%` zoom) for zero horizontal scroll and `>= 48x48 px` touch targets.
4. **Color-Vision Simulation**: Verify all 5 header badges and map elements remain distinguishable under protanopia, deuteranopia, and grayscale inspection.
