# Delivery Dependencies

A Bolt is one build pass over a Unit, ending in a verified result. The project owner schedules hardware and commissioning when availability is known. Dates and lead times are open.

| Dependency | Owner | Timing | Affected Bolt or outcome | Fallback |
| --- | --- | --- | --- | --- |
| Target Ubuntu laptop and existing ROS/Gazebo simulation setup | Project owner | Plan around current setup | B1 and B2 simulation checks, B4 package reproduction | Isolated fixtures can progress while the target setup is restored. Record any target verification that remains pending. |
| Listed robot, sensors, ESP32-S3 and local WiFi environment | Project owner | Schedule when available | B3 physical validation and B4 physical release | Exercise the software path with a fixture and prepare a candidate bundle. |
| Supervised commissioning slot and physical release decision | Project owner | Schedule after the robot and candidate are ready | B4 physical release | Hold physical release. Ship the verified simulation independently. |

The plan uses local operation and records each physical check against the actual software and hardware configuration. [Requirements and constraints](../requirements-analysis/requirements.md) · [Confirmed delivery choices](delivery-planning-questions.md)
