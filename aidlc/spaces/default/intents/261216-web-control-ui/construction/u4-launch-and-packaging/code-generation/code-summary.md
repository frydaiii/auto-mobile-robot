# Code Summary — `u4-launch-and-packaging`

## Upstream Provenance

Implemented against `code-generation-plan.md`, `unit-test-instructions.md`, `infrastructure-specification.md`, `monitoring-design.md`, `cicd-pipeline.md`, `security-design.md`, `contract-summary.md` (`C-PKG-01`, `C-RUN-01`), `unit-of-work.md`, `requirements.md`, `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, and `accessibility-checklist.md`.

## Files Created & Modified

| File | Responsibility |
| --- | --- |
| `ros2_ws/src/amr_bringup/web_static/{index.html,styles.css,app.js,asset-manifest.json}` & `ros2_ws/src/amr_bringup/setup.py` | Stages and installs compiled `U3` offline static assets (`83,546` bytes `<= 150 KiB`) into `share/amr_bringup/web_static/`. |
| `ros2_ws/src/amr_bringup/launch/web_control_simulation.launch.py` | Unified primary simulation + offline Web Control UI launch composing Gazebo Sim, `SimulationProfile` (`startup_mode:='autonomous'`), `LaptopMappingService`, `slam_toolbox`, and `amr_web_gateway` with auto-provisioned `0700` dirs and `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. |
| `ros2_ws/src/amr_bringup/launch/{simulation_profiles,laptop_mapping,physical_mapping}.launch.py` | Adds optional `startup_mode` and `with_web_gateway` (`web_host`, `web_port`, `web_static_dir`) wiring while preserving legacy launch contracts, `robot.psk` isolation, and `100%` launch file branch coverage (`test_u4_web_control_launches.py`). |
| `ros2_ws/src/amr_bringup/amr_bringup/web_control/server.py` | Manifest-backed static asset allowlist (`_load_static_allowlist`) supporting both `colcon build --symlink-install` and relocated release installs with zero path-traversal exposure. |
| `.agents/skills/run-amr-project/{scripts/run.sh,SKILL.md}`, `README.md`, `docs/release-packaging.md` | Adds `run.sh web` mode rebuilding/staging `web-control-ui` and launching `web_control_simulation.launch.py`, preserves `launch`/`keyboard` modes, and keeps `NFR9` hardware commissioning boundaries explicit. |
| `scripts/release_archive.py`, `scripts/amr_release.py`, `tests/test_{release_archive,release_cli,release_evidence,run_skill,hw_verify}.py` | Syncs release archive allowlists (`amr_web_gateway`, `amr_bringup/web_control/*.py`, `share/amr_bringup/web_static/*`), adds offline gateway HTTP `200`/CSP smoke checks to `smoke_installed_ros()`, and brings root `scripts/` to **`98%` branch coverage** (`40/40` tests). |
| `firmware/esp32_robot_controller/host/{CMakeLists.txt,test_endpoint.cpp}` & `ros2_ws/src/amr_simulation/{CMakeLists.txt,include/amr_simulation/profile_core.hpp,src/bumper_state.cpp,src/mode_profile_system.cpp,test/*}` | Adds `u3_endpoint` and `u4_amr_simulation` C++17 host unit tests achieving **`97.60%` firmware core** and **`100.00%` `amr_simulation` core** `gcov` line coverage. |
| `scripts/amr_release_checks.sh` & `.github/workflows/amr-release.yml` | Enforces `>= 90%` automated coverage across Python (`ros2_ws/` + `scripts/`), JS (`web-control-ui/`), and C++ (`firmware/` + `amr_simulation/`), plus offline web-gateway HTTP smoke verification (`unshare --net` when supported) and CI frontend build/lint checks. |
