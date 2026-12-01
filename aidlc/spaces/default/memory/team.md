# Team-Level Rules

> This team's affirmed practices and corrections. Loaded after `org.md` as
> strict-additive guidance.
> Populated by the practices-discovery affirmation gate. Edit at the gate,
> not directly.

## Way of Working

- **Integration branch**: main
- For solo work, we normally commit directly on `main`. We use a separate branch when the owner asks for one or implementation needs isolation.
- Prior history contains feature branches, merge commits, and a direct commit on `main`; that history describes earlier work rather than replacing this selected practice. No new mandatory merge style was selected for exceptional branches.

## Walking Skeleton

- We do not require a separate first integrated increment or walking-skeleton checkpoint. We plan and verify work through normal feature increments.
- Normal feature verification and all approved mapping outcomes remain required. The existing manual-mapping simulation is a foundation, not proof of the expanded mapping system.
- The owner's priority for an early temporary-obstacle demonstration remains part of later delivery planning.

## Testing Posture

- **Methodology**: tdd
- **Methodology evidence**: the owner selected Q4 B and confirmed the consolidated summary. Existing test presence alone did not establish this ordering.
- **Ordering**: Write a failing test first, implement enough behavior to pass it, then improve the code while the tests remain passing.
- We retain the existing 90% Python coverage floor configured in `ros2_ws/.coveragerc`, with branch measurement enabled. Its application Python and launch source set does not cover the native C++ plugin or model/configuration assets.
- We retain relevant existing checks and verify new behavior under the active test strategy. Current tooling includes unittest/pytest, coverage.py, real ROS boundary tests, model/launch checks, and runner tests.
- Automated build/test checks belong to the planned CI work. This discovery ran no tests, builds, or fresh coverage measurements.

## Guard Policy

<!-- Affirmed by the team. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless project.md or the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

- We automatically prepare versioned software packages or release bundles. The package format and release mechanism will be defined in later delivery and CI work.
- Installation, robot launch, hardware flashing, and hardware commissioning remain operator-controlled, supported by reproducible instructions.
- Delivery remains local robot software, a working simulation, and commissioning instructions for the target laptop and eventual robot. This practice introduces no cloud deployment or automatic hardware operation.
- Simulation evidence and historical tests do not establish physical readiness. No physical bumpers are installed for now; simulated bumper behavior and simulation gate settings remain unchanged.

## Code Style

- We follow existing language and nearby-file conventions, preserve separation between pure policy/conversion helpers and ROS adapters, and keep LF line endings for shell scripts.
- We introduce automated formatting and lint checks during the planned CI work, selecting suitable tools and their configuration later, before adding them.
- The current source assessment found no application formatter/linter configuration or CI style job. This records future work without claiming those checks already exist or selecting a tool.

## Forbidden

<!-- Team-specific forbidden patterns -->

## Mandated

<!-- Team-specific mandates -->

## Corrections

<!-- Self-learning loop appends here. -->
