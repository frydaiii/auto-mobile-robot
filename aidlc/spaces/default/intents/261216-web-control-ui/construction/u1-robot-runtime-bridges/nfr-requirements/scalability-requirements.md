# Scalability Requirements — `u1-robot-runtime-bridges`

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Category | Target | Verification |
|---|---|---|---|
| `NFR4.1` | Bounded Local IPC Concurrency | `laptop_status.sock`, `laptop_operator.sock`, `laptop_map.sock`, `operator.sock`, and `physical_operator.sock` accept up to `4` concurrent local peers (`U2` gateway + optional CLI tools) with strict `1.0 s` per-peer idle/transfer deadlines so a slow or hung local client cannot starve `U2` or the 20 Hz mapping/gate tick loop | Multi-peer non-blocking poll tests verifying timeout eviction and uninterrupted `step_once()` / `poll()` progress |
| `NFR4.2` | Bounded IPC Resource Overhead | Steady `>= 5 Hz` status polling and `>= 1 Hz` map streaming add `< 5%` single-core CPU overhead and bounded per-peer transfer buffers (`<= 8 MiB` peak per active map stream, freed immediately on send completion or peer close) | Benchmark & buffer-release unit tests |
