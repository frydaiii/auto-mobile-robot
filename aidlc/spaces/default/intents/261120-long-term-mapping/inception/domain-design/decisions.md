# Long-Term 2D Mapping Architecture Decisions

## ADR-001 — Separate session and recovery ownership

**Context**  
Normal charging can resume automatically after a valid pose is recovered. A data fault requires explicit operator resume. The user needs one coherent session status while recovery has an independent deadline and cancellation rules. [FR6–FR8, NFR5, Q1]

**Decision**  
The session coordinator is the sole owner of session state and its resume authorization. The recovery controller owns candidate evaluation and the bounded attempt. The coordinator accepts only an outcome matching the current session and attempt. Sensor loss during recovery follows the same explicit-resume policy as other data faults. The motion gate independently checks current authorization and motion prerequisites.

**Consequences**  
Recovery behavior can be tested independently and stale results cannot establish permission to move. The handoff needs identity, expiry, cancellation, fault reporting, and validation. Commissioning must verify the validity decision against an independent pose reference.

**Alternatives Rejected**  
A single coordinator could own the attempt and session, reducing handoffs but coupling recovery retries to session state. A recovery component could own the full resume decision, simplifying its call path but creating competing owners for session and fault rules.

## ADR-002 — Assign durable map versions to a dedicated store

**Context**  
The operator explicitly chooses a named map. Saving must support continued mapping, one minute of progress loss at most under the agreed workload, and recovery from interrupted saves. [FR2–FR3, NFR2–NFR3, Q2]

**Decision**  
The mapping engine owns live data and produces a checkpoint with the information needed to resume. The map store owns map identity and the authoritative durable version and reports commit success after a complete verified write. The coordinator drives save triggers and reports failed saves while keeping motion stopped.

**Consequences**  
Storage tests can isolate failures and check that previous versions survive power-loss equivalents. The checkpoint needs a consistent boundary across its map and resumable state. Map names and checkpoint inputs must be validated before they are used to select or write storage paths. Corrupt or incompatible versions need an observable failure path.

**Alternatives Rejected**  
Putting live and saved state inside the mapping engine reduces handoffs but couples durability and map-name management to mapping behavior. Saving only an occupancy image is simpler to inspect but does not supply enough state to meet the approved continuation obligation.

## ADR-003 — Separate exploration, map maintenance, and drive authorization

**Context**  
An obstacle can block the current route without becoming lasting structure. The physical robot communicates over WiFi and currently lacks physical bumpers. The manual simulation already has a command gate and simulated bumpers. [FR4–FR7, FR9, US3.1–US3.2]

**Decision**  
Exploration uses current observations for route safety. Mapping owns persistent occupancy and the handling of cleared observations. The motion gate independently enforces session authorization, pose and input validity, and command freshness. The physical controller has its own local stop behavior on command loss. Retain simulation bumpers and the existing simulation gate behavior.

**Consequences**  
Live avoidance and saved-map recovery can be verified separately. A clear local route does not imply the saved map meets its acceptance criteria. The interfaces must carry freshness and session identity. A reconnect or delayed command must not arm motion, and commissioning must measure actual stopping within the later design bound. The physical safety evidence stays pending until the robot is available.

**Alternatives Rejected**  
A single occupancy layer for planning and persistence reduces data flow but couples transient route hazards to durable mapping. Putting all stopping behavior in laptop navigation simplifies the robot software but cannot meet independent command-loss stopping when the link or laptop fails.

## Sources

- [Requirements](../requirements-analysis/requirements.md), [user stories](../user-stories/stories.md), and [confirmed domain design answers](domain-design-questions.md)
- [Existing architecture](../../../../codekb/auto-mobile-robot/architecture.md), [component inventory](../../../../codekb/auto-mobile-robot/component-inventory.md), and [team practices](../practices-discovery/team-practices.md)
