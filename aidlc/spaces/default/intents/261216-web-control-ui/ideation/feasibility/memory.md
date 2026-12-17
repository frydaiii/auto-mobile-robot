<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->

## Tradeoffs

- 2026-12-16T09:03:30Z — Pivoted recommendation from off-the-shelf OSS dashboard adoption (Option 2) to a focused single-screen web UI reusing permissive OSS primitives (Option 3); inspecting existing runtime boundaries alongside confirmed Q1A, Q2A, Q3A, Q4A, Q5B, and Q6B answers showed that retrofitting stationary mode switching, strict manual-mode disabling, focus-loss deadman cutoffs, and session-driven known/discovering map state into Vizanti or ROSboard crosses the Q4A deep-fork threshold, whereas Q6B permits a clean local frontend toolchain.

## Open questions

- 2026-12-16T09:03:30Z — Simulation launch coverage for Scope Definition; repository has both standalone Stage 1 mapping simulation and session-managed simulation/physical profiles, plus physical motion gating currently restricts mode to autonomous (`F-I01`), so Stage 1.4 Scope Definition should confirm how v1 packages mode switching and manual-mode support across those entry points.
