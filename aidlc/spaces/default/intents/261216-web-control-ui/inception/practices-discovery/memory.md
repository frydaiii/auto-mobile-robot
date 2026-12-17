<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-12-17T02:39:32Z — Used `aidlc/spaces/default/memory/team.md` as the re-run baseline while identifying three pre-CI sections (`Testing Posture`, `Deployment`, `Code Style`) whose claims ("planned CI work", "found no application formatter/linter", "package format will be defined later") were superseded by `.github/workflows/amr-release.yml`, `ruff.toml`, dual `.clang-format` files, and `scripts/amr_release*.py`.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->
- 2026-12-17T03:08:30Z — Integrated owner override on Q6 expanding the `>= 90%` test coverage floor from Python-only (`ros2_ws/.coveragerc`) to the entire codebase (Python, frontend JS/TS, and C++ components), recording it in both `team-practices.md` (`## Testing Posture`) and `discovered-rules.md` (`## Mandated`) while noting in `evidence.md` that CI Pipeline work will need to wire JS/TS, C++ (`gcov`/`llvm-cov`), and root `scripts/` coverage gates alongside `ros2_ws/.coveragerc`.

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
