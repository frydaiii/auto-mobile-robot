# Observability Requirements — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Category | Requirement | Verification |
|---|---|---|---|
| `NFR8.1` | Deterministic Fault, Transition & Freshness Telemetry | Every `state` response on `operator.sock` / `physical_operator.sock` MUST expose deterministic `hardwareInhibited`, `faultReason`, `transitionState`, `stationary`, and `health`; every `status` response on `laptop_status.sock` MUST expose source-event `poseMonotonicNs`, `mapMonotonicNs`, `poseValid`, `canResume`, and `faultReason`; `PhysicalMotionGate` MUST emit structured secret-free JSON events via `adapter.event()` for inhibitions, manual mode switches, `<= 180 ms` manual drive-lease expiries, and explicit `clear_inhibit` recoveries | Unit tests verifying exact `faultReason` transitions, monotonic timestamps under sensor stalls, and secret-free structured event logs |
