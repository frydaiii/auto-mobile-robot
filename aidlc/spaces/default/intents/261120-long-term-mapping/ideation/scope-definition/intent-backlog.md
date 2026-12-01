# Long-Term Mapping Intent Backlog

## Basis and Prioritization

This backlog translates the [approved intent statement](../intent-capture/intent-statement.md) into the capability boundary in the [scope document](scope-document.md), using the [feasibility assessment](../feasibility/feasibility-assessment.md), [constraint register](../feasibility/constraint-register.md), and [confirmed scope answers](scope-definition-questions.md).

MoSCoW is used to distinguish **Must Have** release outcomes from **Won't Have this release** items. No optional work is silently added. All release entries below are mandatory because each supports an explicitly confirmed outcome; the backlog does not infer capacity percentages, estimates, or dates. These are proto-Units: product capability candidates for later decomposition, not predetermined components or implementation Units.

The owner's **early demonstration priority** is short-lived-obstacle avoidance and saved-map cleanliness (scope Q4). Demonstration emphasis is separate from dependency order: a working exploration and persistence baseline is needed to observe that result. All core outcomes remain necessary for the completed release.

## Must Have Release Backlog

| ID | Capability and operator value | Minimum demonstrable outcome | Priority and dependencies | Scope / source |
| --- | --- | --- | --- | --- |
| IB-01 | Autonomous mapping: obtain a useful map without manually driving exploration | Explore unknown reachable indoor space and build or extend the map within the agreed conditions | Supporting prerequisite for meaningful dynamic-scene and combined demonstrations | SC-01; intent autonomous mapping |
| IB-02 | Persistent mapping: retain and grow prior work across interruptions | Save and reload mapping progress, then extend the same map through three save/restart/resume cycles; retain the fixed-wall consistency target | Basic saving supports the early cleanliness demonstration; full continuity remains a release obligation. Requires mapping progress from IB-01 | SC-02; intent persistence and consistency targets |
| IB-03 | Dynamic-obstacle avoidance: continue mapping around passing people and short-lived obstacles | Avoid sensor-visible moving or temporary obstacles under the confirmed supervised indoor conditions | Early demonstration priority, paired with IB-04; requires a moving mapping baseline | SC-03; intent dynamic obstacles; C-04–C-06; scope Q4 |
| IB-04 | Persistent-map cleanliness: keep temporary occupancy from becoming lasting obstruction | After passing people or short-lived obstacles leave and cleared space is observed again, show no lasting obstacle trace in the saved map, restored traversability, and preservation of stable walls and structures | Early demonstration priority, paired with IB-03; requires mapping, saved-map inspection, and opportunities to revisit cleared space | SC-04; intent long-term map; C-06; scope Q4 |
| IB-05 | Manual-charging recovery: resume without entering a pose | After pause or stop, carrying, charging, and replacement at a different mapped position or heading, automatically relocalize and resume only after a sufficiently reliable pose. Stay stopped, preserve the map, and report failure after bounded ambiguous attempts | Full-release requirement; needs an existing useful map, persisted progress, and session control. Successful cases use distinctive mapped structure | SC-05; intent recovery; C-07–C-09; scope Q3 |
| IB-06 | Session control and inspection through existing tools: control interruptions and understand completion | Start or resume, pause or stop before lifting, inspect the map, and recognize recovery failure. When no more exploration is currently available, save, stop, report it, and wait for another operator-started session | Supporting capability throughout; completion outcome depends on exploration and persistence. No dedicated interface is required | SC-01, SC-06; scope Q1–Q3; C-08 |
| IB-07 | Software for the listed robot and external laptop: provide the required path toward physical operation | Deliver hardware software for all modules and sensors through ESP32-S3, including LD14, with information sent over WiFi to the confirmed off-robot laptop. Carry acquisition, wireless, and local stopping verification into integration and commissioning | Mandatory integration work with high feasibility risk; simulated behavior or direct laptop sensor attachment does not establish physical-path acceptance. Physical evidence awaits hardware | SC-07, SC-08; C-01–C-03; V-01–V-02; feasibility F-R01 |
| IB-08 | Reproducible integrated software evidence and commissioning: make results repeatable and readiness clear | Deliver working simulation, hardware software, and commissioning steps covering the combined scope, two-hour session target, map consistency, interruptions, dynamic scenes, recovery, and pending physical checks | Full-release evidence depends on the preceding capabilities. Recheck historical lifecycle issues; report software and physical results separately | SC-08; intent deliverable evidence and targets; C-10–C-12; V-03–V-05 |

## Dependency and Demonstration Guidance

- Establish enough of IB-01, IB-02, and IB-06 to explore, inspect, save, and revisit a representative scene.
- Demonstrate IB-03 and IB-04 early together: successful avoidance alone does not demonstrate that the saved map remains useful.
- Complete the persistence and restart obligations, charging-recovery behavior, and the confirmed physical-path software. Retain stopped-and-report behavior when localization remains ambiguous.
- Validate the combined result through IB-08, including the retained endurance and accuracy targets. Finishing exploration still requires saving and stopping; continuous driving after completion is not an endurance requirement.

These dependencies explain what makes a demonstration meaningful. Later existing-code assessment, design, and delivery planning determine implementation Units, integration sequencing, effort, and detailed checks. Integration risk in IB-07 should be addressed during that planning rather than deferred on the assumption that hardware capability has already been proven.

## Won't Have This Release

| ID | Deferred or excluded item | Reason and retained boundary |
| --- | --- | --- |
| IB-D01 | New dedicated operator interface | Existing command-line tools and map visualization suffice. Scope Q1 |
| IB-D02 | Continuous revisiting or patrol after exploration completes | Save, stop, and wait for another operator-started session instead. Scope Q2 |
| IB-D03 | Detecting pickup while actively moving | Operator pauses or stops before lifting; automatic recovery afterward remains mandatory. Scope Q3 |
| IB-D04 | Automatic docking and charging | Charging is manual. Intent; C-09 |
| IB-D05 | Adaptation to furniture or boxes parked for hours or days | Initial cases are passing people and short-lived obstacles, with revisits to cleared space. C-06 |
| IB-D06 | Physical demonstrations covering excluded hazards or an expanded operating envelope | Stairs or drop-offs, transparent obstacles, objects outside sensor coverage, larger environments, and operation beyond the agreed supervised indoor boundary have no release commitment. Intent; C-04–C-05 |

Deferral is not a commitment to a later release or a scheduled follow-on initiative.

## Coverage and Completion Boundary

| Scope outcome | Backlog coverage |
| --- | --- |
| SC-01 Autonomous exploration and completion | IB-01, IB-06 |
| SC-02 Continuity | IB-02 |
| SC-03 Avoidance | IB-03 |
| SC-04 Persistent-map cleanliness | IB-04 |
| SC-05 Charging recovery | IB-05 |
| SC-06 Operator control and visibility | IB-06 |
| SC-07 Confirmed robot arrangement | IB-07 |
| SC-08 Reproducible delivery and evidence | IB-07, IB-08 |

The release retains all approved outcomes; prioritization changes when value is demonstrated, not which requirements must pass. Working simulation and software delivery do not establish physical endurance, wireless performance, or hardware qualification. Pending physical work remains visible in commissioning and delivery claims.

## Assumptions & Open Questions

No new owner decision is assumed. Existing feasibility risks and evidence gaps remain open in the [RAID log](../feasibility/raid-log.md). Estimates, actual implementation Units, detailed measurement procedures, and physical qualification are pending later work; they are not inferred from this prioritization.
