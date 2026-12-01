# Long-Term 2D Mapping User Stories

The [approved requirements](../requirements-analysis/requirements.md) set the acceptance targets. The [story plan](user-stories-questions.md) groups the work by operator workflow and uses two [personas](personas.md). Each story is Must Have. The early demonstration pairs US3.1 and US3.2. Delivery Planning will sequence the work.

Scenarios can be exercised independently using prepared maps, worlds, fault inputs, or release fixtures. The capability relationships at the end describe integration dependencies.

## Session control

### US1.1 — Select or create a named map

As a Robot Operator, I want to explicitly select an existing map or create a named map so that mapping progress stays associated with the right place.

**Priority** · Must Have  
**Requirements** · FR2, FR8

- **AC1.1.1** · Given two saved maps, when I select one to resume and mapping adds coverage, then that map is shown as active and only its state changes.
- **AC1.1.2** · Given a new name, when I create a map, then the tools show that map as active and preserve both previous maps.
- **AC1.1.3** · Given an unknown resume name or a duplicate create name, when I submit the request, then the tools identify the error and preserve the existing map state.

### US1.2 — Explore and finish a session

As a Robot Operator, I want to start autonomous exploration and know when it is finished so that I can map reachable unknown areas without steering the robot.

**Priority** · Must Have  
**Requirements** · FR1, FR8, NFR1

- **AC1.2.1** · Given a selected map and reachable unknown indoor space, when I start a session through the existing tools, then the robot explores and maps new reachable space without manual steering.
- **AC1.2.2** · Given an endurance scenario with exploration available in a representative indoor layout at the 100 m² boundary, when mapping runs for two hours on the target laptop, then the session remains usable and its progress is recoverable.
- **AC1.2.3** · Given no further exploration is available, when the robot finishes, then it stops, saves its progress, reports completion, and waits for an operator-started or resumed session. If saving fails, it stays stopped and reports the failure.

### US1.3 — Pause or stop and save

As a Robot Operator, I want to pause or stop a mapping session and see its status so that I can keep the latest progress and prepare to handle the robot.

**Priority** · Must Have  
**Requirements** · FR3, FR8

- **AC1.3.1** · Given an active mapping session with new progress, when I pause it through the existing tools, then motion stops and the latest progress and paused state are visible.
- **AC1.3.2** · Given an active session with new progress, when I stop it, then motion stops and the latest progress is saved for a later session.
- **AC1.3.3** · Given storage cannot accept a save after a pause or stop, when I request the action, then the robot remains stopped, reports the affected map and error, and preserves the prior valid save.

## Persistence across sessions

### US2.1 — Extend the same map after restart

As a Robot Operator, I want to resume mapping on a selected map after a restart so that I can accumulate coverage over several sessions.

**Priority** · Must Have  
**Requirements** · FR3, NFR2

- **AC2.1.1** · Given an existing named map and reachable unmapped areas, when I perform three save/restart/resume cycles, then each cycle reloads the same map identity and adds new coverage while retaining prior coverage.
- **AC2.1.2** · Given a valid saved map, when I reload its mapping state, then I can extend it and inspect the resulting map through the existing visualization.
- **AC2.1.3** · Given a missing or unreadable selected mapping state, when I try to reload it, then the system identifies the map and the failure, remains stopped, and preserves any previous valid state.

### US2.2 — Recover progress after unexpected shutdown

As a Robot Operator, I want to recover the latest durable mapping progress after an unexpected shutdown so that I lose at most one minute of mapping work under the agreed workload.

**Priority** · Must Have  
**Requirements** · FR3, NFR3

- **AC2.2.1** · Given a mapping session under the agreed workload, when it crashes before a save, then reloading the selected map recovers valid progress no more than 60 seconds behind the interruption.
- **AC2.2.2** · Given a valid prior save and a newer save in progress, when an abrupt shutdown interrupts the write, then reloading restores a valid version and preserves the last completed valid save until its replacement is durable.
- **AC2.2.3** · Given a repeatable power-loss equivalent that discards unflushed writes, when interruption is exercised before and during a save under the agreed workload, then the selected map reloads with at most 60 seconds of lost progress.

## Temporary obstacles

### US3.1 — Avoid a temporary obstacle during exploration

As a Robot Operator, I want to have the robot avoid sensor-visible temporary obstacles so that it can continue exploring without hitting them in the supported scenarios.

**Priority** · Must Have  
**Requirements** · FR4

- **AC3.1.1** · Given a supervised flat indoor scenario with a sensor-visible moving or short-lived opaque obstacle, when the obstacle enters the robot's route, then the robot avoids contact.
- **AC3.1.2** · Given an alternate clear route is available, when a temporary obstacle blocks the original route, then the robot waits or uses a clear route during the obstruction.
- **AC3.1.3** · Given the test scene offers no clear route past the obstacle, when the obstacle remains in place, then the robot waits without attempting to drive through it.

### US3.2 — Recover cleared space in the saved map

As a Robot Operator, I want to reuse space after a temporary obstacle leaves so that the saved map reflects stable room structure.

**Priority** · Must Have  
**Requirements** · FR5, NFR4

- **AC3.2.1** · Given a fixed-wall baseline and a temporary obstacle that later leaves, when the robot reobserves the clear footprint, then that space becomes usable where the surrounding geometry permits.
- **AC3.2.2** · Given the cleared footprint has been reobserved, when I save and reload the mapping state, then the footprint remains clear in the saved map.
- **AC3.2.3** · Given overlapping observations of the fixed walls before and after the obstacle scenario and reload, when I compare corresponding wall edges, then their alignment remains within 0.15 m.

## Charging and fault recovery

### US4.1 — Resume after manual charging

As a Robot Operator, I want to have the robot find its pose automatically after I return it to a mapped area so that I can resume mapping without entering an initial pose.

**Priority** · Must Have  
**Requirements** · FR6, FR8, NFR5

- **AC4.1.1** · Given I paused or stopped before lifting, when I return the robot at a different position or heading in a distinctive mapped area and required data is fresh, then it begins automatic relocalization without a supplied pose, remains stopped until the pose is reliable, and resumes mapping after success within 60 seconds of the attempt starting, including retries.
- **AC4.1.2** · Given a distinctive mapped placement with an independent reference for position and heading, when relocalization succeeds, then the estimate agrees with that reference within tolerances established during design before motion resumes.
- **AC4.1.3** · Given a similar-looking placement where the pose stays ambiguous, when the attempt reaches its 60-second deadline, then the robot remains stopped, reports recovery failure, and preserves the selected map.

### US4.2 — Resume explicitly after a data or link fault

As a Robot Operator, I want to see why motion stopped and choose when to resume so that a recovered connection cannot restart the robot unexpectedly.

**Priority** · Must Have  
**Requirements** · FR7, FR8

- **AC4.2.1** · Given active autonomous motion, when control or any required sensor stream is interrupted or becomes stale, then the robot stops within the bound established during design and reports the fault through the existing tools.
- **AC4.2.2** · Given a fault has stopped motion, when delayed or repeated old motion commands arrive or traffic recovers, then the robot remains stopped until I explicitly request resume with fresh required data and valid localization.
- **AC4.2.3** · Given an unresolved fault, unreliable pose, or failed map load or save, when I request resume, then autonomous motion stays stopped and the tools show the reason.

## Commissioning and delivery

### US5.1 — Commission the robot-to-laptop path

As a Maintainer, I want to verify sensor acquisition and local stopping on the listed robot so that I can establish which behavior is qualified for supervised physical operation.

**Priority** · Must Have  
**Requirements** · FR7, FR9, NFR7

- **AC5.1.1** · Given the target laptop is off the robot, when I run an integration session without external service access, then all physical modules and sensors, including the LD14, reach it through the ESP32-S3 and WiFi.
- **AC5.1.2** · Given the combined mapping and control workload, when required input becomes stale or missing, then the robot enters the stopped state and exposes the fault as in US4.2.
- **AC5.1.3** · Given the physical robot is available for supervised commissioning, when laptop control commands cease, then I can measure and verify hardware stopping independently of laptop navigation against the bound established during design.

### US5.2 — Reproduce the versioned software delivery

As a Maintainer, I want to install and run a versioned release with the documented commissioning steps so that I can reproduce the simulation and know which physical checks remain.

**Priority** · Must Have  
**Requirements** · FR10, NFR7

- **AC5.2.1** · Given the automated packaging workflow succeeds, when I inspect its output, then I can identify the version and the software deliverables for simulation and the listed hardware.
- **AC5.2.2** · Given the package and instructions, when I perform the operator-controlled installation and launch, then I can reproduce integrated mapping, continuity, obstacle handling, and charging recovery in simulation.
- **AC5.2.3** · Given the physical robot is unavailable or a physical check is incomplete, when I review the commissioning record, then the simulation results and pending physical checks are stated separately.

### US5.3 — Verify changes before releasing software

As a Maintainer, I want to run regression and coverage checks in CI so that I can find regressions in mapping and control before release.

**Priority** · Must Have  
**Requirements** · NFR6

- **AC5.3.1** · Given a change to a testable layer, when I inspect its test evidence, then I can see the failing test first and its passing result after implementation.
- **AC5.3.2** · Given the build and test workflow runs, when I inspect its results, then the application Python coverage gate applies the existing 90% floor with branch measurement and relevant ROS and simulation checks run.
- **AC5.3.3** · Given a test fails or coverage falls below the floor, when the workflow checks complete, then their failure is visible in the result.

## Dependencies and INVEST Check

- Session control references named map selection. Persistence and recovery acceptance tests can use prepared saved maps. Map reload checks can run independently of map creation.
- The paired obstacle demonstration needs a mapping and save baseline. Motion avoidance and saved-map cleanliness have separate pass criteria.
- Commissioning uses the fault behavior in US4.2 as an integration dependency. Hardware evidence in US5.1 is conditional on availability. US5.2 can be demonstrated in simulation first.
- The requirements review identified risks for independent pose verification, stale commands and stopping time, and durability after power loss. The relevant stories give those risks explicit acceptance scenarios. Design still owns pose tolerances, the stopping bound, and the power-loss fixture. No implementation or physical test result is asserted here.
- Each story delivers an operator or maintainer outcome and can be tested with its own fixture. The criteria leave implementation choices open. Relative size and estimates belong in Delivery Planning.

## Sources

- [Requirements](../requirements-analysis/requirements.md) and [requirements review](../requirements-analysis/reviews/review-01.md)
- [Business overview](../../../../codekb/auto-mobile-robot/business-overview.md), [component inventory](../../../../codekb/auto-mobile-robot/component-inventory.md), and [team practices](../practices-discovery/team-practices.md)
