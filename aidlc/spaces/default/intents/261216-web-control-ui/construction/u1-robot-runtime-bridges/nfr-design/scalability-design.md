# Scalability Design — `u1-robot-runtime-bridges`

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Bounded Non-Blocking IPC Concurrency

- **Per-Socket Peer Slot Caps (`NFR4.1`)**: Both `OperatorRequests` (`SOCK_SEQPACKET`) and `StreamedMapServer` (`SOCK_STREAM`) cap active local peers at `4` simultaneous connections (`U2` gateway + optional operator CLI tools) with a `1.0 s` monotonic deadline per peer, evicting idle or stalled peers immediately so no single local client can starve `U2` or the 20 Hz tick loop.
- **Single-Compression Revision Cache & Immediate Buffer Release (`NFR4.2`)**: `StreamedMapServer` compresses each `mapRevision` once into a shared immutable bytes buffer (`<= 8 MiB`), stores only a lightweight `memoryview` offset per writing peer, and releases peer buffers immediately on EOF, completion, or deadline eviction.
