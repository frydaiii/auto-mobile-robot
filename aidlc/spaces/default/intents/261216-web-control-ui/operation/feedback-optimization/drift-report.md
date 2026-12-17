# Configuration & Asset Drift Report — `web-control-ui`

## Upstream Provenance

Verifies deployed local files against `u4` `infrastructure-specification.md`, `operation/environment-provisioning/environment-inventory.md`, `operation/deployment-execution/deployment-log.md`, and `operation/observability-setup/dashboards.md`. (No cloud AWS Config or Trusted Advisor resources exist in this `\$0`-cloud offline repository.)

## Live Drift Audit Results

| Artifact / Surface | Expected State | Verified State | Drift Status |
| --- | --- | --- | --- |
| `web-control-ui/dist/` vs. `ros2_ws/src/amr_bringup/web_static/` | Byte-for-byte SHA-256 match across all 4 files (`C-PKG-01`) | `index.html` (`cf5e66a4cf97`), `styles.css` (`1237bbe89813`), `app.js` (`d09c304b8756`), `asset-manifest.json` (`d84ac4b4c658`) match 100% | **NO DRIFT** |
| Local `ros2_ws/install/` overlay | Built from current `ros2_ws/src/` (`web_control_simulation.launch.py`, `amr_web_gateway`, `web_static/`) | Rebuilt in `environment-provisioning` (`5.74 s`), verified by `deployment-execution` smoke (`exit 0`) | **NO DRIFT** |
| Release archive allowlist (`scripts/release_archive.py` & `scripts/amr_release.py`) | In sync with packaged web gateway, modules, static bundle, and launch files (`project.md` §Mandated) | Verified by `tests/test_release_{archive,cli,evidence}.py` (`40/40`, `98%` scripts branch coverage) | **NO DRIFT** |
| CI workflow (`.github/workflows/amr-release.yml` & `scripts/amr_release_checks.sh`) | Enforces `>= 90%` coverage across Python, JS, and C++ plus offline web smoke | Validated YAML, `bash -n`, LF/shebangs, and live `quick` pass (`exit 0`) | **NO DRIFT** |
| Security & safety posture (`LOCALHOST` DDS, `0700` IPC, `0600` `robot.psk`, `STOP != EMERGENCY STOP`, `NFR9`) | Unmodified fail-closed controls across all layers | Verified by `lint.mjs`, `test_u1`–`test_u4`, and live HTTP CSP/traversal smoke | **NO DRIFT** |

## Drift Guardrails Going Forward

- `ros2_ws/src/amr_bringup/test/test_u4_web_control_launches.py` automatically fails if `web_static/` diverges from `web-control-ui/dist/asset-manifest.json`.
- `scripts/amr_release_checks.sh quick` automatically rebuilds and syncs `web-control-ui/dist/` -> `web_static/` and verifies `>= 90%` coverage on every commit.
