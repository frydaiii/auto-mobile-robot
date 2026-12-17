# Discovered Rules

## Mandated

- ALWAYS enforce at least 90% automated test coverage across the entire codebase (including Python, frontend JavaScript/TypeScript, and C++ components, not just Python code)
- ALWAYS keep scripts/release_archive.py payload allowlists and offline release smoke checks in sync whenever adding packaged runtime entry points or assets

## Forbidden

- NEVER load external CDN, cloud, or internet assets at runtime in robot or operator UI software
- NEVER treat software or simulation pass results as proof of physical robot hardware commissioning readiness
