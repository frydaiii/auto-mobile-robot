# Feedback & Optimization Clarifying Questions — `web-control-ui`

All five operational review questions are grounded directly in the completed `observability-setup`, `deployment-execution`, `incident-response`, and `performance-validation` evidence.

## Q1: Are SLOs Being Met? What Is the Error Budget Burn Rate?
- **Status**: Verified (`slo-report.md`)
- **Answer**: Yes — every baseline SLI (`SLO-01` through `SLO-06`) passed with `0.0%` error rate and `0.0%` error budget burn during deployment smoke and 6-tab load validation (`performance-validation/test-results.md`). Ongoing 30-day rolling tracking begins as soon as the operator runs live sessions.

## Q2: Are There Cost Optimization Opportunities?
- **Status**: Verified (`cost-analysis.md`)
- **Answer**: Direct infrastructure and dependency spend is already **`\$0.00 / month`** (zero cloud services, zero paid APIs, zero third-party npm/PyPI runtime packages). Future optimization focuses on local laptop CPU/battery efficiency and CI runner duration (`~36 s` local `quick` check).

## Q3: Is There Configuration or Infrastructure Drift?
- **Status**: Verified (`drift-report.md`)
- **Answer**: Zero drift — SHA-256 checksums across `web-control-ui/dist/` and `ros2_ws/src/amr_bringup/web_static/` match byte-for-byte, `ros2_ws/install/` is rebuilt in sync, and `scripts/release_archive.py` allowlists match all installed entry points and assets.

## Q4: What User Behavior & Operator Insights Suggest Next-Iteration Features?
- **Status**: Captured in `feedback-loop.md`
- **Answer**: Candidate v2 ideation items (preserving v1 exclusions `EX-01`–`EX-04`): headless Chromium/Playwright CI visual & accessibility verification, optional in-browser saved-map creation/selection (`EX-01` follow-up), Nav2 click-to-goal waypoint navigation (`EX-02` follow-up), and live LiDAR scan/costmap overlays.

## Q5: What Operational Toil Can Be Automated?
- **Status**: Captured in `feedback-loop.md`
- **Answer**: Adding a one-command local log-bundle collector (`scripts/collect_web_diagnostics.sh`) for `incident-plan.md` evidence capture, adding `ruff`/`shellcheck`/`clang-format` to local dev bootstrap scripts, and adding an optional headless Playwright job in CI for automated real-browser visual regression checks.
