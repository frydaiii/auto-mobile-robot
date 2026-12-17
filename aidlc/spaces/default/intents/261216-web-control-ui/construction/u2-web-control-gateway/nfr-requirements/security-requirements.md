# Security Requirements — `u2-web-control-gateway`

## Upstream Provenance

Derived from `functional-spec.md`, `rules.md`, `requirements.md`, `contract-summary.md`, and `technology-stack.md`.

| ID | Security Requirement & Verification |
| --- | --- |
| `NFR3.1` | **Strict Offline Headers & Path Containment**: Every HTTP response sets `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`; `/api/v1/*` sets `Cache-Control: no-store`. Static asset serving validates `Path.resolve()` containment inside `--static-dir`, rejecting `..` / symlink escapes with HTTP `404` (`BR1.10`). |
| `NFR3.2` | **Input Bounds & RFC 6455 Framing Safety**: Enforce `2.0 s` HTTP read timeout, `<= 65536` byte client WebSocket frame cap (pre-allocation check), mandatory RFC 6455 client masking, binary-frame rejection, strict JSON schema + finite-number validation, and `INVALID_PAYLOAD` rejection without crashing or disconnecting other tabs (`BR1.10`). |
| `NFR3.3` | **Owner-Only Local IPC & Secret Isolation**: Validate `--runtime-dir` is existing, non-symlink, owned by `os.getuid()`, and mode `0700` (`(st_mode & 0o077) == 0`) before connecting `AF_UNIX` sockets; NEVER read `robot.psk`, NEVER open C3 UDP sockets, and recursively redact `psk`/`key`/`secret`/`token` from all logs and responses (`BR1.11`, `BR1.12`). |
