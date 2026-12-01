# Long-Term 2D Mapping Personas

## Robot Operator

**Priority** · Primary

The owner starts or resumes mapping on a named map, monitors exploration and the map, handles faults, and pauses or stops before picking up the robot for manual charging. The operator needs to tell whether the robot is exploring, stopped after a fault, waiting to relocalize, or finished with a saved map. Interrupted mapping, an unexpected restart of motion, and stale obstacles in a saved map interfere with that work.

The operator uses existing command-line tools and map visualization in a supervised indoor home or lab. Stories US1.1 through US4.2 cover this role.

## Maintainer

**Priority** · Supporting

The same owner installs and launches the software, flashes firmware, runs regression checks, and commissions the robot when available. The maintainer needs reproducible release artifacts and a way to verify sensor acquisition over WiFi and stopping on the physical robot. Simulation results and pending physical checks need to be easy to distinguish.

The maintainer uses the repository, target laptop, simulator, and eventual ESP32-S3 robot. Stories US5.1 through US5.3 cover this role.

## Relationship

One person currently performs both roles. The operator uses the commissioned system. The maintainer reproduces reported faults, verifies fixes, and prepares the next release. The two roles do not imply separate accounts or additional stakeholders.

## Sources

- [Approved requirements](../requirements-analysis/requirements.md) and [confirmed story plan](user-stories-questions.md)
- [Business overview](../../../../codekb/auto-mobile-robot/business-overview.md) and [team practices](../practices-discovery/team-practices.md)
