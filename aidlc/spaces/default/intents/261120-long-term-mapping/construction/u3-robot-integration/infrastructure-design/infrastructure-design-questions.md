# U3 Robot Integration Infrastructure Design Question

The physical profile uses a local Wi-Fi link between the Ubuntu laptop and ESP32-S3. The software fixtures can exercise the link without the robot. The operator verifies actual Wi-Fi behavior during supervised commissioning.

## Q1. [Project owner] Which Wi-Fi setup should the physical commissioning instructions assume?

A. A dedicated local router or access point. The laptop and ESP32-S3 both join its network. The router can run with its internet connection disconnected.
B. A Wi-Fi hotspot on the target Ubuntu laptop. The ESP32-S3 joins that hotspot. Before commissioning, verify that the laptop can host the hotspot and communicate with the controller.
X. Other (please specify)

[Answer]: A

## Sources

- [Physical-link contract C3](../../../inception/contract-design/contract-summary.md)
- [U3 security design](../nfr-design/security-design.md)
