# Performance Requirements — `u3-web-control-ui`

## Upstream Provenance

Derived from `functional-spec.md` (and its business rules `BR-UI-1`–`BR-UI-15`), `requirements.md` (`NFR1`, `NFR2`, `NFR4`, `NFR5`), `contract-summary.md` (`C-UI-01`, `C-UI-02`), and `technology-stack.md`.

## Latency & Responsiveness Targets

| ID | Metric | Target | Measurement / Verification | Traces To |
| --- | --- | --- | --- | --- |
| `NFR1.1` | Manual hold heartbeat cadence | `100 ms` (`±15 ms` jitter tolerance) with immediate `t = 0` dispatch on press | Deterministic clock/timer unit tests on `ManualDriveController` | `NFR1` |
| `NFR1.2` | Explicit stop emission latency | `<= 50 ms` from `pointerup`, `pointercancel`, `lostpointercapture`, `keyup`, `STOP`, `Spacebar`, `blur`, `visibilitychange`, `pagehide`, `beforeunload`, or `control_demoted` | Synchronous dispatch on DOM/input event handlers before next animation frame | `NFR1` |
| `NFR4.1` | Session heartbeat cadence | `800 ms` (`<= 1.0 s`) while `Controlling` | Deterministic timer unit tests verifying `session_heartbeat` well inside `3.0 s` host timeout | `NFR4` |
| `NFR2.1` | Pose & status UI refresh cadence | `>= 5 Hz` (`<= 200 ms`) across autonomous and paused-mapping manual driving | Coalesced `requestAnimationFrame` redraws + `250 ms` local staleness timer | `NFR2` |
| `NFR2.2` | Occupancy grid decode & paint | `<= 16 ms` for `400x400` (`160,000` cells) RLE frame; `>= 1 Hz` live updates | Single-pass RLE decode directly into cached offscreen `Uint8ClampedArray` RGBA buffer per `mapRevision`, verified by an automated synthetic `400x400` decode/raster timing test | `NFR2` |
| `NFR2.3` | Main-thread input responsiveness | `<= 50 ms` pointer/touch/keyboard handler execution even during map redraws | Separate offscreen grid rasterization (only on `mapRevision` change) from lightweight per-frame pan/zoom/chevron blit | `NFR2` |
| `NFR4.2` | Multi-tab browser efficiency | Zero polling floods when `5+` tabs are open; single `/ws/v1/session` socket per tab | Event-driven WebSocket updates; `/api/v1/snapshot` fallback only on connect failure | `NFR4` |
| `NFR5.1` | Bundle footprint & load speed | Expected uncompressed `dist/` bundle `< 50 KiB` (hard ceiling `<= 150 KiB`), instant local LAN cold load | Verified via `asset-manifest.json` byte sums | `NFR5` |
