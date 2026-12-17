# Performance Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Mechanisms (`NFR1.1`, `NFR1.2`, `NFR2.1`, `NFR2.2`)

- **Non-Blocking `asyncio` Loop + Bounded Executor**: Blocking `AF_UNIX` `SOCK_SEQPACKET` / `SOCK_STREAM` calls run on a `ThreadPoolExecutor(max_workers=4)` outside the coordinator state lock so `50 ms` deadman checks, `drive_stop` (`<= 25 ms` p95), and `200 ms` (`5 Hz`) status broadcasts never block behind `2.0 s` pause/resume or `2.5 s` mode-switch polls.
- **Fast Byte-Level RLE Compression**: `encode_rle_occupancy(cells: bytes)` iterates raw `bytes` using `struct.pack('<Hb', run_len, val)` splitting runs `> 65535`, caching encoded Base64 per `mapRevision` so `6` concurrent tabs share one serialized `map` frame without re-encoding (`<= 25 ms` on `400x400`).
- **Pre-Serialized Status Broadcast**: Common fields are built once per `200 ms` tick; only `ownershipState` varies per client (at most 2 variants: controller vs. viewer).
