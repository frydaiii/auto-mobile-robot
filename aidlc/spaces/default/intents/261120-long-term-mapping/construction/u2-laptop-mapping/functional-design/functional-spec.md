# U2 Laptop Mapping Functional Specification

## Scope and boundaries

U2 owns the laptop session, exploration, persistence, recovery, operator status, and autonomous authorization. U1 supplies the C1 robot interface and simulation adapter and retains the existing manual entry point and simulated bumper behavior. C2 accepts an explicitly supplied compatible profile adapter, validates it within a bounded startup interval, and starts stopped. U3 owns physical profile composition and independent robot-side stopping. On shutdown, U2 revokes permission and requests stop before closing the adapter. C7 exposes session commands and selected-map visualization through the existing operator tools. C5 supplies profile, revision, interface versions, build and verification entries, and integrated evidence to U4.

## Workflows

### 1. Select a map and start exploring

1. Validate the create or select request and its request ID. Return the previous disposition for an exact retry in the current process. Reject reuse with a different payload. After a timeout, the operator checks status before resubmitting.
2. Serialize create, select, and session transitions. Reject map changes during an active session, recovery, or terminal save. A new map gets a new stable identity. For an existing map, stage and validate the selected version before activating it. Report a failed load with the requested map and preserve the last valid selection. Never silently switch maps.
3. Accept an explicit start or resume for a completed session by allocating a new session on the selected map. Arm only for an eligible selected map with valid current localization, fresh required observations, and a synchronized stopped gate. Fresh commissioning of a new map requires a valid initial mapping pose. For a resumed map whose prior pose is invalid, resolve it through stationary recovery.
4. Generate bounded motion proposals toward reachable unknown areas. The gate rechecks current pose, control, input health, authorizations, and command validity before forwarding. Report temporary obstruction as waiting, attempt a clear alternate path when available, and distinguish waiting from proven exhaustion. At exhaustion, request stopped completion.
5. Publish the active map identity, pose validity and occupancy. Status reports phase, motion state, fault cause, resume requirement and last committed version. Separate request acknowledgements from eventual outcomes and keep inspection scoped to the selected map. Covers US1.1–US1.2 and uses the criteria in [User Stories](../../../inception/user-stories/stories.md).

### 2. Pause, stop, or complete and save

1. Cancel planner proposals, revoke the current grant, and request stop independently of backend and storage work. Advance the admission generation so delayed grants cannot reopen it. Enter saving with the desired final outcome.
2. Freeze a coherent capture for the selected map after quiescing updates at the capture boundary. The first adapter implementation targets the existing SLAM Toolbox integration per Q1. Treat reload, extension, and relocalization as verification obligations for that adapter. Revisit the backend if the required behavior cannot be demonstrated.
3. Stage the resumable state and cleaned occupancy under a new generation. Validate their matching map, frame, capture identity, integrity and readable format. Make both durable before publishing the new committed generation through a single crash-consistent selection change. Keep the prior committed generation recoverable until publication is durable. Loading follows committed metadata and ignores incomplete staged writes.
4. Report paused, stopped, or completed only after durable publication. On failure, leave motion inhibited, report the map and save error, and retain the last valid generation. Keep the failed terminal intent and capture available for retry. A repeat of the failed Pause or Stop with a new request ID retries the save while stopped. After failed exhaustion save, Stop retries the capture with the completed outcome. Clear the save fault only after durable publication, or after restart and validation of the prior commit with its recovered watermark reported. Neither path grants motion or clears an independent inhibition latch. Operator status distinguishes durable progress from an attempted or staged save.
5. Serialize checkpoints and terminal commits per map. An older completion cannot replace a newer generation or alter the status of a different session. A terminal save waits for or supersedes an in-flight periodic capture, then verifies that the terminal watermark is durable. Covers US1.3, US2.1 and US2.2.

### 3. Checkpoint and recover committed progress

1. Begin durable tracking with a baseline before accepting exploration progress. While mapping, schedule checkpoint capture and publication early enough that the difference between the latest accepted progress and the last durably committed watermark never exceeds the 60-second budget under the agreed workload. Use progress timestamps on a common monotonic timeline during the test; commit time alone cannot establish covered progress.
2. Reserve time for in-flight capture, storage publication, and stopping admission of new progress. On budget pressure, stop accepting new progress and revoke motion while stopped or faulted until the durable state catches up and any failure is resolved. Determine cadence and latency budget in NFR design and validate them under the agreed workload.
3. Restart stopped. Reload the selected identity, restore and validate the committed pair, and allow new progress through normal start or resume entry conditions. Exercise abrupt interruption before and during saves, including loss of unflushed writes. Across three restart cycles, verify the same identity, prior coverage and additional mapped area in each cycle. Report a load failure if the requested version cannot be restored. A verified older committed version may be offered for recovery while stopped, with its identity visible to the operator. Covers US2.1 and US2.2.

### 4. Handle live obstacles and clear persistent occupancy

1. On fresh obstacle evidence in the current route, withdraw the affected command and have the gate stop forwarding it. Wait stopped or propose a fresh verified route. A continuing block stays disallowed even when no alternate path exists.
2. After the obstacle leaves, require reliable free-space observations of its footprint with a valid pose and fixed-wall consistency. Update free cells from that evidence and check traversability independently against live route constraints. Preserve unknown cells where observations cannot establish clearing.
3. Save and reload, then inspect both the published occupancy and the restored mapping state after resuming updates. The cleared footprint must remain clear, and corresponding fixed-wall edges must agree within 0.15 m. Exercise live no-contact behavior and persisted clearing as two separate acceptance checks in the early integrated simulation. Covers US3.1 and US3.2.

### 5. Relocalize after manual charging

1. After a normal committed pause or stop, retain the selected map and invalidate the old pose for relocation. After placing the robot on the floor, the operator uses the existing C7 Resume command to signal return. Start the stationary recovery episode when the return request and fresh required observations are both present. The system localizes automatically with no pose argument. Idle fresh observations cannot start a stopped session. Carry existing fault latches into the recovery context.
2. Match incoming observations against the selected committed map. Require a current attempt, session, map and input epoch, a reliable candidate, separation from competing plausible poses, and fresh consistent evidence. Evaluate position and heading against independent pose references in acceptance. Specify the estimator thresholds and independent-reference tolerances in NFR design before verification. Startup, ordinary resume, and recovery use the same motion eligibility checks.
3. Keep motion inhibited and examine fresh observations while evidence remains ambiguous. The original monotonic deadline of 60 seconds includes internal retries. At the deadline, fail the episode, preserve the selected map and wait for operator action. A fault or context change cancels it immediately, and late results cannot apply a pose or arm motion.
4. Apply a successful current pose before asking for a fresh grant. Resume automatically after a normal charging interruption only while all current prerequisites are met and no explicit resume is required. A data fault after that return request cancels it and requires a new explicit resume. Serialize operator commands, recovery completion, and arming under a session transition generation. An accepted Stop or Pause during recovery advances the generation, cancels the attempt, and revokes the gate before acknowledgment. Recheck the generation at pose application and grant admission. A late result or grant from the cancelled generation has no effect. If arming won the ordering, subsequent Stop or Pause immediately revokes it. Covers US4.1 and US4.2.

### 6. Stop on fault and require explicit resume

1. During active forwarding, handle control or sensor loss, stale or invalid stream state, unrecognized gate epoch, gate status timeout, or unexpected grant expiry as inhibition. Revoke motion independently of storage and notification. Intentional pause, stop and completion use the ordered revocation path and do not clear an existing fault.
2. Retain inhibition across traffic recovery. On a new event, subscription, restart, or detected gap, synchronize current gate state and pending events. Record the latch before acknowledging the exact gate epoch and fault ID. Treat duplicate notifications and acknowledgements idempotently. Cancel any active recovery that is now invalid.
3. Reject obsolete, delayed and duplicate commands and grants. Verify the U1 grant-expiry integration scenario with fresh sensors and a drive command whose validity extends beyond the grant deadline. The gate must record unexpected expiry before accepting any replacement permission. Even if fresh traffic or a replacement grant arrives, motion remains stopped until an explicit resume fulfills every prerequisite.
4. Reject resume with a current cause while any fault, bad pose, or relevant storage operation failure remains unresolved. Retry a failed load with a new Select request. Only a successful validation switches selection and clears that load fault, independently of the motion latch. A failed retry preserves the prior valid selection and reports the affected map. After explicit resume and successful revalidation, clear the coordinator latch as part of the transition to fresh authority. If arming fails or health changes, keep or reinstate the latch and remain stopped. U2 covers coordinator and C1 simulation integration. U3 supplies physical transport and robot-local stop evidence. Covers US4.2.

## State transitions

| Current phase | Event or guard | Next phase | Motion and status |
| --- | --- | --- | --- |
| No active map or stopped | Valid create or select | Ready | Stopped with selected map |
| Ready, paused, stopped or completed | Valid start or resume with current pose | Running | New authorization only after gate checks |
| Ready, paused, stopped or completed | Resume with invalid pose and recoverable map | Recovering | Stopped while matching |
| Running | Pause, stop or proven exhaustion | Saving | Revoked before capture |
| Saving | Latest terminal capture committed | Paused, stopped or completed | Stopped with new durable version |
| Saving or loading | Storage failure | Faulted | Stopped with map and failure |
| Faulted | Successful retry of terminal save | Paused, stopped or completed | Stopped with new commit, any independent resume latch remains |
| Faulted | Successful Select retry after load failure | Ready | Stopped with validated map, any independent resume latch remains |
| Recovering | Current reliable pose and eligibility | Running or stopped pending explicit resume | Apply pose first and recheck gate |
| Recovering | Accepted Pause or Stop | Paused or stopped | Cancel and invalidate late results and grants, preserve the committed map |
| Recovering | Timeout or data fault | Faulted | Stopped with failure reason |
| Running, recovering or saving | Inhibition event | Faulted | Revoke and latch; a pending commit can update durable metadata only |
| Faulted | Explicit resume plus resolved faults and valid current pose | Running | Fresh authorization in current gate context |
| Faulted | Explicit resume plus cleared causes but pose requires recovery | Recovering | Stopped until that resume's recovery validates pose |
| Any | Restart or incompatible profile | Stopped | No previous drive authority survives |

Recovery attempts transition from active to succeeded, failed, or cancelled once. Motion authorization transitions from active to revoked or expired once. A successful commit can update the map's durable pointer without changing a faulted phase or its resume latch.

## Entity relationships

```mermaid
erDiagram
    NAMED_MAP ||--o{ MAP_VERSION : retains
    NAMED_MAP ||--o{ MAPPING_SESSION : selected_by
    NAMED_MAP ||--o| LIVE_MAP : represented_by
    NAMED_MAP ||--o{ RECOVERY_ATTEMPT : matched_by
    MAPPING_SESSION ||--o{ RECOVERY_ATTEMPT : starts
    MAPPING_SESSION ||--o{ MOTION_AUTHORIZATION : requests
```

A named map can have many durable versions and historical sessions, and at most one live representation. A recovery attempt refers to one map and one session. A session can request multiple successive grants.

## Rules summary

| References | Responsibility |
| --- | --- |
| BR1.1 | Select or create exactly one named map |
| BR1.2 | Explore reachable unknown indoor space when enabled |
| BR1.3 | Revoke motion before terminal save |
| BR2.1 | Commit and reload a matched map version |
| BR2.2 | Bound progress loss using the durable watermark |
| BR3.1 | Avoid current route obstructions |
| BR3.2 | Persist observed clearing while preserving fixed walls |
| BR4.1 | Recover while stationary within one deadline |
| BR4.2 | Latch unexpected motion inhibition until explicit resume |
| BR4.3 | Expose scoped status and recoverable failures |

## Acceptance and remaining design work

| Evidence | Verification |
| --- | --- |
| Integrated mapping and endurance | Run the 100 m² and two-hour workload with reachable exploration still available. Check operator usability and recoverable progress. Run exhaustion separately. |
| Continuity and interrupted saves | Exercise named-map isolation, three save/restart/resume cycles, and interrupted publication with discarded unflushed writes. Compare recovered and pre-interruption watermarks. |
| Obstacle pair | Verify no contact or entry into a blocked path, then verify free-space persistence, traversability and fixed-wall alignment after reload. |
| Recovery and fault inhibition | Exercise distinctive and ambiguous placements, a midattempt data fault, Stop and Pause racing recovery success, stale results and grants, ambiguity lasting to the deadline, and unexpected grant expiry with a still-current drive command. |
| Later quantitative design | Define stopping and status bounds, recovery pose acceptance tolerances, checkpoint timing budget and agreed workload fixture in NFR Requirements and NFR Design. Physical qualification requires U3 commissioning evidence. |

## Sources

- [U2 answers](functional-design-questions.md), [unit definition](../../../inception/units-generation/unit-of-work.md), and [story map](../../../inception/units-generation/unit-of-work-story-map.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md), [user stories](../../../inception/user-stories/stories.md), and [component catalogue](../../../inception/domain-design/components.md)
- [Contracts C1, C2, C5 and C7](../../../inception/contract-design/contract-summary.md)
- [U1 integration risk, R-04](../../u1-simulation-adapters/code-generation/reviews/review-02.md)
