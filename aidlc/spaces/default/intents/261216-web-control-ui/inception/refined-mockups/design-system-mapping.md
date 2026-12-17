# Design System Mapping & Visual Tokens — `web-control-ui`

## Upstream Grounding

- **Codebase UI Audit (`component-inventory.md`)**: `User Interface: None` — no existing frontend design system, CSS library, or component package exists in `auto-mobile-robot`. All rows below therefore record `Observed in code: none` and identify every token and component as a new lightweight offline-bundled frontend primitive (zero CDN fetches per `team-practices.md` and `requirements.md` `NFR3`).
- **Design Sources**: `refined-mockups-questions.md` (`[Q1 A]`, `[Q2 A]`, `[Q3 A]`), `wireframes.md`, `user-flow.md`, `stories.md`, `requirements.md`, and `team-practices.md`.

---

## Design System Mapping

| Component or token | Used for | Observed in code | Standard because |
|---|---|---|---|
| `AppShellLayout` | Single-screen responsive layout (`UX0.0.1`, `UX5.3.1`) | none | `[Q1]`, `requirements.md` (`FR7.1`), `wireframes.md` |
| `TopStatusHeader` | Persistent 5-badge status bar (`UX2.5.1`) | none | `requirements.md` (`FR5.1`), `wireframes.md` |
| `StatusBadge` | Paired icon + text pills (`UX0.0.2`, `UX2.1.1`, `UX2.5.1`) | none | `[Q3]`, `requirements.md` (`FR5.1`, `FR7.2`) |
| `InhibitBanner` | Plain-language host inhibit/fault alert (`UX1.5.1`, `UX3.2.1`, `UX4.3.1`) | none | `requirements.md` (`FR5.2`), `stories.md` (`US4.3`) |
| `MapViewportCanvas` | Fixed-world 2D occupancy grid canvas (`UX2.1.1`, `UX2.2.1`) | none | `[Q3]`, `requirements.md` (`FR1.2`) |
| `RobotPoseOverlay` | Directional cyan robot marker & `Pose Unavailable` state (`UX2.3.1`) | none | `[Q3]`, `requirements.md` (`FR1.3`) |
| `PoseTelemetryHud` | Bottom-left numeric `(x, y, yaw, v, w)` & staleness HUD (`UX2.5.1`) | none | `[Q2]`, `stories.md` (`US2.5`) |
| `MapCameraControls` | Bottom-right `Zoom +`, `Zoom -`, `Re-center on Robot` (`UX2.4.1`) | none | `[Q2]`, `requirements.md` (`FR1.4`) |
| `ControlDock` | Right desktop rail (`340 px`) / mobile bottom thumb sheet (`UX0.0.1`, `UX5.3.1`) | none | `[Q1]`, `wireframes.md`, `requirements.md` (`FR7.1`) |
| `ControlOwnershipCard` | `Take Control` / `Release Control` exclusive lock (`UX3.1.1`, `UX3.2.1`) | none | `requirements.md` (`FR2.1`–`FR2.4`), `stories.md` (`US3.1`, `US3.2`) |
| `SessionModeCard` | `Stop Mapping` / `Resume` / `Switch to Manual` / `Switch to Auto` (`UX4.1.1`, `UX4.2.1`) | none | `[Q1]`, `requirements.md` (`FR3.1`–`FR3.4`), `stories.md` (`US4.1`, `US4.2`) |
| `SpeedPresetToggle` | Two-tier `Slow (50%)` / `Normal (100%)` radio group (`UX5.2.1`) | none | `requirements.md` (`FR4.4`), `stories.md` (`US5.2`) |
| `ManualDrivePad` | 4-way hold-to-move D-Pad (`Forward`, `Reverse`, `Turn Left`, `Turn Right`) (`UX5.1.1`) | none | `requirements.md` (`FR4.1`, `FR4.3`), `wireframes.md` |
| `ManualStopButton` | Prominent software `STOP` (`Stop Drive`) button (`UX5.1.1`, `UX5.3.1`) | none | `requirements.md` (`FR4.2`, `C-06`), `stories.md` (`US5.1`) |
| `--bg-app` (`#0B1017`) | Root viewport background (`UX0.0.2`) | none | `[Q3]` |
| `--bg-surface` (`#131A24`) | Header, control dock, and card surface (`UX0.0.2`) | none | `[Q3]` |
| `--bg-elevated` (`#1B2432`) | Interactive button resting fill & HUD chip (`UX0.0.2`) | none | `[Q3]` |
| `--border-subtle` (`#283548`) | Hairline card & dock dividers (`UX0.0.2`) | none | `[Q3]` |
| `--text-primary` (`#E6EDF3`) | Primary body/button text (`14.9:1` on `--bg-surface`) (`UX0.0.2`) | none | `[Q3]`, `requirements.md` (`FR7.2`) |
| `--text-secondary` (`#9FB0C4`) | Secondary labels & unit captions (`7.5:1` on `--bg-surface`) (`UX0.0.2`) | none | `[Q3]`, `requirements.md` (`FR7.2`) |
| `--map-unknown` (`#161D27`) | Unexplored occupancy grid cells (`UX2.2.1`) | none | `[Q3]` |
| `--map-free` (`#273447`) | Free traversable floor cells (`UX2.2.1`) | none | `[Q3]` |
| `--map-obstacle` (`#F0F6FC`) | Occupied walls & obstacle cells (`11.6:1` vs `--map-free`) (`UX2.2.1`) | none | `[Q3]` |
| `--robot-marker` (`#38BDF8`) | Robot body circle + `#FFFFFF` heading chevron (`UX2.3.1`) | none | `[Q3]` |
| `--accent-sky` (`#38BDF8`) | `Known Map`, `Controlling`, `Take Control`, focus ring (`UX0.0.2`) | none | `[Q3]` |
| `--accent-emerald` (`#34D399`) | `Connected`, `Autonomous`, `Resume` (`UX0.0.2`) | none | `[Q3]` |
| `--accent-amber` (`#FBBF24`) | `Manual`, `Discovering Map`, `Stop Mapping`, active D-Pad hold (`UX0.0.2`) | none | `[Q3]` |
| `--accent-coral` (`#F87171`) | `STOP` (`Stop Drive`), `Disconnected`, hardware/host fault (`UX0.0.2`) | none | `[Q3]` |

---

## Typography, Spacing & Sizing Tokens

All typography relies strictly on the local OS system font stack (zero external webfont CDN fetches per `team-practices.md` and `UX0.0.3`):

- **UI Sans Stack**: `system-ui, -apple-system, "Segoe UI", Roboto, Ubuntu, Cantarell, sans-serif`
- **Numeric Telemetry Monospace Stack**: `ui-monospace, "SFMono-Regular", Menlo, Consolas, "Ubuntu Mono", monospace` (`font-variant-numeric: tabular-nums` so pose/velocity coordinates never jitter horizontally).
- **Spacing Scale**: `4 px`, `8 px` (minimum gap between adjacent touch targets), `12 px`, `16 px`, `24 px`.
- **Hit Target Scale**:
  - Standard interactive button minimum: `48 px x 48 px` (`--target-min: 48px`)
  - D-Pad directional hold buttons: `56 px x 56 px` (`--dpad-size: 56px`, `8 px` gap)
  - Manual-drive `STOP` bar: `56 px` height desktop / `64 px` height mobile (`--stop-height-mobile: 64px`)
- **Focus Ring**: `2 px solid #38BDF8` with `2 px` offset (`>= 7.8:1` contrast against `#131A24`).
- **Motion**: State transitions `<= 150 ms ease-out`; automatically set to `0 ms` under `@media (prefers-reduced-motion: reduce)`.
