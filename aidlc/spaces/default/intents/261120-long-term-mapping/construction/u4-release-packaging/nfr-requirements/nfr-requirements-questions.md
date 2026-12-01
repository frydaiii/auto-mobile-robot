# Release Packaging Requirements Questions

## Q1. [Release owner] Bundle layout

How should the automated build distribute the laptop and ESP32-S3 deliverables? The layout determines how operators identify and verify matching versions. Installation and flashing stay operator-controlled under FR10.

A. One versioned archive for the ROS software, simulator, firmware, and commissioning instructions. Verify the download against one release manifest.
B. Separate versioned ROS/simulation and ESP32-S3 archives. Verify both against one shared manifest so operators can download only the profile they need.
X. Other (please specify)

[Answer]: A
