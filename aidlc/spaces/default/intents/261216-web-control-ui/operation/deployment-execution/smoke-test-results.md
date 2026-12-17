# Smoke Test Results — `web-control-ui`

## Upstream Provenance

Executed against the freshly installed `ros2_ws/install/amr_bringup/lib/amr_bringup/amr_web_gateway` binary and staged `ros2_ws/install/amr_bringup/share/amr_bringup/web_static/` assets per `cd-config.md`, `deployment-strategy.md`, `environment-inventory.md`, and `test-results.md`.

## Live Installed Gateway Smoke Matrix

| Probe | Endpoint / Action | Expected | Actual | Result |
| --- | --- | --- | --- | --- |
| Startup latency | Process spawn -> first `HTTP 200` on `/` | Fast startup (`< 5.0 s`) + `http://localhost:<port>/` console banner | **`56.3 ms`**, banner verified (`bannerHasLocalhost: true`) | **PASS** |
| Root HTML + Security Headers | `GET /` | `HTTP 200`, `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff` | `HTTP 200`, `9,040` bytes, CSP `default-src 'self'`, `nosniff` | **PASS** |
| Stylesheet Asset | `GET /styles.css` | `HTTP 200` | `HTTP 200`, `8,170` bytes | **PASS** |
| Application Bundle Asset | `GET /app.js` | `HTTP 200` (`index + css + js <= 150 KiB`) | `HTTP 200`, `66,336` bytes (`83,546` bytes total) | **PASS** |
| Health Endpoint | `GET /api/v1/health` | `HTTP 200`, `Cache-Control: no-store`, `apiVersion: "1.0.0"`, `staticAssetsReady: true` | `HTTP 200`, `Cache-Control: no-store`, `apiVersion: "1.0.0"`, `staticAssetsReady: true`, `status: "degraded"` (no backend attached) | **PASS** |
| Snapshot Fail-Closed Guard | `GET /api/v1/snapshot` (no backend sockets) | `HTTP 503` (never stale/fabricated data) | `HTTP 503` | **PASS** |
| Path-Traversal Rejection | `GET /../setup.py` | `HTTP 404` | `HTTP 404` | **PASS** |
| RFC 6455 WebSocket Handshake | `WS /ws/v1/session` | `101 Switching Protocols` + `welcome` frame (`apiVersion: "1.0.0"`) | `101` + `{"type": "welcome", "apiVersion": "1.0.0"}` | **PASS** |
| Graceful Shutdown | `SIGTERM` | Clean exit code `0` | Exit code `0` | **PASS** |

## Interactive Simulation & Real-Browser Operator Checklist (Next Operator Action)

To visually compare the live web UI against `inception/refined-mockups/mockups-preview.html` in a real browser on laptop and phone over LAN:
1. Run `.agents/skills/run-amr-project/scripts/run.sh web` (or `ros2 launch amr_bringup web_control_simulation.launch.py`).
2. Open the printed `http://localhost:8080/` URL on the laptop and `http://<lan-ip>:8080/` on a phone/tablet on the same Wi-Fi network.
3. Verify zero external network requests in browser DevTools, visual layout at `1440x900` / `200%` zoom / `360x740` mobile, `Take Control` -> `Stop Mapping` -> `Switch to Manual` -> hold D-Pad / `STOP` / `Spacebar` -> `Switch to Auto` -> `Resume`.
