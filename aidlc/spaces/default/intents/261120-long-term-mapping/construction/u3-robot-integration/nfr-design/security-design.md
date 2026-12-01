# U3 Robot Integration Security Design

## Peer Authentication and Per-Message Integrity

- **NFR7.1 (offline local operation):** C3 UDP sockets bind exclusively to local WiFi LAN interfaces; ROS 2 discovery is restricted to loopback (`ROS_LOCALHOST_ONLY` / loopback transport). Zero external endpoints are contacted.
- **NFR7.2 (3-way mutual `hello` handshake, replay defense, and per-message HMAC-SHA256):**
  - The operator provisions a 32-byte pre-shared secret (`PSK`) locally: on the laptop in an owner-only `0700` config/runtime directory with `0600` file permissions, and on the ESP32-S3 in a local NVS partition flashed during operator-controlled commissioning (never committed to git).
  - **Fresh `controllerEpoch` across reboots:** ESP32-S3 combines a monotonically incremented NVS boot counter (uint64) with 8 bytes from the ESP32-S3 hardware TRNG into a 16-byte big-endian `controllerEpoch` on every boot.
  - **3-way `hello` sequence (big-endian binary encoding):**
    1. `hello_init` (laptop -> controller): `peerIdentity` (UTF-8 fixed 16 B padded), `supportedVersions` bitmask (C3 `1.0`), 16-byte laptop nonce `N_L`, and `HMAC-SHA256(PSK, header || payload)`. Does not reset an already-active session until step 3 completes.
    2. `hello_challenge` (controller -> laptop): selected `protocolVersion`, 16-byte `controllerEpoch`, 16-byte hardware-TRNG controller nonce `N_C`, `N_L` echo, and `HMAC-SHA256(PSK, header || payload)`.
    3. `hello_confirm` (laptop -> controller): 16-byte `connectionEpoch`, `N_C` echo, authenticated with `K_sess = HMAC-SHA256(PSK, b"c3-sess-v1" || connectionEpoch[16] || controllerEpoch[16] || N_L[16] || N_C[16])`. Only after verifying `hello_confirm` (preventing replayed `hello_init` resets) does `RobotController` activate the new `connectionEpoch` and revoke prior windows.
  - Every post-`hello` C3 frame (`observation`, `controllerHealth`, `drivePermission`, `drive`, `stop`, `ack`) carries a 24-byte big-endian header (`protocolVersion`, `messageKind`, `flags`, `payloadLen`, `connectionEpoch[16]`, `sequence[4]`), typed binary payload, and trailing 32-byte `HMAC-SHA256(K_sess, header || payload)` verified in constant time before state mutation. Invalid tags or unknown peers fail closed (`incompatible-peer` / `malformed-message`).
- **NFR7.3 (replay protection and local filesystem boundary):**
  - Inbound drive commands require matching `connectionEpoch`, `sessionId[16]`, `authorizationId[16]`, active `controllerIssuedWindowId[16]`, strictly increasing per-window `lastAcceptedDriveSequence`, and controller-local `now < expiresAt`.
  - Filesystem-backed surfaces (the `PSK` file, local config/runtime directory, and any local Unix domain IPC socket) fail closed if permissions exceed `0600`/`0700` or if owned by another UID.

## Sources

- [U3 security requirements](../nfr-requirements/security-requirements.md), [tech stack](../nfr-requirements/tech-stack-decisions.md), [functional spec](../functional-design/functional-spec.md), and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
