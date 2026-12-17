# Infrastructure Specification — `u3-web-control-ui`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md` (`C-PKG-01`, `C-UI-01`, `C-UI-02`) — consolidating `scalability-design`, `reliability-design`, and `observability-design` for this local offline static frontend unit.

## 1. Local Offline Delivery Topology (`\$0` Cloud / Zero AWS)

- **Target Environment**: Static browser bundle served locally over LAN/loopback by `u2-web-control-gateway` (`amr_web_gateway` on Ubuntu 26.04 LTS operator laptop) to evergreen desktop and mobile browsers (`360 px`–`1920+ px`). Zero cloud infrastructure, zero AWS resources, zero external CDNs (`NFR3.1`, `NFR5.1`).
- **Workspace Layout (`web-control-ui/`)**:
  - `web-control-ui/package.json` — `"type": "module"`, zero `dependencies`/`devDependencies`, offline `build`, `lint`, `test` scripts.
  - `web-control-ui/src/` — `index.html`, `styles.css`, `protocol.js`, `store.js`, `camera.js`, `drive_controller.js`, `renderer.js`, `app.js`.
  - `web-control-ui/scripts/` — `build.mjs` (offline bundler + `node --check` + `C-PKG-01` manifest generator), `lint.mjs` (syntax, style, and security sink checks), and `test.mjs` (Node test runner with `>= 90%` line/branch/function coverage enforcement).
  - `web-control-ui/test/` — headless Node.js unit, component, canvas, deadman timer, XSS, and integration suites (`>= 90%` line, branch, and function coverage).
  - `web-control-ui/dist/` — reproducible build output: `index.html`, `styles.css`, `app.js`, and `asset-manifest.json` (`schemaVersion: "1.0.0"`, `entrypoint: "index.html"`, `files: [{path, sha256, bytes}]` excluding `asset-manifest.json` itself).
- **Cross-Unit Boundary (`C-PKG-01`)**: `U3` writes exclusively under `web-control-ui/`. `U4` (`u4-launch-and-packaging`) copies `web-control-ui/dist/` into `ros2_ws/src/amr_bringup/web_static/`, registers it in `setup.py`, and allowlists it in `scripts/release_archive.py`.
- **Direct Monetary Cost**: `\$0/month` (first-party Apache-2.0 source + MIT Node.js build/test tooling).
