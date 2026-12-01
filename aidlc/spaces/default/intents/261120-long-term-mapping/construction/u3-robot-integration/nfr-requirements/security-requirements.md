# U3 Robot Integration Security Requirements

## Requirements

| ID | Requirement | Target / Bound | Verification | Source |
| --- | --- | --- | --- | --- |
| NFR7.1 | Operate entirely over local WiFi and loopback ROS 2 / local IPC with zero external cloud or internet service dependencies. | Zero outbound external connections; loopback/local LAN only | Offline physical-profile and physical-link fixture tests | NFR7, FR9, [functional-spec.md](../functional-design/functional-spec.md) |
| NFR7.2 | Authenticate the ESP32-S3 peer identity and C3 protocol version during `hello` using HMAC-SHA256 challenge-response over a pre-shared local secret, derive a per-`connectionEpoch` session MAC key, and attach a per-message HMAC-SHA256 tag to every post-`hello` C3 frame (`observation`, `controllerHealth`, `drivePermission`, `drive`, `stop`); fail closed on any invalid tag or mismatched peer. | 100% rejection of unauthenticated, tampered, unknown-peer, or incompatible-version frames (`incompatible-peer` / `malformed-message`) | Software-fixture bad-peer, tampered-frame, and version-mismatch tests | NFR7, BR1.1, [rules.md](../functional-design/rules.md) |
| NFR7.3 | Reject replayed, out-of-order, cross-epoch, or expired C3 drive commands and protect local secret/runtime boundaries with owner-only filesystem permissions. | Strictly increasing per-window drive sequence; pre-shared key file stored with `0600` permissions inside an owner-only (`0700`) local runtime/config directory; loopback-only ROS 2 discovery; zero hardcoded secrets in repository | Software-fixture replay/cross-epoch tests and filesystem permission checks | NFR7, FR7, [contract-summary.md](../../../inception/contract-design/contract-summary.md) |

## Threat Considerations

- **Rogue LAN peer / packet injection:** Mitigated by `hello` mutual challenge-response plus per-message HMAC-SHA256 authentication on every post-`hello` C3 frame using the epoch-scoped session key derived from the operator-managed `0600` pre-shared secret.
- **Delayed or replayed WiFi drive packets:** Mitigated by per-message HMAC, `connectionEpoch`, `authorizationId`, `controllerIssuedWindowId`, strictly increasing drive sequence, and controller-local monotonic `expiresAt`.

## Sources

- [U3 functional spec](../functional-design/functional-spec.md) and [U3 rules](../functional-design/rules.md)
- [Approved requirements](../../../inception/requirements-analysis/requirements.md) and [contracts C1–C3, C6](../../../inception/contract-design/contract-summary.md)
- [Technology stack](../../../../../codekb/auto-mobile-robot/technology-stack.md)
