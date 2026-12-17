# Unit Test Instructions — `u3-web-control-ui`

## Unit-Scoped Build, Lint & Test Commands

Run from the repository root (`/home/manh/Desktop/Code/auto-mobile-robot`) with zero internet access:

```bash
node web-control-ui/scripts/build.mjs
node web-control-ui/scripts/lint.mjs
node web-control-ui/scripts/test.mjs
```

## Coverage & Verification Expectations

- `node web-control-ui/scripts/test.mjs` runs Node.js built-in V8 test coverage enforcing `>= 90%` line, branch, and function coverage across ALL `web-control-ui/src/**/*.js` files (`protocol.js`, `store.js`, `camera.js`, `drive_controller.js`, `renderer.js`, `app.js`).
- `node web-control-ui/scripts/build.mjs` verifies zero external `http://`/`https://` references, zero inline scripts/styles/data URIs, `node --check web-control-ui/dist/app.js`, bundle size `<= 150 KiB`, and deterministic `web-control-ui/dist/asset-manifest.json` (`C-PKG-01`).
- `node web-control-ui/scripts/lint.mjs` enforces `node --check`, LF endings, `<= 120` char lines, zero trailing whitespace, and static XSS/CSP/`STOP != EMERGENCY STOP` safety checks.
- Full repository regression command (`bash scripts/amr_release_checks.sh quick`) must also remain green with zero regressions.
