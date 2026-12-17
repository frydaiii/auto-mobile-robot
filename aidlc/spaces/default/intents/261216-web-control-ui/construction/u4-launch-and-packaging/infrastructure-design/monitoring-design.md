# Monitoring & Health Verification Design — `u4-launch-and-packaging`

## Upstream Provenance

Derived from `security-design.md`, `components.md`, `contract-summary.md` (`C-UI-01`, `C-RUN-01`), and `NFR8.1`.

## Local Health, Smoke & Resource Probes

1. **Offline Gateway Smoke Probe (`scripts/amr_release_checks.sh quick` & `scripts/amr_release.py`)**:
   - Starts `amr_web_gateway --host 127.0.0.1 --port <ephemeral> --profile simulation --runtime-dir <0700-dir> --static-dir <installed-web_static>`.
   - Verifies stdout startup banner (`AMR Web Control UI (local): http://localhost:<port>/`).
   - Verifies HTTP `200` on `/` with `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`.
   - Verifies HTTP `200` JSON on `/api/v1/health` with `apiVersion == "1.0.0"`, `staticAssetsReady == true`, `Cache-Control: no-store`.
   - Terminates gateway via `SIGTERM` and asserts clean exit code `0`.
2. **Static Asset Budget Verification (`NFR8.1`)**:
   - `web-control-ui/scripts/build.mjs` checks that compiled bundle size stays `<= 150 KiB` and zero external `http://` / `https://` asset URLs exist.
3. **Structured Report Outputs (`$work/reports/`)**:
   - `repository-tests.json` (root `unittest` results)
   - `scripts-coverage.json` (root `scripts/` Python branch coverage)
   - `web-control-ui-test.json` (frontend JS line/branch/function coverage)
   - `firmware-host.xml` & `cpp-coverage.json` (`firmware/esp32_robot_controller/core/*.hpp` + `amr_simulation` `gcov` line coverage)
   - `colcon-pytest.xml`, `coverage-pytest.xml`, and `coverage.json` (`ros2_ws/` Python branch coverage)
   - `web-smoke.json` (offline HTTP smoke check result)
   - `status.json` (overall run exit status & source commit SHA)
