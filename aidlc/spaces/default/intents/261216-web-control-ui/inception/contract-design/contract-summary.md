# Contract Summary — `web-control-ui`

## Upstream Provenance

Derived from `unit-of-work.md`, `unit-of-work-dependency.md`, `components.md`, `requirements.md` (`FR1`–`FR7`, `NFR1`–`NFR9`), and confirmed contract decisions in `contract-design-questions.md` (`Q1 A`, `Q2 A`, `Q3 A`).

> **Canonical Physical C3 Protocol Resolution (Superseding `ADR-002` release detail per `Q2 A`)**: Verified against `firmware/esp32_robot_controller/core/controller.hpp:66,97-104`, explicit C3 `STOP` transitions an authorized ESP32-S3 cleanly to `DriveState::stopped` (`Fault::none`, NOT `inhibited`). Contract `C-IPC-02` therefore mandates explicit C3 `STOP` on D-pad release, manual `STOP`, host drive-lease expiry (`<= 200 ms`), mode exit, control release, or fault, minting a fresh monotonic `authorization_id` on the next manual press with zero firmware modifications.

---

## Contracts Overview

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| `C-UI-01` | `U2` (`u2-web-control-gateway`) | `U3` (`u3-web-control-ui`), `External: Local LAN Browser / Offline Smoke Check` | Synchronous HTTP REST (`/api/v1/health`, `/api/v1/snapshot`, static offline bundle with CSP `default-src 'self'`) | `U2` |
| `C-UI-02` | `U2` (`u2-web-control-gateway`) | `U3` (`u3-web-control-ui`) | Asynchronous Bidirectional JSON WebSocket (`/ws/v1/session`, `<= 64 KiB` client frame limit) | `U2` |
| `C-IPC-01` | `U1` (`u1-robot-runtime-bridges`) | `U2` (`u2-web-control-gateway`) | Local owner-only `0700` `SO_PEERCRED` `AF_UNIX`: `SOCK_SEQPACKET` (`laptop_status.sock`, `laptop_operator.sock`) + length-prefixed `SOCK_STREAM` (`laptop_map.sock`, `zlib` `int8` occupancy) | `U1` |
| `C-IPC-02` | `U1` (`u1-robot-runtime-bridges`) | `U2` (`u2-web-control-gateway`) | Local owner-only `0700` `SO_PEERCRED` `AF_UNIX` `SOCK_SEQPACKET` unified motion gate (`operator.sock` for sim, `physical_operator.sock` for physical) | `U1` |
| `C-PKG-01` | `U3` (`u3-web-control-ui`) | `U4` (`u4-launch-and-packaging`) | Compiled offline static bundle (`web-control-ui/dist/` + `asset-manifest.json`) staged to `ros2_ws/src/amr_bringup/web_static/` | `U3` |
| `C-RUN-01` | `U1`, `U2` | `U4` (`u4-launch-and-packaging`) | Launch parameters, CLI flags (`amr_web_gateway`), exit codes, startup URL banner, and `LOCALHOST` DDS isolation | `U2` (`U1` for runtime flags) |

---

## Contract `C-UI-01`: Local Offline HTTP REST & Static Bundle (`U2` -> `U3` / Local Browser)

- **Security & Offline Headers**: Every HTTP response sets `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on `/api/v1/*`, and redacts all host secrets (`robot.psk`).
- **Timeouts & Errors**: Read timeout `2.0 s`; returns structured JSON `{"error": {"code": "...", "message": "..."}}` on `400`, `404`, `413` (`> 64 KiB`), or `503`.

```yaml
openapi: 3.1.0
info:
  title: AMR Local Web Control HTTP API
  version: 1.0.0
paths:
  /api/v1/health:
    get:
      summary: Shallow and backend-link health check for offline smoke tests
      responses:
        "200":
          description: Gateway serving and reporting backend link readiness
          content:
            application/json:
              schema:
                type: object
                required: [status, apiVersion, profile, mappingConnected, gateConnected, staticAssetsReady]
                properties:
                  status: { type: string, enum: [ok, degraded] }
                  apiVersion: { type: string, const: "1.0.0" }
                  profile: { type: string, enum: [simulation, physical] }
                  mappingConnected: { type: boolean }
                  gateConnected: { type: boolean }
                  staticAssetsReady: { type: boolean }
                  activeViewers: { type: integer, minimum: 0 }
                  hasController: { type: boolean }
  /api/v1/snapshot:
    get:
      summary: Full initial status snapshot (fallback and diagnostics)
      responses:
        "200":
          description: Current OperatorStatusSnapshot
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OperatorStatusSnapshot"
        "503":
          description: Host backend sockets temporarily unavailable
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ErrorResponse"
  /:
    get:
      summary: Pre-built offline WebControlApp entrypoint (index.html)
      responses:
        "200":
          description: Static HTML document with CSP default-src 'self'
components:
  schemas:
    ErrorResponse:
      type: object
      required: [code, message]
      properties:
        code: { type: string }
        message: { type: string }
    OperatorStatusSnapshot:
      type: object
      required:
        - snapshotSeq
        - profile
        - robotMode
        - gateTransitionState
        - mappingPhase
        - mapClassification
        - canResumeMapping
        - ownershipState
        - controlEpoch
        - poseValid
        - linearVelocityMps
        - angularVelocityRadps
        - stationary
        - speedPreset
        - poseAgeMs
        - mapAgeMs
        - driveInhibited
      properties:
        snapshotSeq: { type: integer, minimum: 0 }
        profile: { type: string, enum: [simulation, physical] }
        robotMode: { type: string, enum: [autonomous, manual] }
        gateTransitionState: { type: string, enum: [idle, transitioning, faulted] }
        mappingPhase:
          type: string
          enum: [none, ready, running, recovering, saving, paused, stopped, faulted]
        mapClassification:
          type: string
          enum: [known, discovering, none]
        canResumeMapping: { type: boolean }
        ownershipState:
          type: string
          enum: [no_controller, controlling, controlled_elsewhere]
        controlEpoch: { type: integer, minimum: 0 }
        holderSessionId: { type: ["string", "null"] }
        pose:
          type: ["object", "null"]
          properties:
            x: { type: number }
            y: { type: number }
            yaw: { type: number }
        poseValid: { type: boolean }
        linearVelocityMps: { type: ["number", "null"] }
        angularVelocityRadps: { type: ["number", "null"] }
        stationary: { type: boolean }
        speedPreset: { type: string, enum: [slow, normal] }
        poseAgeMs: { type: ["integer", "null"], minimum: 0 }
        mapAgeMs: { type: ["integer", "null"], minimum: 0 }
        driveInhibited: { type: boolean }
        activeInhibitCode: { type: ["string", "null"] }
        activeInhibitMessage: { type: ["string", "null"] }
```

---

## Contract `C-UI-02`: Multiplexed Live Telemetry & Deadman Control WebSocket (`U2` <-> `U3`)

- **Endpoint**: `ws://<host>:<port>/ws/v1/session`
- **Frame Limits & Timing**:
  - Max client-to-server frame size: `65536` bytes (`64 KiB`); oversized or malformed JSON frames return `command_result` (`accepted: false`, `code: "INVALID_PAYLOAD"`) without disconnecting other clients.
  - Server push cadences: `status` (`>= 5 Hz`, `<= 200 ms`, plus immediate push on any ownership, mode, mapping-phase, or inhibit change); `map` (`>= 1 Hz`, pushed whenever `mapRevision` changes and once on connect/resync).
  - Client heartbeats: `session_heartbeat` every `<= 1.0 s` while `Controlling` (host revokes `ControlLease` after `3.0 s` silence); `drive_hold` every `100 ms` while a single unambiguous direction is held in `manual` mode; `drive_stop` within `<= 50 ms` on release, `STOP`, `Spacebar`, `blur`, `visibilitychange`, `pagehide`, `pointercancel`, or demotion.
  - Host manual drive-lease expiry: `<= 200 ms` on `physical` profile, `<= 300 ms` on `simulation` profile (`<= 350 ms` end-to-end LAN cutoff).
  - Map occupancy encoding (`occupancyRleBase64`): compact run-length encoding of `int8` cells (`-1` unknown, `0` free, `100` occupied) as repeating `[uint16_le run_length, int8 value]` 3-byte tuples encoded in standard Base64; total decoded length MUST equal `width * height` (mismatched or degenerate frames are dropped by `U3`, retaining last valid map).

```yaml
asyncapi: 3.0.0
info:
  title: AMR Web Control WebSocket Protocol
  version: 1.0.0
channels:
  session:
    address: /ws/v1/session
    messages:
      welcome:
        payload:
          type: object
          required: [type, apiVersion, clientSessionId, driveLeaseTimeoutMs, controlLeaseTimeoutMs]
          properties:
            type: { const: welcome }
            apiVersion: { const: "1.0.0" }
            clientSessionId: { type: string }
            driveLeaseTimeoutMs: { type: integer, enum: [200, 300] }
            controlLeaseTimeoutMs: { type: integer, const: 3000 }
      status:
        payload:
          type: object
          required: [type, data]
          properties:
            type: { const: status }
            data: { description: "OperatorStatusSnapshot (see C-UI-01)" }
      map:
        payload:
          type: object
          required: [type, data]
          properties:
            type: { const: map }
            data:
              type: object
              required: [mapRevision, mapId, mapClassification, frameId, width, height, resolution, origin, encoding, occupancyRleBase64]
              properties:
                mapRevision: { type: integer, minimum: 0 }
                mapId: { type: string }
                mapClassification: { type: string, enum: [known, discovering, none] }
                frameId: { type: string }
                width: { type: integer, minimum: 0 }
                height: { type: integer, minimum: 0 }
                resolution: { type: number, exclusiveMinimum: 0 }
                origin:
                  type: object
                  required: [x, y, yaw]
                  properties:
                    x: { type: number }
                    y: { type: number }
                    yaw: { type: number }
                encoding: { const: "rle-u16le-i8-base64" }
                occupancyRleBase64: { type: string }
      command_result:
        payload:
          type: object
          required: [type, requestId, action, accepted]
          properties:
            type: { const: command_result }
            requestId: { type: string }
            action: { type: string }
            accepted: { type: boolean }
            controlEpoch: { type: integer, minimum: 0 }
            code: { type: ["string", "null"] }
            message: { type: ["string", "null"] }
      control_demoted:
        payload:
          type: object
          required: [type, previousEpoch, newEpoch, reason]
          properties:
            type: { const: control_demoted }
            previousEpoch: { type: integer }
            newEpoch: { type: integer }
            reason: { type: string, enum: [taken_over, expired, released] }
      take_control:
        payload:
          type: object
          required: [type, requestId]
          properties:
            type: { const: take_control }
            requestId: { type: string }
      release_control:
        payload:
          type: object
          required: [type, requestId, controlEpoch]
          properties:
            type: { const: release_control }
            requestId: { type: string }
            controlEpoch: { type: integer }
      session_heartbeat:
        payload:
          type: object
          required: [type, controlEpoch]
          properties:
            type: { const: session_heartbeat }
            controlEpoch: { type: integer }
      stop_mapping:
        payload:
          type: object
          required: [type, requestId, controlEpoch]
          properties:
            type: { const: stop_mapping }
            requestId: { type: string }
            controlEpoch: { type: integer }
      resume_mapping:
        payload:
          type: object
          required: [type, requestId, controlEpoch]
          properties:
            type: { const: resume_mapping }
            requestId: { type: string }
            controlEpoch: { type: integer }
      switch_mode:
        payload:
          type: object
          required: [type, requestId, controlEpoch, targetMode]
          properties:
            type: { const: switch_mode }
            requestId: { type: string }
            controlEpoch: { type: integer }
            targetMode: { type: string, enum: [manual, autonomous] }
      set_speed_preset:
        payload:
          type: object
          required: [type, requestId, controlEpoch, preset]
          properties:
            type: { const: set_speed_preset }
            requestId: { type: string }
            controlEpoch: { type: integer }
            preset: { type: string, enum: [slow, normal] }
      drive_hold:
        payload:
          type: object
          required: [type, controlEpoch, seq, linearMps, angularRadps]
          properties:
            type: { const: drive_hold }
            controlEpoch: { type: integer }
            seq: { type: integer, minimum: 1 }
            linearMps: { type: number }
            angularRadps: { type: number }
      drive_stop:
        payload:
          type: object
          required: [type, controlEpoch, seq, reason]
          properties:
            type: { const: drive_stop }
            controlEpoch: { type: integer }
            seq: { type: integer, minimum: 1 }
            reason:
              type: string
              enum: [release, stop_button, spacebar, blur, visibility, pagehide, demoted, conflict]
```

### Canonical Rejection & Inhibit Codes (`C-UI-01` / `C-UI-02`)
| Code | Plain-Language Message | Trigger |
|---|---|---|
| `NOT_CONTROLLER` | `This tab does not hold control.` | Mutating command from read-only or stale `controlEpoch` tab |
| `ROBOT_MOVING` | `Stop the robot before switching modes or taking control.` | Fail-fast stationarity check failed |
| `MAPPING_RUNNING` | `Stop active mapping before switching to Manual.` | `switch_mode(manual)` while `mappingPhase` is `running`/`recovering` |
| `MAPPING_SAVING` | `Wait for the mapping pause checkpoint to finish saving.` | `resume_mapping` or `switch_mode` during `saving` |
| `NOT_RESUMABLE` | `No paused mapping session is available to resume.` | `resume_mapping` when `canResumeMapping === false` |
| `HARDWARE_INHIBITED` | `Robot motion is inhibited — check hardware status.` | Physical/sim gate reports `inhibited`, `faulted`, or stale required sensors |
| `INVALID_PAYLOAD` | `Invalid command format ignored.` | Schema error, `NaN`/Inf numeric input, or `> 64 KiB` frame |
| `BACKEND_UNAVAILABLE` | `Robot host runtime is temporarily unavailable.` | Local Unix IPC socket disconnected or timed out |

---

## Contract `C-IPC-01`: Mapping Runtime Status, Pose, Pause/Resume & Streamed Map IPC (`U1` -> `U2`)

- **Security**: All sockets reside in the `0700` owner-only `runtime_dir` and authenticate `SO_PEERCRED` (`ucred.uid == os.getuid()`).
- **Splitting Small Status (`< 1 KiB`) from Large Maps (`SOCK_STREAM`)**:
  - `laptop_status.sock` (`AF_UNIX` `SOCK_SEQPACKET`, `< 1 KiB` payload): adds `sessionOrigin`, `mapRevision`, `pose`, `poseValidity`, `canResume`, and `poseMonotonicNs` directly to `{"op": "status"}` so `U2` polls at `>= 5 Hz` without ever fetching occupancy arrays.
  - `laptop_map.sock` (`AF_UNIX` `SOCK_STREAM`, 4-byte unsigned big-endian length prefix `[uint32_be length][json_bytes]`, max `8 MiB`): serves `{"op": "map_snapshot", "knownRevision": <int>}` returning either `{"unchanged": true, "mapRevision": <int>}` or the full header (`mapId`, `frameId`, `width`, `height`, `resolution`, `origin: {x, y, yaw}`) plus `zlib`-compressed raw `int8` occupancy bytes encoded in Base64 (`occupancyZlibBase64`). Safely returns `{"hasMap": false, "mapRevision": 0}` when `mapId == "none"` (`No Map Loaded`).
  - `laptop_operator.sock` (`AF_UNIX` `SOCK_SEQPACKET`): existing `{"op": "pause"}` and `{"op": "resume"}` remain idempotent; `U1` keeps `>= 5 Hz` `/map`-independent pose updates active in `ready`/`paused`/`stopped` phases without mutating a paused `Known Map` occupancy grid.
- **Error & Timeout Rules**: `U2` uses a `150 ms` read timeout on `laptop_status.sock`, `500 ms` on `laptop_map.sock`, and `2000 ms` on `laptop_operator.sock` `pause`/`resume`; `send_result()` handles `EMSGSIZE` gracefully without crashing `step_once()`.

```yaml
schema: c-ipc-01/v1.0
sockets:
  laptop_status.sock:
    type: AF_UNIX_SOCK_SEQPACKET
    max_record_bytes: 16384
    request: { op: status }
    response:
      required: [ok, sessionId, mapId, sessionOrigin, phase, canResume, mapRevision, poseValid, poseMonotonicNs]
      properties:
        ok: { type: boolean }
        sessionId: { type: string }
        mapId: { type: string }
        sessionOrigin: { type: string, enum: [none, created, selected] }
        phase: { type: string, enum: [none, ready, running, recovering, saving, paused, stopped, faulted] }
        canResume: { type: boolean }
        mapRevision: { type: integer, minimum: 0 }
        pose: { type: ["object", "null"], properties: { x: number, y: number, yaw: number } }
        poseValid: { type: boolean }
        poseMonotonicNs: { type: integer }
        faultReason: { type: ["string", "null"] }
  laptop_map.sock:
    type: AF_UNIX_SOCK_STREAM
    framing: uint32_be_length_prefix_json
    max_frame_bytes: 8388608
    request:
      required: [op]
      properties:
        op: { const: map_snapshot }
        knownRevision: { type: integer, minimum: 0 }
    response:
      required: [ok, hasMap, mapRevision]
      properties:
        ok: { type: boolean }
        hasMap: { type: boolean }
        unchanged: { type: boolean }
        mapRevision: { type: integer }
        mapId: { type: string }
        frameId: { type: string }
        width: { type: integer, minimum: 0 }
        height: { type: integer, minimum: 0 }
        resolution: { type: number }
        origin: { type: object, properties: { x: number, y: number, yaw: number } }
        encoding: { const: "zlib-i8-base64" }
        occupancyZlibBase64: { type: string }
  laptop_operator.sock:
    type: AF_UNIX_SOCK_SEQPACKET
    operations:
      - request: { op: pause }
        response: { required: [ok, phase], properties: { ok: boolean, phase: string, reason: ["string", "null"] } }
      - request: { op: resume }
        response: { required: [ok, phase], properties: { ok: boolean, phase: string, reason: ["string", "null"] } }
```

---

## Contract `C-IPC-02`: Unified Motion Gate IPC (`operator.sock` & `physical_operator.sock`, `U1` -> `U2`)

- **Transport & Security**: Owner-only `0700` `SO_PEERCRED` `AF_UNIX` `SOCK_SEQPACKET` (`operator.sock` in `simulation_profile_node.py`, identical schema on `physical_operator.sock` in `physical_mapping_node.py`). `robot.psk` and C3 UDP never cross this socket.
- **Physical C3 Semantics (`Q2 A`, aligned with `controller.hpp:66,97-104`)**:
  - `{"op": "drive"}` in `manual` mode checks `_check_inputs()` + fault state, acquires/renews a C3 `DRIVE_PERMISSION` window with a fresh monotonic `authorization_id` if currently `stopped`, clamps velocity through `CommandGate` (`±0.15 m/s`, `±0.60 rad/s`), and forwards `DRIVE` with a `<= 200 ms` validity deadline.
  - `{"op": "stop"}` (on D-pad release, manual `STOP`, host drive-lease expiry `<= 200 ms`, mode exit, control release, or fault) immediately zeroes velocity and issues explicit C3 `STOP`, leaving ESP32-S3 cleanly in `DriveState::stopped` (`Fault::none`) ready for the next press.
- **Simulation Parity**: `SimulationProfile` preserves legacy `SimulationModeGate` behavior for existing tests while exposing `linearVelocityMps`, `angularVelocityRadps`, `stationary`, `gateTransitionState`, `faultReason`, `hardwareInhibited`, and `{"op": "stop"}` / `{"op": "init_autonomous"}` on `operator.sock`. `U2` enforces supervised-manual fault/stale blocking uniformly from `state` responses on both profiles (and `U1` enforces `_check_inputs()` fail-closed inside `PhysicalMotionGate`).
- **Async Mode Switch Handling**: `{"op": "mode", "mode": "..."}` returns `{"accepted": true, "transitionState": "idle" | "transitioning"}`; `U2` polls `state` (`50 ms` cadence, `2.5 s` hard timeout) until `transitionState == "idle"` or `"faulted"` while reporting `gateTransitionState` to `U3`.

```yaml
schema: c-ipc-02/v1.0
socket_type: AF_UNIX_SOCK_SEQPACKET
max_record_bytes: 16384
operations:
  state:
    request: { op: state }
    response:
      required: [ok, profile, mode, gateEpoch, modeGeneration, transitionState, stationary, hardwareInhibited]
      properties:
        ok: { type: boolean }
        profile: { type: string, enum: [simulation, physical] }
        mode: { type: string, enum: [autonomous, manual] }
        gateEpoch: { type: integer }
        modeGeneration: { type: integer }
        transitionState: { type: string, enum: [idle, transitioning, faulted] }
        stationary: { type: boolean }
        linearVelocityMps: { type: ["number", "null"] }
        angularVelocityRadps: { type: ["number", "null"] }
        hardwareInhibited: { type: boolean }
        faultReason: { type: ["string", "null"] }
  init_autonomous:
    request: { op: init_autonomous }
    response: { required: [ok, mode], properties: { ok: boolean, mode: string, reason: ["string", "null"] } }
  mode:
    request:
      required: [op, mode]
      properties:
        op: { const: mode }
        mode: { type: string, enum: [autonomous, manual] }
    response:
      required: [ok, accepted, transitionState]
      properties:
        ok: { type: boolean }
        accepted: { type: boolean }
        transitionState: { type: string, enum: [idle, transitioning, faulted] }
        reason: { type: ["string", "null"] }
  drive:
    request:
      required: [op, seq, linearMps, angularRadps, leaseDurationMs]
      properties:
        op: { const: drive }
        seq: { type: integer, minimum: 1 }
        linearMps: { type: number }
        angularRadps: { type: number }
        leaseDurationMs: { type: integer, minimum: 50, maximum: 300 }
    response:
      required: [ok, accepted]
      properties:
        ok: { type: boolean }
        accepted: { type: boolean }
        clampedLinearMps: { type: number }
        clampedAngularRadps: { type: number }
        reason: { type: ["string", "null"] }
  stop:
    request:
      required: [op, reason]
      properties:
        op: { const: stop }
        reason: { type: string }
    response:
      required: [ok, stopped]
      properties:
        ok: { type: boolean }
        stopped: { type: boolean }
        reason: { type: ["string", "null"] }
```

---

## Contract `C-PKG-01`: Offline Frontend Static Bundle Staging (`U3` -> `U4`)

- `U3` builds exclusively inside `web-control-ui/dist/` (never modifying `ros2_ws/` during `U3` development) and emits `web-control-ui/dist/asset-manifest.json`.
- `U4` stages `web-control-ui/dist/` into `ros2_ws/src/amr_bringup/web_static/`, installs `share/amr_bringup/web_static/` via `setup.py` `data_files`, updates `scripts/amr_release_checks.sh` (`build_release_ros`), and allowlists `amr_bringup/web_control/*.py` + `share/amr_bringup/web_static/*` in `scripts/release_archive.py`.

```yaml
schema: c-pkg-01/v1.0
artifact_root: web-control-ui/dist/
manifest_file: web-control-ui/dist/asset-manifest.json
manifest_schema:
  required: [schemaVersion, entrypoint, files]
  properties:
    schemaVersion: { const: "1.0.0" }
    entrypoint: { const: "index.html" }
    files:
      type: array
      items:
        type: object
        required: [path, sha256, bytes]
        properties:
          path: { type: string, description: "Relative POSIX path under dist/ (no .. or absolute paths)" }
          sha256: { type: string, pattern: "^[0-9a-f]{64}$" }
          bytes: { type: integer, minimum: 0 }
invariants:
  - Zero external http:// or https:// asset references in any HTML, CSS, or JS file under dist/
  - All fonts use system font stacks only
```

---

## Contract `C-RUN-01`: Launch & Gateway CLI Configuration (`U1` & `U2` -> `U4`)

```yaml
schema: c-run-01/v1.0
executable: amr_web_gateway
cli_flags:
  --host: { type: string, default: "0.0.0.0", note: "Supports 127.0.0.1 laptop-only binding" }
  --port: { type: integer, default: 8080, range: [1, 65535] }
  --profile: { type: string, enum: [simulation, physical], required: true }
  --runtime-dir: { type: string, required: true, note: "Must be existing 0700 owner-only directory" }
  --static-dir: { type: string, required: true, note: "Must contain index.html + asset-manifest.json" }
  --startup-mode: { type: string, enum: [autonomous, manual], default: autonomous }
startup_stdout_contract:
  - Prints exact local URL line: "AMR Web Control UI (local): http://localhost:<port>/"
  - Prints LAN IPv4 URL line(s) when bound to 0.0.0.0: "AMR Web Control UI (LAN):   http://<lan-ip>:<port>/"
exit_codes:
  0: Clean SIGINT/SIGTERM shutdown
  2: Invalid CLI parameter (--port out of range, invalid --host, missing --static-dir or index.html)
  3: Bind failure (port already in use or permission denied)
environment_invariants:
  - ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST preserved across all simulation and physical launches
```

---

## Contract Ownership & Evolution Rules

1. **Single Owner Per Contract**: `U2` owns `C-UI-01`, `C-UI-02`, and `C-RUN-01` (gateway CLI); `U1` owns `C-IPC-01` and `C-IPC-02`; `U3` owns `C-PKG-01`.
2. **Additive Backward Compatibility**: Providers may add new optional JSON fields without bumping major version; all consumers MUST ignore unknown fields cleanly (`corner-checklist.md`).
3. **Breaking Change Protocol**: Removing fields, narrowing enums, or changing framing requires bumping the major version (`/api/v2`, `/ws/v2`, `v2.0`) and updating both provider and consumer contract tests in the same integration pass.
4. **Secret Isolation Guarantee**: No contract (`C-UI-01` through `C-RUN-01`) may ever carry `robot.psk` material, raw C3 HMAC keys, or raw UDP frames.

---

## Open Questions

| Contract | Question | Blocks |
|---|---|---|
| `C-IPC-02` | Confirm exact empirical stationary threshold constants (`|v| <= 0.01 m/s`, `|w| <= 0.05 rad/s` for `>= 250 ms` vs. `SimulationModeGate`'s `<= 0.01 rad/s` wheel speed) during `U1` unit/Gazebo testing | None (non-blocking calibration constant; schema carries boolean `stationary` + numeric velocities) |
| `C-IPC-01` | Confirm whether `laptop_map.sock` serves `zlib` level `1` (fastest compression, `< 2 ms` on 400x400 grid) vs. default level `6` during `U1` benchmarking | None (non-blocking; standard `zlib.decompress` accepts any zlib compression level) |
