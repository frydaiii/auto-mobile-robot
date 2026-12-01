# Release Packaging Monitoring Design

## Metrics and KPIs

| Metric | Source | Threshold | Why it matters |
| --- | --- | --- | --- |
| Application Python coverage | Existing branch-aware coverage configuration | At least 90% | Protects the approved coverage floor. |
| Required software verification | C4–C6 outcome manifest | Every configured required check passes for the candidate revision | Attaches meaningful acceptance evidence to the candidate. |
| Archive integrity | Clean extraction and digest verifier | All declared payload digests and archive link checks pass | Verifies the downloadable assembly. |
| Profile and revision attribution | Release evidence | Every evidence entry identifies its profile, environment, source revision, and interface version | Keeps software and hardware evidence distinguishable. |

## Alerts

| Alert | Condition | Severity | Routes to |
| --- | --- | --- | --- |
| Verification blocked | Any required test, compatibility check, coverage gate, or job timeout fails | Release blocker | CI job summary and maintainers |
| Archive rejected | Digest, archive extraction, or runtime smoke check fails | Release blocker | CI job summary and maintainers |
| Physical check pending | Supervised commissioning evidence is absent | Status | Commissioning record and operator instructions |

## SLIs and SLOs

| SLI | SLO target | Measurement window |
| --- | --- | --- |
| Published artifact verification | 100% of published archives carry matching source, digest, and successful software evidence | Each publication |
| Required-check visibility | Job result includes the outcome of each required check that ran and identifies any check skipped or unable to run | Each verification run |

## Logs and Tracing

Associate artifacts and structured logs with the CI run and attempt, source revision, profile, and check name. Include exit status, duration, and test output references. Keep robot credentials and operator-owned map data out of logs. Use the CI summary and versioned commissioning record to expose pending checks.

## Sources

- [Security design](../nfr-design/security-design.md)
- [C4–C6 contract](../../../inception/contract-design/contract-summary.md)
