# CI/CD Build, Lint & Coverage Design — `u3-web-control-ui`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `logical-components.md`, `functional-spec.md`, `components.md`, and `contract-summary.md` (`C-PKG-01`).

## 1. Offline Build, Lint & Test Commands

All commands run 100% offline with zero npm installs (`NFR3.1`, `NFR5.1`):

1. **Build & `C-PKG-01` Manifest Generation**:
   `node web-control-ui/scripts/build.mjs`
   - Bundles `src/*.js` -> `dist/app.js`, copies `src/index.html` & `src/styles.css`, runs `node --check web-control-ui/dist/app.js`, enforces zero external URLs / inline `<script>` / `<style>` / `style=` / data URIs / `EMERGENCY STOP`, checks total bundle size `<= 150 KiB`, and writes byte-reproducible `web-control-ui/dist/asset-manifest.json` with `files[]` sorted by POSIX `path`.
2. **Static Lint & Security Check**:
   `node web-control-ui/scripts/lint.mjs`
   - Runs `node --check` on every `.js`/`.mjs` under `web-control-ui/{src,scripts,test}` (plus `dist/app.js` when `dist/` is present), enforces LF endings, `<= 120` char lines, zero trailing whitespace, and runs static XSS/CSP/safety-label bans (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `new Function`, `javascript:`, `<style`, inline `<script>` without `src=`, inline `style=`, `/['"(]\s*data:/i`, `http://`, `https://`, `EMERGENCY STOP`, `E-STOP`) across `src/` and `dist/`.
3. **Unit, Component, Performance & `>= 90%` Coverage Verification**:
   `node web-control-ui/scripts/test.mjs`
   - Executes `node --test --experimental-test-coverage --test-coverage-lines=90 --test-coverage-branches=90 --test-coverage-functions=90 --test-coverage-include='web-control-ui/src/**/*.js'` (automatically appending `--test-coverage-include-all` when supported by the installed Node runtime) across `web-control-ui/test/*.test.js`, verifying `>= 90%` line, branch, and function coverage across all 6 source modules (`NFR1.1`–`NFR9.1`).

## 2. CI Handoff to `u4-launch-and-packaging`

- `U4` adds Node.js (`>= 24` / `>= 26.7`) availability in `.github/workflows/amr-release.yml` (`lint` and `quick` jobs), invokes `node web-control-ui/scripts/build.mjs` followed by `node web-control-ui/scripts/lint.mjs` in `lint` (so `dist/` is always freshly built and verified on clean checkouts), and invokes `node web-control-ui/scripts/build.mjs` + `node web-control-ui/scripts/test.mjs` in `scripts/amr_release_checks.sh quick` (`NFR5.1`, `NFR9.1`).
