# Security & Safety Design — `u3-web-control-ui`

## Upstream Provenance

Derived from `security-requirements.md`, `performance-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## 1. Strict Offline CSP & Same-Origin Transport (`NFR3.1`)

- **Zero External Assets & Zero Inline Code/Styles**: `web-control-ui/src/index.html` loads only `./styles.css` and `<script type="module" src="./app.js"></script>` with zero inline `<script>`, zero `<style>`, zero `style="..."` attributes, zero `data:` URIs, and zero `http://`/`https://` strings. All dynamic state visibility and badge styling toggles exclusively via CSS classes (`.is-hidden`, `.badge-amber`, `.dpad-holding`, etc.) so `Content-Security-Policy: default-src 'self'` passes with zero exemptions.
- **Same-Origin URL Derivation**: `protocol.js` exports `buildWsUrl(loc)` and `buildSnapshotUrl(loc)` deriving `ws:` / `wss:` from `loc.protocol === 'https:' ? 'wss:' : 'ws:'` and `loc.host` (`/ws/v1/session`, `/api/v1/snapshot`), ensuring zero cross-origin fetches across localhost and LAN phones.

## 2. XSS Prevention & Static Lint Bans (`NFR3.2`, `NFR8.1`, `NFR9.1`)

- **Text-Only Rendering**: `renderer.js` writes every dynamic label (`InhibitBanner`, `TopStatusHeader`, `PoseTelemetryHud`, `MapViewportCanvas` overlays) strictly through `element.textContent` and `setAttribute('aria-label', ...)`. Static inline SVG icons are authored directly in static `index.html` markup (`aria-hidden="true"`), never assembled from untrusted strings.
- **Automated Static Security Lint (`scripts/lint.mjs`)**: Scans `src/` and emitted `dist/` files (running `node --check` and style checks on `scripts/` and `test/`, excluding `scripts/` from the runtime sink denylist so `lint.mjs`/`build.mjs` don't trip on their own denylist definitions) and fails build/CI on any occurrence of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `new Function`, `javascript:`, inline `style=`, data URIs (`/['"(]\s*data:/i`), `http://`, `https://`, or `EMERGENCY STOP` / `E-STOP` (`NFR3.1`, `NFR3.2`, `NFR9.1`).
- **Diagnostic Safety (`NFR8.1`)**: Caught transport/parse errors map to short operator-readable codes/messages in `AppStore` without dumping JS stack traces or requesting/handling host secrets (`robot.psk`).

## 3. Pre-Allocation Bounds, Frame Validation & Fail-Closed Latch (`NFR3.3`, `NFR3.4`)

- **Inbound Frame & Grid Pre-Allocation Guard**:
  - `validateInboundRaw(raw)` rejects non-string or `raw.length > 8_388_608` (`8 MiB`) BEFORE `JSON.parse`.
  - `validateWelcome(msg)` rejects any `apiVersion !== '1.0.0'` or missing `clientSessionId`.
  - `decodeMapMessage(msg)` checks `mapClassification === 'none'` first (clearing cleanly to `null`), then validates integer `width > 0`, `height > 0`, `width * height <= 4_000_000` (`2000x2000`) BEFORE allocating `Int8Array(totalCells)`, finite `resolution > 0`, finite `origin.{x, y, yaw}`, `encoding === 'rle-u16le-i8-base64'`, Base64 byte length divisible by `3`, `runLength > 0`, cell value in `{-1, 0, 100}`, and exact `written === totalCells`.
- **Outbound Frame Size Cap**: `encodeClientFrame(obj)` serializes JSON and rejects any payload whose UTF-8 byte length (`new TextEncoder().encode(json).byteLength`) exceeds `65_536` bytes (`64 KiB`, `C-UI-02`) before calling `ws.send()`.
- **Fail-Closed Lockout & Post-Stop Latch (`NFR3.4`)**: `AppStore` resets to `Read-Only Viewing` on init and every reconnect; `ManualDriveController` maintains `suppressedDirections` so any key/pointer held across `STOP`/`Spacebar`/`blur`/`visibilitychange`/`pagehide`/`beforeunload`/`control_demoted` cannot emit `drive_hold` until released and freshly pressed again.
