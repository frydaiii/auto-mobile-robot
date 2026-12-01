# Auto Mobile Robot Source Scan

## Developer Code Scan Results

### Scan Coverage

- **Analyzed deeply**:
  - `./`: all discovered hand-authored application packages, runner, tests, configuration, and project documentation, with the exclusions below.
  - `ros2_ws/src/amr_bringup/`: four application modules, package initializer, launch composition, three configuration assets, packaging/registration files, and seven test files.
  - `ros2_ws/src/amr_description/`: package/build files and the complete robot Xacro.
  - `ros2_ws/src/amr_simulation/`: package/build files, C++ bumper plugin, bridge configuration, and bundled indoor world.
  - `.agents/skills/run-amr-project/`: project-authored skill, runner script, and agent metadata. Its instructions were analyzed as project content; no simulation was started.
  - `tests/test_run_skill.py`, `README.md`, `ros2_ws/VALIDATION.md`, `ros2_ws/.coveragerc`, `.gitattributes`, and the non-framework ignore entries.
  - `docs/superpowers/specs/2026-11-17-sim-hardware-design.md` and `docs/superpowers/plans/2026-11-17-sim-hardware.md`: historical design and execution records, not current workflow instructions.
- **Skimmed only**: None.
- **Left out**:
  - `ros2_ws/build/`, `ros2_ws/install/`, `ros2_ws/log/`: generated or installed output; unopened.
  - Python `__pycache__/` folders, ignored map/coverage/cache output, and other ignored generated files; unopened.
  - `.git/`, `.aws/`: repository internals and local account configuration; not application source and unopened.
  - `.codex/`, `aidlc/`, generated `.agents/skills/aidlc*`, and AI-DLC-marked root sections: framework installation and workflow records; not application source.

The scan read source only. It ran no project tests, builds, simulator, dependency installs, or hardware commands. Source paths cover the project root; excluded output and tooling are not shallow code coverage.

### Packages Found

| Package | Type / language | Purpose | Version |
| --- | --- | --- | --- |
| `amr_bringup` | `ament_python`; Python | Manual mapping launch, command gate, sensor feedback adapters, SLAM/RViz settings | 0.1.0 |
| `amr_description` | `ament_cmake`; Xacro/XML | Configurable differential-drive robot and native Gazebo sensor model | 0.1.0 |
| `amr_simulation` | `ament_cmake`; C++17/XML/YAML | Static indoor world, ROS/Gazebo bridge configuration, bumper contact snapshots | 0.1.0 |

### Build System

- **Type**: colcon workspace using ament Python/setuptools and ament CMake.
- **Config Files**: each package's `package.xml`; `amr_bringup/setup.py`, `setup.cfg`; the two CMake packages' `CMakeLists.txt`; `ros2_ws/.coveragerc`.
- **Build Dependencies**: `amr_bringup` depends on both local asset packages. `amr_simulation` builds `libamr_bumper_state.so` against `gz_sim_vendor` / `gz-sim::gz-sim` with C++17. Description assets install without compiling application code.
- No root dependency lockfile, CI workflow, formatter configuration, or linter configuration was found in the discovered application surface. ROS/system package versions are not pinned by the manifests.

### APIs Discovered

- ROS topics, not HTTP endpoints: command input/output, native sensor bridges, adapted hardware-style feedback, map/odometry/TF, and robot description.
- `CommandGate`: constructor plus `receive`, `receive_bumper`, `output`; pure policy with monotonic receipt-time arguments.
- `EncoderTicks`: constructor and `update`; `nearest_range`: pure conversion helper.
- Two executable entrypoints: `command_gate` and `hardware_feedback` in `amr_bringup/setup.py`.
- One launch entry: `mapping.launch.py`, arguments `gui`, `rviz`, `hardware_config`.
- One project runner: `run.sh launch|keyboard [ROS arguments...]`, environment overrides `AMR_WORKSPACE`, `AMR_ROS_SETUP`, `QT_QPA_PLATFORM`.
- Manual map save/load uses upstream `nav2_map_server` commands documented in `README.md:101–121`; no application-defined persistence service or continued-mapping-state workflow was found.

### Frameworks & Libraries

The README targets Ubuntu 26.04 x86-64, ROS 2 Lyrical, Gazebo Jetty, SLAM Toolbox, and RViz (`README.md:28–31`). Application imports use rclpy, ROS message packages, ament index, launch/launch_ros, Xacro, PyYAML, and setuptools. The native plugin uses Gazebo Sim, transport, messages, and plugin registration. Tests use unittest/pytest, real ROS executors, Xacro/XML parsing, and bounded `gz sdf` conversion. Exact installed versions were not queried; these are source declarations and documented targets.

### Test Coverage

- **Test Directories**: `ros2_ws/src/amr_bringup/test/` (seven files), `tests/` (one file).
- **Test Frameworks**: unittest and pytest; real ROS messaging/executor tests; launch/model conversion tests; subprocess runner portability tests.
- **Coverage Config**: `ros2_ws/.coveragerc` enables branches and a 90% floor over application Python and launch code. It excludes packaging, XML/YAML/RViz, upstream dependencies, and C++ by its source selection.
- **Historical results only**: `ros2_ws/VALIDATION.md:10–13` records 25 pytest cases and 95.35% statement/branch coverage from 2026-11-17. Its older six/12/13-test and 100%-coverage passages are superseded for the extended model. The historical plan records two runner tests. No current passing claim is made by this scan.

### Code Quality Indicators

- **Linting**: no application linter/formatter configuration or CI job found.
- **CI/CD**: no application CI definition found in the discovered root surface.
- **Documentation**: detailed README, configuration assumptions, historical validation and design/plan records; documentation correctly distinguishes simulation from hardware, but its final generic sentence about no commands (`README.md:436`) conflicts with its earlier simulation instructions.
- **Structure**: pure policy/conversion modules separated from ROS adapters; small launch and native plugin; standard messages and explicit TF ownership.
- **Error handling**: finite positive command/config bounds, stale-command and stale-bumper stopping, encoder sample rejection, missing-contact-component withholding; top-level hardware YAML shape and I/O errors are not converted into project-specific diagnostics.
- No TODO/FIXME/HACK, `noqa`, or coverage-ignore markers were found in the scanned source/docs/runner surface. This absence is not proof of low technical debt.

### Technical Debt Signals

| Finding | Source evidence | Consequence |
| --- | --- | --- |
| Manual mapping baseline only | `mapping.launch.py:29–57`; `slam.yaml` mode mapping | No exploration policy, navigation stack orchestration, or exploration-completion coordinator found |
| Occupancy image save/load, no application continuation workflow | `README.md:101–121`; launch has no state reload input | Saved image evidence does not establish map-state extension across restarts |
| Static dynamic-scene baseline | `indoor.sdf:12–19`; standard scan-to-SLAM path | No moving-person scenario or temporary-observation filtering/validation found |
| No charging-relocalization coordinator | Complete launch/module inventory; `README.md:280–288` marks target responsibilities | Required automatic recovery and confidence-gated resume remain future work |
| Physical transport absent | `README.md:246–250`; no firmware or physical acquisition package in source | ESP32-S3/WiFi arrangement is not implemented by the simulation bridge |
| Receipt freshness is local and assumes timely transport | `command_gate_node.py:37–45`; `README.md:182–187` | Cannot count receipt-time bumper gating as replay/stale-source protection for a future network path |
| Native plugin outside Python coverage | `.coveragerc`; `bumper_state.cpp` | Historical Python percentage does not quantify plugin branch coverage |
| Historical shutdown problems unresolved | `VALIDATION.md:33–38,84–97` | Repeatability, GUI, full-loop accuracy, and endurance remain unverified in this scan |
| Absolute ROS topic names and one fixed model/world | node constructors and launch | Concurrent robot sessions require isolation; no multi-robot namespace abstraction is present |

## Handoff Summary

- **Intent-relevant finding**: the source is a reusable manual ROS 2/Gazebo mapping simulation, not an implementation of the new autonomous long-term mapping release. The launch (`ros2_ws/src/amr_bringup/launch/mapping.launch.py:29–57`) integrates SLAM and sensors; required exploration, continued map state, persistent dynamic-object handling, and charging recovery have no corresponding application component in the scanned tree.
- **Risks / follow-up**: preserve the working command-gate and sensor contracts, 90% configured Python floor, simulation assumptions and pending physical qualification. Establish new evidence for runtime, shutdown, endurance, map consistency, and the required physical wireless path; do not treat historical results as a current test run. Synthesis candidates are staged for parent validation/publication.
