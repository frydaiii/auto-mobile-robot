# User Stories Assessment — `web-control-ui`

## Decision

**Execute**

## Rationale

`web-control-ui` introduces the repository's first browser-based human-robot interface (`component-inventory.md` currently lists `User Interface: None`), replacing standalone Stage 1 keyboard teleop as the primary simulation entry point and extending supervised manual control to the physical robot host profile (`requirements.md`, `business-overview.md`). Because the feature involves multiple user interaction contexts (desktop/mobile active control, concurrent read-only floor observation, and developer launch/offline-packaging workflows) and safety-critical interactive state transitions (exclusive single-tab control ownership, active-mapping `Stop`/`Resume` handoffs, stationary mode switching, and sub-second deadman driving), INVEST user stories with Given/When/Then acceptance criteria provide essential behavioral clarity for **Refined Mockups**, **Domain Design**, **Units Generation**, and TDD test authoring (`team-practices.md`).

## Factors Considered

| Factor | Assessment | Signal |
|---|---|---|
| **Project type** | Brownfield ROS 2 + ESP32-S3 robotics platform adding a brand-new local web UI and host gateway | Strong Execute |
| **User-facing scope** | Full single-screen dark-mode web UI across desktop (`>= 1024 px`) and phone/tablet (`>= 360 px`) with live 2D map, status header, control rail, and WCAG 2.1 AA accessibility | Strong Execute |
| **Multiple personas & roles** | Active Robot Operator (desktop & mobile), Concurrent Read-Only Observer, and Robotics Developer / Maintainer | Strong Execute |
| **Interactive state complexity** | Multi-tab control lock with stationary takeover & `3.0 s` stale-tab expiry, context-aware active-mapping `Stop`/`Resume`, stationary `Switch to Manual`/`Switch to Auto`, and dual browser+host deadman cutoffs | Strong Execute |
| **Downstream consumers** | **Refined Mockups** (`UX{x}.{y}.{n}` decisions map directly to `US{x}.{y}`), **Units Generation** (`unit-of-work-story-map.md`), and TDD acceptance tests (`>= 90%` coverage across Python, JS/TS, C++) | Strong Execute |

## Key Areas Where User Stories Add the Most Value

1. **Live Map & Pose Spatial Awareness (`FR1`, `FR5.1`)**: Translating automatic `Known Map` vs. `Discovering Map` classification, fixed-world origin projection, pose-validity handling (never snapping unknown pose to `(0, 0)`), and auto-follow/manual pan-zoom into independently testable operator scenarios.
2. **Shared-Environment Control Ownership (`FR2`)**: Making single-tab exclusivity, default `Read-Only Viewing`, stationary multi-tab takeover, displaced-tab demotion, and `3.0 s` stale-tab expiry unambiguous for UX mockups and host-gateway concurrency tests.
3. **Context-Aware Active Mapping & Mode Handoffs (`FR3`, `FR5.2`)**: Capturing the exact operator workflow for hiding `Switch to Manual` during active mapping, pressing `Stop` to pause cleanly and reveal `Switch to Manual` + `Resume`, switching back to `Auto` only when stationary, and supporting supervised manual driving on physical hardware.
4. **Deadman Manual Driving & Responsive Accessibility (`FR4`, `FR7`)**: Turning hold-to-move D-pad/keyboard controls, opposing-key handling, `STOP` (never labeled `EMERGENCY STOP`), `Slow`/`Normal` speed presets, blur/visibility/Wi-Fi deadman cutoffs, and `>= 48x48 px` WCAG 2.1 AA ergonomics into direct BDD acceptance tests.
5. **Unified Launch, Physical Integration & Offline Packaging (`FR6`, `FR5.3`)**: Defining observable developer/operator outcomes for `0.0.0.0:8080` LAN URL discovery, replacing Stage 1 keyboard teleop as the primary simulation launch, physical host launch integration, auto-reconnect resync, and offline `scripts/release_archive.py` smoke verification.
