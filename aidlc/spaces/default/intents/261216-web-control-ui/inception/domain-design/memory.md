<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations

- 2026-12-17T07:09:04Z — Focused Domain Design clarifying questions on 4 concrete brownfield architectural boundaries: logical component decomposition (hexagonal pure-Python domain core vs. coarse gateway), PhysicalMotionGate C3 250 ms watchdog and normal-release vs. lease-expiry stopping semantics, passive pose/map ingestion during paused-mapping manual driving in LaptopMappingRuntime, and unified MotionGateAdapter startup mode + fail-fast stationarity boundary.
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
