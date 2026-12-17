# Logical Components & Headless Testability Design — `u3-web-control-ui`

## Upstream Provenance

Derived from `functional-spec.md`, `performance-requirements.md`, `security-requirements.md`, `tech-stack-decisions.md`, and `contract-summary.md`.

## 1. Module Decomposition & Dependency Injection Boundary

To guarantee `>= 90%` line, branch, and function coverage across EVERY file under `web-control-ui/src/**/*.js` with zero third-party npm packages (`no jsdom`), all browser APIs (`window`, `document`, `WebSocket`, `fetch`, `requestAnimationFrame`, `setInterval`/`setTimeout`, `performance.now`, `CanvasRenderingContext2D`) are injected into `renderer.js` and `app.js` with clean default browser bindings only in the thin bootstrap entry point:

```mermaid
flowchart LR
    Boot["app.js (WebControlApp + bootstrap)"] --> Proto["protocol.js (pure validation & RLE)"]
    Boot --> Store["store.js (pure AppStore state machine)"]
    Boot --> Cam["camera.js (pure ROS-to-Canvas math)"]
    Boot --> Drive["drive_controller.js (pure deadman controller)"]
    Boot --> Render["renderer.js (injected DOM & Canvas adapter)"]
```
<!-- Text fallback: app.js coordinates protocol.js (pure validation and RLE decoding), store.js (pure AppStore state machine), camera.js (pure ROS-to-Canvas math), drive_controller.js (pure deadman controller), and renderer.js (injected DOM and Canvas adapter). -->

## 2. Injected Adapter Interfaces

| Module | Injected Dependencies (Defaults in Browser) | Test Double Strategy (`web-control-ui/test/`) |
| --- | --- | --- |
| `protocol.js` | Pure (uses standard `atob` / `Buffer.from` fallback) | Direct unit tests covering valid RLE, corrupt RLE, `> 4M` cell OOM guard, `> 8 MiB` raw cap, `> 64 KiB` outbound cap, `welcome` version check, same-origin `buildWsUrl`. |
| `store.js` | `clock()` (`() => performance.now()`), `random()` (`Math.random`) | Deterministic state-machine tests covering all 8 screen states, banner priority & auto-clear, active-discovery vs. `Known Map` staleness, silent-socket staleness, reconnect backoff & `disconnected` threshold, empty-map reset. |
| `camera.js` | Pure math | Unit tests verifying ROS `+Y`-up -> Canvas `+Y`-down projection, `origin.yaw` rotation, `-pose.yaw` heading, Auto-Follow vs. pan/wheel/pinch override, `Re-center` fit-bounds fallback when `poseValid === false`. |
| `drive_controller.js` | `sendFrame(msg)`, `timers` (`setInterval`/`clearInterval`), `clock()` | Deterministic timer tests covering `t = 0` + `100 ms` hold heartbeat, `800 ms` session heartbeat, shared monotonic per-epoch `seq`, opposing-key conflict zeroing, `suppressedUntilReleased` safety latch, `Spacebar` precedence, all 8 `drive_stop` reasons. |
| `renderer.js` | `rootDocument`, `canvasFactory`, `scheduleFrame` | Lightweight headless fake DOM + fake 2D Canvas context asserting all 5 header badges, `textContent`-only XSS escaping, `role="alert"` vs. `role="status"`, `Stop Mapping` -> `Switch to Manual` focus handoff, `STOP` != `EMERGENCY STOP`, `n/a` HUD readouts, and `400x400` rasterization timing (`<= 16 ms`). |
| `app.js` | `win`, `doc`, `WebSocketCtor`, `fetchFn`, `timers`, `clock`, `canvasFactory` | Headless integration tests driving full WebSocket connect, snapshot fallback (`200`/`503`), `Take Control`, `Stop Mapping`, `Switch to Manual`, keyboard/pointer drive, `blur`/`visibilitychange`/`pagehide`, disconnect/reconnect, and clean `destroy()`. |

## 3. Offline Build & Packaging (`C-PKG-01`)

- `web-control-ui/package.json` (`"type": "module"`, `"engines": { "node": ">=24.0.0" }`, zero `dependencies`/`devDependencies`).
- `web-control-ui/scripts/build.mjs`: bundles `protocol.js`, `store.js`, `camera.js`, `drive_controller.js`, `renderer.js`, and `app.js` cleanly into `web-control-ui/dist/app.js` (stripping relative `import`/`export` lines inside one single ESM IIFE/module scope with automatic browser bootstrap guard `if (typeof window !== 'undefined' && typeof document !== 'undefined')`), runs `node --check web-control-ui/dist/app.js`, copies `src/index.html` and `src/styles.css`, validates zero external URLs/inline code, and emits `web-control-ui/dist/asset-manifest.json` (`schemaVersion: "1.0.0"`, `entrypoint: "index.html"`, `files: [{path, sha256, bytes}]` excluding `asset-manifest.json`).
