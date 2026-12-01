# Long-Term 2D Mapping Bolt Plan

Each Bolt is one build pass over a Unit that ends in a working, verified result. Build U1 → U2 → U3 → U4 serially on the approved dependency path. Use the project's normal Unit checkpoints and main-branch practice. [Confirmed delivery decisions](delivery-planning-questions.md)

## Work Streams

| Bolt | Unit and size | Depends on | Output and coverage |
| --- | --- | --- | --- |
| B1 | U1 Simulation adapters (M) | Existing ROS and Gazebo setup | Shared observations, health, and drive contracts, plus simulation and test adapters. Supports FR1, FR4, FR7. |
| B2 | U2 Laptop mapping (XL) | B1 | Operator tools, session control, mapping, persistence, exploration, and fault recovery. Owns the laptop acceptance of FR1–FR8 and NFR1–NFR5, NFR7. |
| B3 | U3 Robot integration (L) | B1, B2 | Physical adapter, laptop composition, and ESP32-S3 software and fixtures. Covers the physical path for FR7, FR9, NFR7. |
| B4 | U4 Release packaging (M) | B1, B2, B3 | CI, versioned bundles, and commissioning instructions. Covers FR10 and NFR6. |

## Implementation Sequence

### B1. Simulation adapters

- **Done when** shared lidar, wheel feedback, and IMU fields and frames are explicit, and the shared conformance fixtures exercise valid, missing, stale, and out-of-order data. Verify sole-writer drive behavior and that manual simulation and simulated bumpers still behave as before.
- **Confidence hypothesis and demo**. The same contract accepts fresh observations and suppresses stale drive input while the existing manual simulation still runs. Show the adapter and drive-gate regression evidence.

### B2. Laptop mapping

- **Done when** the simulation can create, select, save, reload, and extend named maps, explore until exhaustion, and stop safely before storage work. Verify the 60-second recovery and durable progress-loss bounds under their specified scenarios, three save/restart/resume cycles, and the 100 m² two-hour workload.
- **Before autonomous demo motion**, verify that delayed fault delivery during charging recovery cannot permit motion before explicit resume, and that explicit resume requires fresh data and current valid localization. Exercise storage failures and ambiguous localization while stopped.
- **Confidence hypothesis and demo**. The robot avoids a visible temporary obstacle and the cleared footprint remains traversable after reobservation, save, and reload. Verify retained fixed walls within 0.15 m and collect separate avoidance and persistent clearing evidence. This is the first integrated feature demo.

### B3. Robot integration

- **Done when** the physical launch entry point injects the physical adapter, the common payload fixture passes, and laptop/controller tests prove issuance and invalidation of drive windows, local command expiry, reconnect handling, and the explicit-resume path. Document the supervised measurements still needed on the actual robot.
- **Confidence hypothesis and demo**. The software fixture exercises the laptop to controller boundary end to end and observes a stop when commands expire, independently of laptop navigation. Actual stopping and WiFi evidence come from supervised commissioning.

### B4. Release packaging

- **Done when** CI builds and tests the versioned inputs and verifies the existing 90% application Python floor with branch measurement. Package and verify simulation independently. Produce a versioned physical candidate, with installation, flashing, launch, and commissioning instructions. Release that candidate as physical software only after supervised robot checks pass.
- **Confidence hypothesis and demo**. An operator can reproduce the simulation release and identify exactly which revision, hardware configuration, and commissioning checks a physical candidate represents.

## Detailed Analysis Summary

Four Units implement the 12 approved stories and depend on seven agreed interfaces. U1 owns the shared robot contract, U2 owns the laptop session, and U3 supplies the physical transport and launch. U4 consumes the outputs of all three. [Component catalogue](../domain-design/components.md) · [Unit story map](../units-generation/unit-of-work-story-map.md) · [Contracts](../contract-design/contract-summary.md)

## Risk Assessment

Delayed fault observation, incomplete transport and sensor contracts, mapping quality and persistence, and actual hardware availability affect acceptance. Verification and release consequences are documented per Bolt. [Risk rationale](risk-and-sequencing-rationale.md)

## Workflow Visualization

```mermaid
flowchart LR
    B1["B1 Simulation adapters"] --> B2["B2 Laptop mapping and first demo"]
    B2 --> B3["B3 Robot integration"]
    B3 --> B4["B4 Release packaging"]
    B4 --> S["Simulation release"]
    B4 --> C["Physical release candidate"]
    C --> H["Supervised robot checks"]
    H --> P["Physical release"]
```

Text fallback. Build simulation adapters, laptop mapping, robot integration, and release packaging in that order. Packaging yields a simulation release and a physical candidate. Supervised checks gate the physical release.

## Success Criteria

All Bolt checks pass on their recorded revisions, with evidence distinguished by profile. The simulation independently demonstrates obstacle avoidance, persistent clearing, and restart continuity. Physical release additionally requires the owner's supervised approval backed by the robot checks.
