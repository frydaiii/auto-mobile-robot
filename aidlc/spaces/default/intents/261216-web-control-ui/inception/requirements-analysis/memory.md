<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations

- 2026-12-17T03:15:12Z — Scoped clarifying questions to 6 non-redundant gaps identified against the brownfield ROS 2 and ESP32 codebase; avoided re-asking prior Ideation or Practices decisions and targeted Known vs. Discovering Map state rules across 20s periodic checkpoints, active autonomous session interaction on manual switch, secondary PU-06/PU-07 disposition, concrete timing/refresh NFR thresholds, stale controlling-tab recovery, and LAN bind host/port defaults.
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations

- 2026-12-17T03:31:18Z — Narrowed Ideation exclusion EX-01 per the user's explicit Q2 answer; during an active autonomous mapping session the web UI hides Switch to Manual and shows Stop instead, revealing Switch to Manual (cleanly pausing the session first) and Resume after Stop is pressed, while map creation, saved-map selection, and saved-map CRUD remain in the laptop_mapping_operator CLI.
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
