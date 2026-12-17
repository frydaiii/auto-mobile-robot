# CI/CD & Verification Pipeline — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `scalability-design.md`, `reliability-design.md`, `observability-design.md`, `logical-components.md`, `components.md`, `functional-spec.md`, and `contract-summary.md`.

## Automated Local & CI Checks

- **Unit & Integration Suites (`ros2_ws/src/amr_bringup/test/test_u2_web_control_*.py`)**: Executed automatically by `bash scripts/amr_release_checks.sh quick` (`python3 -m coverage run -m pytest src/amr_bringup/test` with `ros2_ws/.coveragerc` enforcing `branch = True` and `fail_under = 90`).
- **Lint & Style**: Conforms to `ruff.toml` (`line-length = 120`, `E`/`F`/`W`, single/preserved quotes, space indentation, LF endings).
- **Offline Smoke & Packaging Handoff**: `U2` exposes `amr_web_gateway` with deterministic exit codes (`0`/`2`/`3`) and HTTP `200` `/api/v1/health` + `/` serving so `U4` integrates `unshare --net` offline smoke verification and `scripts/release_archive.py` allowlist coverage seamlessly.
