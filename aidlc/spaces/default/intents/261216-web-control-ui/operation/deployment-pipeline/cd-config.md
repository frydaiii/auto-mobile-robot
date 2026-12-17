# CD Pipeline Configuration — `web-control-ui`

## Upstream Provenance

Derived from `ci-config.md`, `quality-gates.md`, `u1`–`u4` `infrastructure-specification.md` and `cicd-pipeline.md`, `docs/release-packaging.md`, `team.md`, `project.md`, and `operation.md`.

## Delivery Flow (100% Offline Operator Deployment, `\$0` Cloud Cost)

```mermaid
flowchart LR
    Commit["Reviewed Commit on Protected main"] --> Qual["CI Qualification (lint + quick + c4 + c5 + c6)"]
    Qual --> Pack["package: scripts.amr_release build -> amr-<ver>.tar.gz + release-evidence.json"]
    Pack --> Download["Operator Downloads Bundle + Evidence"]
    Download --> Verify["Offline Verify: python3 -m scripts.amr_release verify"]
    Verify --> SimEnv["Side-by-Side Install: $HOME/amr/<ver>/ (Laptop Simulation Smoke)"]
    SimEnv --> Bench["Supervised Physical Bench & Floor Commissioning (NFR9)"]
    Bench --> Prod["Physical Robot Profile (physical_mapping.launch.py with_web_gateway:=true)"]
```
<!-- Text fallback: A reviewed commit on protected main passes CI qualification (lint, quick, c4, c5, c6) and package builds amr-<version>.tar.gz plus release-evidence.json. The operator downloads both files, verifies SHA-256 and provenance offline via scripts.amr_release verify, extracts side-by-side into $HOME/amr/<version>/ for laptop simulation smoke, and then performs supervised physical bench and floor commissioning (NFR9) before enabling physical robot operation. -->

## Release Assembly & Verification Commands

1. **Automated Candidate Assembly (`.github/workflows/amr-release.yml` `package` job)**:
   ```bash
   python3 -m scripts.amr_release build \
     --output "$RUNNER_TEMP/amr-release" \
     --version "$CANDIDATE_VERSION"
   ```
   - Rebuilds clean non-symlinked ROS 2 overlay + `web-control-ui/dist/*` staged into `share/amr_bringup/web_static/`.
   - Validates explicit payload allowlist (`scripts/release_archive.py`: `amr_web_gateway`, `amr_bringup/web_control/*.py`, `share/amr_bringup/web_static/*`, `web_control_simulation.launch.py`) and SHA-256 manifest.
   - Runs relocated offline `smoke_installed_ros` verifying `web_control_simulation.launch.py --show-args` and `amr_web_gateway` HTTP `200` on `/` (with `Content-Security-Policy: default-src 'self'` + `nosniff`) and `/api/v1/health` (`no-store`).
2. **Offline Operator Integrity & Provenance Verification**:
   ```bash
   python3 -m scripts.amr_release verify \
     "$HOME/Downloads/amr-<ver>/amr-<ver>.tar.gz" \
     "$HOME/Downloads/amr-<ver>/release-evidence.json"
   ```
3. **Side-by-Side Operator Installation (Immutable Per-Version Prefix)**:
   ```bash
   mkdir -p "$HOME/amr/<ver>"
   tar -xzf "$HOME/Downloads/amr-<ver>/amr-<ver>.tar.gz" -C "$HOME/amr/<ver>"
   source /opt/ros/lyrical/setup.bash
   source "$HOME/amr/<ver>/ros/local_setup.bash"
   ```

## Local Feature Toggle Configuration (Zero Cloud Dependencies)

| Launch / Runtime Toggle | Default | Purpose / Abort-Safe Override |
| --- | --- | --- |
| `web_control_simulation.launch.py` (`startup_mode`) | `autonomous` | Unified simulation + offline Web Control UI primary entry point; override `startup_mode:=manual` if testing manual-first |
| `laptop_mapping.launch.py` (`with_web_gateway`) | `false` | Opt-in web gateway attachment to existing standalone mapping profile (`with_web_gateway:=true`) |
| `physical_mapping.launch.py` (`with_web_gateway`) | `false` | Opt-in web gateway attachment to physical robot host profile while keeping `robot.psk` and C3 UDP strictly isolated (`with_web_gateway:=true`) |
| `web_host` / `web_port` | `0.0.0.0` / `8080` | Bind LAN-accessible local operator gateway or restrict to `web_host:=127.0.0.1` for laptop-only operation |
| `ROS_AUTOMATIC_DISCOVERY_RANGE` | `LOCALHOST` | Hard-locked to prevent ROS 2 DDS leakage over Wi-Fi LAN (`C-01`) |
| ESP32-S3 `CONFIG_AMR_MAX_DUTY` | `0` | Shipped motion-disabled in release firmware binaries; operator enables only during supervised physical commissioning (`NFR9`) |

## Security & Operational Guardrails

- Zero secrets (`robot.psk`, Wi-Fi credentials) or user map stores are ever packaged inside `amr-<version>.tar.gz`; they reside strictly outside `$HOME/amr/<version>/` with `0600` / `0700` owner-only permissions.
- Every local installation step is reversible with zero data loss by switching back to the previous `$HOME/amr/<prev-version>/` prefix (`rollback-runbook.md`).
