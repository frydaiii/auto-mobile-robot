# Long-Term 2D Mapping Unit Decomposition Questions

The [component catalogue](../domain-design/components.md) and [architecture decisions](../domain-design/decisions.md) define the logical boundaries. Each decomposition below keeps the session coordinator, recovery controller, live mapping, and durable map store as separately owned components. Both retain the off-robot laptop, embedded ESP32-S3 controller, existing operator tools, and versioned release bundle.

## Q1. [Project owner] How much of the laptop software should be grouped in one Unit?

A. Use four Units. Put simulation feedback and drive adapters in a library Unit. Group mapping, storage, exploration, recovery, the motion gate, and operator controls in one laptop service Unit. Keep hardware integration in a service Unit and release automation in a packaging Unit. This keeps the main software changes together but gives the laptop service a larger review and test scope.
B. Use five Units. Keep the simulation adapters, hardware integration, and packaging boundaries from A. Split the laptop work into a mapping and persistence library Unit and a separate session and autonomy service Unit. The session service depends on the library. This adds a contract for map snapshots, pose validity, and durable saves, and allows fault and persistence behavior to be checked with smaller fixtures.
X. Other (please specify)

[Answer]:A

## Q2. [Project owner] Where should the physical integration Unit test its contract with the laptop?

A. Have it test the ESP32-S3 and WiFi path against the integrated laptop service. This makes that service a build dependency for the physical Unit and puts the full software-path test with the code that adapts the physical robot.
B. Have it test against the shared robot observations and drive contract using a test client. Verify the combined path with the complete laptop service during system Build and Test. This allows the physical Unit and laptop logic to be built independently once the common contract is available.
X. Other (please specify)

[Answer]:A

Both approaches preserve the required integrated verification and keep physical qualification pending until the hardware is available. Unit dependencies describe what must exist for code and tests to run. Delivery Planning will use them to sequence the work and retain the early temporary-obstacle demonstration.

## Consolidated Summary Confirmation

- Use four Units. U1 is a library for simulated observations and gated drive access. U2 is the laptop service for session control, exploration, recovery, mapping, and persistence. U3 is the physical integration service for the ESP32-S3 controller and laptop WiFi adapter. U4 is the packaging Unit for CI and versioned release artifacts.
- U2 depends on U1. U3 tests the ESP32-S3 and WiFi software path against the integrated U2 laptop service, so it depends on U2. U4 depends on the software it packages and verifies.
- Keep the established component ownership, the early temporary-obstacle demonstration in simulation, and separate hardware commissioning evidence.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
