# Contract Design — Cross-Unit Boundary & Protocol Questions

Contract Design locks down the formal wire schemas, error/timeout rules, and versioning policies across our 4 Units (`U1` `u1-robot-runtime-bridges`, `U2` `u2-web-control-gateway`, `U3` `u3-web-control-ui`, `U4` `u4-launch-and-packaging`) so `U3` and `U1 -> U2` can be built and tested in parallel with confidence.

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Architect] `U1 -> U2` local IPC transport for `>= 5 Hz` live pose vs. large `>= 1 Hz` 2D occupancy grids

In the existing `amr_bringup` code, `AF_UNIX` `SOCK_SEQPACKET` enforces `PACKET_MAX = 16384` bytes (`simulation_profile_node.py:26,65`) and Linux caps single `SOCK_SEQPACKET` records at `SO_SNDBUF` (~212 KiB), while `status_snapshot()` omits `pose` and `visualization_snapshot()` sends an uncompressed JSON integer array (`~120–650 KiB` on realistic SLAM maps). How should the `U1 -> U2` contract carry both `>= 5 Hz` live pose and arbitrarily large `>= 1 Hz` occupancy grids safely?

A. **Add lightweight `pose`/`poseValidity`/`sessionOrigin`/`mapRevision` to `status_snapshot()` (`< 1 KiB` on `laptop_status.sock`) + add an owner-only `0700` `SO_PEERCRED` length-prefixed `AF_UNIX` `SOCK_STREAM` map snapshot endpoint (`laptop_map.sock`) carrying `zlib`-compressed `int8` occupancy bytes (Recommended)** — Keeps `>= 5 Hz` pose/status polling tiny (`< 1 KiB`) and non-blocking on `laptop_status.sock`, guarantees zero `16 KiB`/`EMSGSIZE` truncation on arbitrarily large discovery maps, and slashes CPU/memory overhead well below the `<= 10%` single-core budget (`NFR4`).
B. **Keep everything on `laptop_status.sock` (`SOCK_SEQPACKET`) with chunked JSON messages** — Split large occupancy grids across multiple sequential `16 KiB` `SOCK_SEQPACKET` packets with client-side reassembly.
C. **Write occupancy grids to an atomic temporary file on disk and pass the file path over `laptop_status.sock`** — Have `U1` write a binary/JSON map file every second and `U2` read it from disk.
X. Other (please specify)

[Answer]: A

---

## Q2. [Architect] Canonical physical ESP32-S3 manual D-pad release protocol (`U1` `physical_operator.sock` & `PhysicalMotionGate`)

Direct inspection of `firmware/esp32_robot_controller/core/controller.hpp` (lines `66`, `97–104`) confirms that explicit C3 `STOP` transitions an authorized controller cleanly to `DriveState::stopped` with `Fault::none` (NOT `DriveState::inhibited`), whereas any `DRIVE(0, 0)` frame arms the `250 ms` `watchdog_until_` timer which trips `DriveState::inhibited` if left idle. Which canonical contract should `U1` and `U2` implement (superseding `ADR-002`'s earlier assumption if changed)?

A. **Explicit C3 `STOP` on D-pad release, manual `STOP`, lease expiry (`<= 200 ms`), mode exit, control release, or fault — minting a fresh monotonic `authorization_id` for `DRIVE_PERMISSION` on the next press (Recommended)** — Matches `controller.hpp:97-104` and `FR3.4`/`NFR1` verbatim: releasing a D-pad button transitions the ESP32-S3 cleanly to `DriveState::stopped` (`Fault::none`) with motor permission closed while idle, avoiding idle `watchdog` trips and keeping zero firmware changes.
B. **Continuous `DRIVE(0, 0)` keepalive on D-pad release during an idle grace window (`2.0 s`), then explicit C3 `STOP`** — Keep `DRIVE_PERMISSION` open for `2.0 s` after finger lift by streaming `DRIVE(0, 0)` every `100 ms` from `U1` so rapid consecutive taps avoid re-acquiring `DRIVE_PERMISSION`, then send explicit C3 `STOP` on idle timeout, manual `STOP`, lease expiry (`<= 200 ms`), mode exit, or fault.
C. **Unbounded `DRIVE(0, 0)` keepalive for the entire duration of `manual` mode** — Never send C3 `STOP` until leaving `manual` mode or encountering a fault.
X. Other (please specify)

[Answer]: A

---

## Q3. [Architect] `U2 <-> U3` browser-to-gateway wire protocol (`/api/v1` + `/ws/v1`) and map occupancy encoding

How should `U2` (`amr_web_gateway`) and `U3` (`web-control-ui`) exchange `>= 5 Hz` status/pose updates, `>= 1 Hz` occupancy grids, and `100 ms` deadman drive commands over local Wi-Fi?

A. **Single multiplexed JSON WebSocket (`/ws/v1/session`, `<= 64 KiB` client cap) with base64-encoded `int8` + RLE occupancy grid frames + lightweight REST `/api/v1/health` and `/api/v1/snapshot` (Recommended)** — One persistent WebSocket carries server-pushed `status` (`>= 5 Hz`, including `mapClassification`, `ownershipState`, `pose`, `poseAgeMs`, `mapAgeMs`, inhibits) and `map` (`>= 1 Hz`, compact run-length-encoded `int8` occupancy array that decodes in `< 2 ms` in pure browser JS with zero external decompression libraries), plus client `session_heartbeat` (`1.0 s`), `drive_hold` (`100 ms`), `drive_stop` (`<= 50 ms`), ownership, `stop_mapping`/`resume_mapping`, and `switch_mode` commands with explicit `requestId` ACKs/rejections; `/api/v1/health` supports offline smoke checks cleanly.
B. **REST polling for map/status (`GET /api/v1/status`, `GET /api/v1/map`) + WebSocket only for manual driving** — Separate HTTP polling loops for telemetry from a dedicated driving WebSocket.
C. **Dual WebSockets (text JSON control socket + binary WebSocket for raw map frames)** — Maintain two separate WebSocket connections per browser tab.
X. Other (please specify)

[Answer]: A
