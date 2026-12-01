# Long-Term 2D Mapping Delivery Planning Questions

The approved dependencies order the four Units as simulation adapters (U1), laptop mapping (U2), robot integration (U3), and release packaging (U4). Construction is currently configured to build one Unit at a time. The team selected normal feature increments without a separate first end-to-end checkpoint.

## Q1. [Project owner] What should the first integrated simulation demo prove?

A. Prioritize the approved temporary-obstacle demo. Show the robot avoiding a temporary obstacle, then show its cleared footprint after reobservation, save, and reload. Exercise the drive fault and explicit-resume behavior as verification before autonomous demo motion.
B. Keep the temporary-obstacle demo as the first feature demo and put a separate fault-handling demonstration immediately before it. Show where explicit resume, current sensor data, and valid localization are required.
X. Other (please specify)

[Answer]:A

## Q2. [Project owner] How should we group the work into Bolts?

A. Use four Bolts, each a build pass over one Unit with its own working result. Keep the dependency order and use the existing serial Construction setup.
B. Use three Bolts by grouping U1 and U2 into one simulation delivery milestone. Keep their Unit verification separate and build each Unit in dependency order under the existing serial setup.
X. Other (please specify)

[Answer]:A

## Q3. [Project owner] How should hardware availability affect delivery?

A. Verify U3 with software fixtures and prepare a versioned software bundle while hardware is unavailable. Mark supervised robot checks pending and track them with the commissioning instructions.
B. Verify U3 with software fixtures on the same schedule. Prepare a candidate bundle, then hold the physical release until supervised robot checks pass. Simulation remains independently releasable.
X. Other (please specify)

[Answer]:B

## Q4. [Project owner] What external dependency should be scheduled explicitly?

A. Plan around the target laptop and existing local simulation setup. Keep access to the robot, its local WiFi test environment, and the supervised commissioning slot as unscheduled dependencies owned by the project owner until availability is known.
B. Reserve a known hardware, laptop, or test-environment window before setting delivery dates. Add the owner, timing or lead time, affected Unit, and fallback in the answer.
X. Other (please specify)

[Answer]:A

## Sources

- [Approved Unit order](../units-generation/unit-of-work-dependency.md) and [story map](../units-generation/unit-of-work-story-map.md)
- [Contract summary](../contract-design/contract-summary.md) and [architecture review](../contract-design/reviews/review-01.md)
- [Requirements and commissioning constraints](../requirements-analysis/requirements.md)

## Consolidated Summary Confirmation

- The first integrated simulation demo shows the robot avoiding a temporary obstacle and shows the footprint clear after reobservation, save, and reload. Verify drive fault handling and explicit resume before autonomous demo motion.
- Use four Bolts, one per Unit, in serial dependency order: simulation adapters, laptop mapping, robot integration, and release packaging.
- Verify robot integration with software fixtures and prepare a versioned candidate bundle. Release the physical software after supervised robot checks pass. Simulation can ship independently.
- Plan around the target laptop and existing simulation setup. The project owner will schedule access to the robot, the local WiFi test environment, and supervised commissioning when availability is known.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
