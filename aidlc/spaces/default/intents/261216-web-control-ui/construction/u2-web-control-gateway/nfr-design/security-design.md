# Security Design — `u2-web-control-gateway`

## Upstream Provenance

Derived from `performance-requirements.md`, `security-requirements.md`, `scalability-requirements.md`, `reliability-requirements.md`, `observability-requirements.md`, `tech-stack-decisions.md`, `functional-spec.md`, and `contract-summary.md`.

## Controls (`NFR3.1`, `NFR3.2`, `NFR3.3`)

- **HTTP Security Headers & Containment**: Every HTTP response appends `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`; `/api/v1/*` appends `Cache-Control: no-store`. Static path lookup decodes URL path, rejects null bytes / `..` / non-GET methods (`405`), resolves `candidate = (static_dir / rel).resolve()`, and requires `candidate.is_relative_to(static_dir.resolve())` and `candidate.is_file()`.
- **RFC 6455 Framing Hardening**: Require `Sec-WebSocket-Key` + `Upgrade: websocket`; compute `SHA-1(key + GUID)` Base64 `Sec-WebSocket-Accept`. Enforce client `MASK == 1` on every inbound frame, pre-read payload length check `<= 65536` bytes across single and fragmented (`FIN=0`) frames (returning `command_result(INVALID_PAYLOAD)` + close `1009` on overflow), reject binary opcodes (`0x2`) with `INVALID_PAYLOAD`, echo `PING` (`0x9`) -> `PONG` (`0xA`), and honor `CLOSE` (`0x8`).
- **Local IPC & Secret Isolation**: Validate `--runtime-dir` (`is_dir()`, `not is_symlink()`, `st_uid == os.getuid()`, `(st_mode & 0o077) == 0`) at startup. Gateway never opens `robot.psk` or UDP sockets; recursive log sanitizer masks keys matching `psk`, `key`, `secret`, `token`.
