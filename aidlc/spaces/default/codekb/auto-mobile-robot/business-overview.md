# Existing Product and Business Overview

## Purpose and Beneficiary

This repository develops an affordable indoor differential-drive robot for a personal prototype. Its README describes a broad roadmap for docking and failure recovery, while its implemented software is a manual-driving and mapping simulation. Hardware is still at component selection and qualification (`README.md:3–5,230–237`). The broader docking roadmap is not evidence of implemented docking, and does not expand the active long-term mapping intent's manual-charging boundary.

## Existing Functionality

- Launch a self-contained 6 × 6 m Gazebo indoor scene and a configurable robot, with optional Gazebo/RViz windows.
- Drive using upstream keyboard teleoperation through a command gate that limits body/wheel speed and stops on expired commands, missing/stale bumpers, or contact.
- Obtain simulated LiDAR, wheel odometry/joints, quantized encoder counts, raw IMU, two range readings, and three bumper states.
- Build and visualize a 2D map using upstream SLAM Toolbox and RViz.
- Manually save/reload an occupancy map using upstream Nav2 map tools; this is not continued-mapping-state persistence.
- Run documented tests and commissioning-style software checks; this scan did not execute them.

Evidence: `ros2_ws/src/amr_bringup/launch/mapping.launch.py:29–57`, `command_gate.py:24–60`, `hardware_feedback_node.py:17–67`, and `README.md:75–131`. The owner clarified that no physical bumpers are installed for now (`README.md:95–103`); the bumper states above are simulated. See the [motion-gate hardware boundary](api-documentation.md#current-physical-bumper-availability).

## Operator Journey

The operator installs the documented dependencies, launches the workspace through the repository runner, opens a separate keyboard terminal, drives the scene while inspecting RViz, and saves the occupancy map manually. Process shutdown is operator-controlled. The runner can launch headlessly but LiDAR rendering still needs an EGL/software rendering path (`README.md:70–73`).

## Gap to the Active Intent

No application implementation was found for autonomous exploration, mapping-state continuation across restarts, preserving a persistent map against temporary obstacles, automatic charging-relocalization and confidence-gated resumption, exploration-completion reporting, or physical ESP32-S3/WiFi sensor integration. The static world and existing tests do not demonstrate those outcomes. These are gaps to the approved intent, not recommendations to change its scope.

The current simulation and pure policy/conversion modules are reusable foundations. Physical readiness, two-hour endurance, repeated map continuation, dynamic-map cleanliness, and wall alignment remain separate evidence obligations. See [architecture](architecture.md), [component inventory](component-inventory.md), and [quality assessment](code-quality-assessment.md).

## Evidence Limits

Source-only analysis at the commit recorded in [the run record](reverse-engineering-timestamp.md). Historical results in `ros2_ws/VALIDATION.md` are attributed there; this analysis ran no tests, builds, or hardware programs.
