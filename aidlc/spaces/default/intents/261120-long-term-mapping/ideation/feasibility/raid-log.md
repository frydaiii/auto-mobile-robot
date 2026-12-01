# Feasibility RAID Log

## Basis and Ownership

This log is grounded in the [approved intent statement](../intent-capture/intent-statement.md), [confirmed feasibility answers](feasibility-questions.md), and [feasibility assessment](feasibility-assessment.md). RAID means risks, assumptions, issues, and dependencies. Severity is an assessment judgment about the effect on the approved outcome, not a measured probability.

The project owner remains the accountable decision-maker and hardware operator. The work described below is pending analysis, implementation, or validation; listing it does not claim completion or assign an unconfirmed external team.

## Risks

| ID | Risk and consequence | Severity | Response or evidence needed | Status |
| --- | --- | --- | --- | --- |
| F-R01 | Combined sensor acquisition and WiFi traffic delay or interrupt data and commands; the robot may move using stale information | High | Demonstrate the selected runtime path and dependable local stopping when communications fail | Open; feasibility Q2 and intent fault-handling outcome |
| F-R02 | A temporary object leaves a lasting trace in the saved map, or valid stable structure is incorrectly removed | High | Demonstrate persistent-map behavior separately from obstacle avoidance using the confirmed passing-person and short-lived-obstacle cases | Open; intent Q11 and feasibility Q4 |
| F-R03 | Relocalization reports the wrong position after carrying and incorrectly resumes motion or alters the map | High | Demonstrate reliable automatic recovery in distinctive mapped areas and the confirmed stopped-and-report outcome when ambiguous | Open; intent Q10 and feasibility Q5 |
| F-R04 | Saving or resuming loses prior mapping state or extends the wrong session | High | Demonstrate continuity across the previously approved interruptions; define evidence and recovery details later | Open; intent mapping continuity |
| F-R05 | Actual motor, power, sensor-interface, or mechanical behavior invalidates simulation assumptions | High | Complete README hardware qualification before claiming physical readiness | Open; intent Q6 and README |
| F-R06 | Long-running mapping consumes increasing resources or fails to remain responsive under the full workload | High | Establish sustained-session evidence on the target computer; do not infer it from machine specifications | Open; intent duration outcome and feasibility Q1 |
| F-R07 | Platform or upstream package behavior prevents repeatable integrated operation | Medium | Verify dependency compatibility and session lifecycle on the confirmed target; recheck historical shutdown findings | Open; existing validation record |
| F-R08 | Testing within sensor coverage is mistaken for coverage of stairs, transparent objects, or other excluded hazards | High | Keep the confirmed physical operating boundary explicit in commissioning and delivery claims | Open; feasibility Q3 |

## Assumptions

| ID | Explicit assessment assumption | Why it remains an assumption | Validation or disposition |
| --- | --- | --- | --- |
| F-A01 | The future physical setup can provide a usable WiFi connection to the target laptop | Arrangement chosen, site and combined load unmeasured | Validate during integration and commissioning; failure reopens feasibility of the chosen arrangement |
| F-A02 | Actual board interfaces and resources can support the combined required modules without compromising stopping | Hardware unavailable and combined workload not demonstrated | Validate before physical autonomy claims; component capability alone is insufficient |
| F-A03 | Representative recovery placements expose distinctive mapped structure | The owner selected that demonstration boundary, but scenes are not yet captured | Select and document representative cases in later test planning |

These are feasibility assumptions or evidence gaps, not newly confirmed product facts. No assumption permits reducing the approved outcomes without the owner's decision.

## Issues

| ID | Known issue or current gap | Basis | Impact and next disposition |
| --- | --- | --- | --- |
| F-I01 | Physical hardware is not assembled or available | Intent Q6 | Physical performance and qualification cannot yet be established; continue the confirmed software and simulation delivery |
| F-I02 | No end-to-end evidence of the selected all-sensors-through-ESP32 WiFi path is established | Feasibility Q2; existing local evidence | Custom integration remains part of the work; a host-serial reference driver does not close this gap |
| F-I03 | Historical simulation evidence records upstream shutdown problems and pending long-duration and map-quality checks | [Existing validation record](../../../../../../../ros2_ws/VALIDATION.md) | Recheck in later validation; this assessment did not reproduce those failures or establish current resolution |

## Dependencies

| ID | Dependency | Required before | Status |
| --- | --- | --- | --- |
| F-D01 | Complete existing-code assessment and define the implementable work | Responsible detailed estimate and implementation planning | Pending later workflow work |
| F-D02 | Verified actual board, LD14 interface, sensor wiring, motor/power system, and assembled base | Physical autonomous demonstration | Pending hardware commissioning |
| F-D03 | Working ESP32-S3-to-target-laptop wireless integration with the required sensor information | Hardware-path acceptance | Not demonstrated |
| F-D04 | Defined combined evidence for map continuity, temporary-object handling, and recovery after carrying | Claiming the full mapping outcome | Detailed verification planning and execution pending |
| F-D05 | Repeatable platform dependency and session lifecycle behavior | Sustained and restart/resume demonstrations | Expanded workload validation pending |

## Decisions and Escalation

Proceeding to Scope Definition accepts further investigation of these risks, not a claim that they are resolved. If integration evidence contradicts a required outcome or the selected hardware arrangement, present that conflict to the owner. Do not silently replace the WiFi path, require an operator-supplied pose, discard dynamic-map cleanliness, or lower an approved target to obtain a passing result.

No hard delivery date, new paid-service dependency, AWS account, or additional compliance obligation has been identified in the confirmed answers. Unknown technical performance remains unknown until evidence is available.
