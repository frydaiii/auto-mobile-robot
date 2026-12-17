# Performance Design — `u3-web-control-ui`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md` (note: for this `ui` unit, `scalability-requirements`, `reliability-requirements`, and `observability-requirements` are consolidated within `performance-requirements.md` and `security-requirements.md`).

## 1. Two-Stage Offscreen Map Rasterization (`NFR2.2`, `NFR2.3`)

- **Decode + Rasterize Once Per `mapRevision`**: When a validated `map` frame arrives with a new `mapRevision` (or cleared `lastMapRevision = -1` after reconnect), `protocol.js` decodes `[uint16_le run_length, int8 value]` tuples directly into an `Int8Array(width * height)` (after checking `width * height <= 4_000_000` BEFORE allocation). `renderer.js` rasterizes the occupancy array once into a cached offscreen RGBA surface (`width x height` pixels, flipped vertically along `row = height - 1 - y` so ROS `+Y` up maps directly to Canvas `+Y` down) using the dark-mode LUT:
  - `-1` (unknown) -> `#161D27` `(22, 29, 39, 255)`
  - `0` (free) -> `#273447` `(39, 52, 71, 255)`
  - `100` (occupied) -> `#F0F6FC` `(240, 246, 252, 255)`
- **Fast Per-Frame Viewport Blit (`>= 5 Hz`, `<= 16 ms`)**: On every `status` pose tick, pan, or zoom, `MapViewportCanvas` clears the viewport canvas, sets `ctx.imageSmoothingEnabled = false` so zoomed occupancy cells stay crisp, applies one `ctx.save() / translate / rotate(-origin.yaw) / scale / drawImage(offscreenMap, 0, -height)` transform (anchoring at `(0, -height)` so ROS `origin` sits accurately at the bottom-left corner of the vertically flipped bitmap), and overlays the cyan `#38BDF8` robot chevron rotated by `-pose.yaw`. Zero per-cell loops run during pose updates or pan/zoom gestures, keeping pointer/touch/keyboard latency well under `<= 50 ms` (`NFR2.1`, `NFR2.3`).
- **Automated Timing Verification**: Unit test suite benchmarks a synthetic `400x400` (`160,000` cell) RLE decode + RGBA rasterization pass and asserts deterministic execution well within the `<= 16 ms` budget (`NFR2.2`).

## 2. Deterministic Timer & Coalesced Frame Scheduling (`NFR1.1`, `NFR1.2`, `NFR4.1`, `NFR4.2`)

- **Synchronous Stop Path (`<= 50 ms`)**: All release/stop triggers (`pointerup`, `pointercancel`, `lostpointercapture`, `keyup`, `STOP`, `Spacebar`, `blur`, `visibilitychange`, `pagehide`, `beforeunload`, `control_demoted`) invoke `ManualDriveController.triggerStop(reason)` synchronously inside the event listener, sending `drive_stop` immediately without waiting for `requestAnimationFrame` (`NFR1.2`).
- **Hold Heartbeat (`100 ms`) & Session Heartbeat (`800 ms`)**: `ManualDriveController` fires `drive_hold` at `t = 0` immediately upon single-direction activation and schedules a `100 ms` interval (`NFR1.1`). A separate `800 ms` `session_heartbeat` timer runs ONLY while `isControlling === true` and connected (`NFR4.1`).
- **Single-Socket Event-Driven Telemetry (`NFR4.2`, `NFR5.1`)**: Each browser tab holds at most one WebSocket connection to `/ws/v1/session` with zero background HTTP polling (`GET /api/v1/snapshot` runs strictly as a one-shot connect-failure fallback). Coalescing DOM/Canvas renders via an injected `scheduleFrame` (`requestAnimationFrame`) prevents layout thrash while keeping the total uncompressed `dist/` bundle `< 50 KiB` (hard cap `<= 150 KiB`).
