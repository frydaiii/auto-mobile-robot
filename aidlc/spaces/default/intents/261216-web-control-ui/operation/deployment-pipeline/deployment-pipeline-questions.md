# Deployment Pipeline Clarifying Questions — `web-control-ui`

All five deployment pipeline decisions are already settled by the project owner's affirmed rules (`team.md` §Deployment, `project.md` §Forbidden/§Mandated), `docs/release-packaging.md`, and `u4` `infrastructure-specification.md` / `cicd-pipeline.md`. No new blocking questions remain.

## Q1: Deployment Strategy
- **Status**: Pre-affirmed (`team.md` §Deployment, `docs/release-packaging.md`)
- **Answer**: **Versioned side-by-side local installation** (`$HOME/amr/<version>/`) from verified relocatable offline archives (`amr-<version>.tar.gz` + `release-evidence.json`) on the Ubuntu 26.04 LTS operator laptop, with separate operator-controlled ESP32-S3 firmware flashing (`firmware/esp32_robot_controller/COMMISSIONING.md`). Zero cloud load balancers or container orchestration (`\$0` cloud budget).

## Q2: Environment Promotion Gates
- **Status**: Pre-affirmed (`ci-config.md`, `quality-gates.md`, `docs/release-packaging.md`)
- **Answer**: `Local Dev / Simulation` (`amr_release_checks.sh quick` + `run.sh web`) -> `CI Qualification` (`workflow_dispatch` on protected `main`: `lint` + `quick` + `authorize` + `c4`/`c5`/`c6` + `package`) -> `Laptop Simulation Install` (`scripts.amr_release verify` + extract `$HOME/amr/<version>/` + offline HTTP/WS smoke) -> `Physical Robot Production` (operator-supervised bench & low-speed floor commissioning per `NFR9`).

## Q3: Approval Workflows for Production
- **Status**: Pre-affirmed (`team.md` §Deployment, `requirements.md` `NFR9`)
- **Answer**: Explicit operator control at every physical boundary: manual `workflow_dispatch` on protected `main`, local cryptographic archive verification (`scripts.amr_release verify`), and mandatory supervised bench/floor commissioning sign-off before enabling physical motor duty (`CONFIG_AMR_MAX_DUTY=0` shipped by default in firmware binaries).

## Q4: Rollback Procedure
- **Status**: Pre-affirmed (`docs/release-packaging.md`, `operation.md`)
- **Answer**: Stop active ROS 2 / `amr_web_gateway` session cleanly (`SIGTERM` -> zeroed velocity + socket unlink), keep external operator map data and `robot.psk` untouched outside `$HOME/amr/<version>/`, verify the retained previous known-good archive `amr-<prev-version>.tar.gz`, and source `$HOME/amr/<prev-version>/ros/local_setup.bash` in a clean shell.

## Q5: Feature Flag & Runtime Toggle Strategy
- **Status**: Pre-affirmed (`project.md` §Forbidden — 100% offline, zero cloud SaaS)
- **Answer**: Local ROS 2 launch arguments and CLI flags (`with_web_gateway:=true|false`, `startup_mode:=autonomous|manual`, `web_host:=0.0.0.0|127.0.0.1`, `web_port:=8080`), with zero external SaaS feature-flag services (no AWS AppConfig or CloudWatch Evidently).
