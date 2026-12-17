# Client Observability & Diagnostics Design — `u3-web-control-ui`

## Upstream Provenance

Derived from `performance-design.md`, `security-design.md`, `logical-components.md`, `functional-spec.md`, and `contract-summary.md`.

## 1. Operator-Facing Runtime Health Signals (`NFR8.1`, `NFR2.1`, `NFR4.2`)

- **Top Status Header (5 Paired Icon + Text Badges)**: Continuously surfaces Connection (`Connected`/`Reconnecting`/`Disconnected`), Map State (`Known Map`/`Discovering Map`/`No Map Loaded`), Robot Mode (`Autonomous`/`Manual`), Control Ownership (`Controlling`/`Read-Only · No Active Controller`/`Read-Only · Controlled Elsewhere`), and Pose Status (`Localized`/`Pose Unavailable`).
- **Prioritized `InhibitBanner`**: Surfaces plain-language escaped alerts (`offline > host_inhibit > demotion_notice > command_rejection`) without ever rendering raw JavaScript stack traces or host secrets (`NFR3.2`, `NFR8.1`).
- **Independent Freshness Timers**: `250 ms` local timer updates `"Last updated Xs ago"` whenever effective pose age exceeds `1000 ms` (including silent WebSockets) or active discovery map age exceeds `3000 ms` (`mapClassification === 'discovering'` and `mappingPhase` in `running | recovering`).
- **Zero External Telemetry**: No third-party analytics, beacons, crash reporters, or remote log shipping (`NFR3.1`).
