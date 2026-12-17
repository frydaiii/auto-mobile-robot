# Reliability Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Fail-Closed Patterns (`NFR5.1`, `NFR5.2`, `NFR9.1`)

- **Monotonic Deadman Tick (`50 ms`)**: Evaluates both `ManualDriveLease` expiry (`180 ms` physical / `280 ms` sim -> `{"op": "stop", "reason": "lease_expired"}`) and `ControlLease` stale-tab expiry (`3000 ms` -> `{"op": "stop", "reason": "expired"}` + `control_demoted`) purely from `time.monotonic_ns()`.
- **Graceful Backend Degradation**: All `LocalUnixIpcClients` calls catch `OSError`, `TimeoutError`, `JSONDecodeError`, and `zlib.error`, surfacing `BACKEND_UNAVAILABLE` cleanly while retrying automatically on subsequent `200 ms` / `1000 ms` polls.
- **Deferred Startup Initialization**: If `--startup-mode` cannot reach `operator.sock`/`physical_operator.sock` on immediate startup, background polling retries `init_autonomous` (or `mode: manual`) once the motion gate socket becomes reachable.
- **Coverage & Evidence Discipline**: `pytest` + `coverage` (`branch = True`, `fail_under = 90`) across all `web_control/*.py`; software verification never certifies physical hardware readiness.
