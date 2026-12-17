# Cost & Local Resource Efficiency Analysis — `web-control-ui`

## Upstream Provenance

Aligned with `requirements.md` (`NFR4`, `NFR7`, `C-08`), `operation/environment-provisioning/environment-inventory.md`, `operation/deployment-execution/deployment-log.md`, and `operation/performance-validation/test-results.md`.

## Cloud & Monetary Cost Analysis (FinOps Equivalent)

| Cost Category | AWS / Cloud Equivalent | Actual Implementation | Monthly Direct Cost |
| --- | --- | --- | ---: |
| Compute & Hosting | EC2 / ECS / Lambda | Local Ubuntu 26.04 LTS operator laptop (`amr_web_gateway` Python stdlib) | **`\$0.00`** |
| Static Frontend & CDN | S3 + CloudFront | Local bundled `web_static/` (`83,546` bytes, `0` npm deps, offline) | **`\$0.00`** |
| Observability & Logs | CloudWatch / X-Ray | Local JSON stderr audit logs + `/api/v1/health` + browser HUD | **`\$0.00`** |
| CI & Artifact Storage | CodeBuild / ECR / S3 | GitHub Actions (`ubuntu-26.04` + optional self-hosted `amr-qualification`) | **`\$0.00`** |
| Software Licenses | Commercial SaaS | 100% permissive OSS / stdlib (`MIT`/`Apache-2.0`/`PSF`) | **`\$0.00`** |
| **Total Recurring Spend** | — | **100% Local Offline Stack** | **`\$0.00 / month`** |

## Local Workstation Compute & Battery Efficiency

- **Measured Steady-State Footprint (`6` concurrent WS tabs)**: `27.61 MiB` RSS (`0.12%` of the laptop's `22 GiB` RAM) and `0.40%` of one CPU core — leaving >99% of CPU headroom for Gazebo Sim 10, `slam_toolbox`, and Nav2.
- **Optimization Opportunities (Zero-Cost)**:
  1. Skip re-encoding unchanged map revisions (already implemented via `(mapId, mapRevision)` `zlib` level-1 cache in `StreamedMapServer` and `knownRevision` short-circuit).
  2. In `web-control-ui`, pause redundant `requestAnimationFrame` repaints when neither map revision, pose, nor camera transform has changed (reduces mobile tablet/phone battery draw during idle `Read-Only Viewing`).
  3. Cache ROS apt packages or build artifacts in CI `quick` only if CI wall-clock time grows beyond the `45 min` job budget (currently fast and clean).
