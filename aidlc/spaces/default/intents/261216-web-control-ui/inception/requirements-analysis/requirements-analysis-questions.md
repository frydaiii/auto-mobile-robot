# Requirements Analysis — Clarifying Questions

Please record your choice after each `[Answer]:` tag (for example, `[Answer]: A` or `[Answer]: X — <your details>`).

---

## Q1. [Product Owner] Exact rule distinguishing "Known Map" vs. "Discovering Map" in the web UI

In the existing `LaptopMappingService` (`laptop_mapping_node.py`), a session starts either on a brand-new map (`create-map`) or on a previously saved map (`select-map`). Because periodic checkpoints commit a map version every 20 seconds during active exploration — and a previously saved map can also be resumed (`resume`) to explore remaining frontiers — what exact rule should decide whether the UI badges and renders the view as **Known Map** versus **Discovering Map**?

A. **Session origin + active exploration rule (Recommended)** — Show **Known Map** whenever a pre-existing saved map was loaded (`select-map`) and autonomous frontier exploration is not actively running (`stopped` or `paused` / localizing); show **Discovering Map** whenever the session started as a brand-new map (`create-map`) OR whenever autonomous frontier exploration is actively `running` or `recovering` on any map.
B. **Pure session-origin rule** — Show **Known Map** for the entire lifetime of any session loaded from an existing saved map (`select-map`), even while resumed to expand frontiers, and show **Discovering Map** for the entire lifetime of any newly created map session (`create-map`) until closed.
C. **Pure runtime-phase rule** — Show **Discovering Map** only while the autonomous mapping session phase is `running` or `recovering`, and switch immediately to **Known Map** whenever the session phase is `stopped` or `paused` (even on an unfinished `create-map` session).
D. **First-checkpoint rule** — Show **Discovering Map** only until the first map version is saved to disk, and switch to **Known Map** as soon as any committed version exists.
X. Other (please specify)

[Answer]: A

---

## Q2. [Product Owner] Behavior when requesting "Switch to Manual" during an active autonomous mapping session

Per scope exclusion `EX-01`, starting and pausing autonomous mapping sessions remain in the `laptop_mapping_operator` CLI. If the robot is currently in `autonomous` mode and an autonomous mapping session is actively `running` or `recovering`, what should happen when the controlling web operator requests **Switch to Manual**?

A. **Stationary check + automatically pause active autonomous exploration on switch (Recommended)** — Require the robot to be stationary first; when stationary and the operator confirms **Switch to Manual**, automatically pause the active autonomous mapping session cleanly before switching the motion gate to `manual` (the operator resumes autonomous mapping from the CLI after switching back to `autonomous`).
B. **Require manual CLI pause first** — Block **Switch to Manual** whenever the autonomous mapping session phase is `running` or `recovering`, and show a clear reason instructing the operator to pause or stop autonomous mapping in the CLI before switching to `manual`.
C. **Switch motion gate without pausing the session** — Allow **Switch to Manual** whenever stationary while leaving the autonomous mapping session `running` in the background (dropping autonomous velocity commands until the operator switches back to `autonomous`).
D. **Immediate interrupt even while moving** — Allow **Switch to Manual** at any time without requiring the robot to be stationary first, immediately halting motion, pausing autonomous exploration, and entering `manual` mode.
X. Other (please specify)

[Answer]: X — During a mapping session, do not show the Switch to Manual button; instead show a Stop button. When Stop is pressed, halt/pause the active mapping session and show both Switch to Manual (automatically pausing the active autonomous mapping session cleanly before switching the motion gate to manual) and Resume (continue the mapping session). When in manual mode, show a Switch to Auto button that checks whether the robot is stationary and switches to autonomous mode only if stationary.

---

## Q3. [Product Owner] Formal v1 disposition of manual speed presets (`PU-06`) and host inhibit reason banner (`PU-07`)

Two secondary items from Ideation were kept conditional for Requirements Analysis: discrete manual speed presets (`PU-06`, bounded by `CommandGate` limits of `0.15 m/s` linear and `0.60 rad/s` angular) and a read-only plain-language host inhibit reason banner (`PU-07`, explaining why driving, mode switching, or control takeover is currently blocked). How should v1 requirements treat them?

A. **Include both in v1 with two speed presets (Recommended)** — Commit two discrete manual speed presets — **Slow** (`50%`: `0.075 m/s` linear, `0.30 rad/s` angular, selected by default when entering `manual` mode) and **Normal** (`100%`: `0.15 m/s` linear, `0.60 rad/s` angular) — plus the read-only plain-language host inhibit reason banner as v1 `Should-Have` functional requirements.
B. **Include three speed presets + inhibit banner in v1** — Commit **Slow** (`33%`), **Medium** (`67%`), and **Fast** (`100%` of `CommandGate` limits) plus the read-only host inhibit reason banner in v1.
C. **Include inhibit reason banner only; fixed single manual speed** — Commit the read-only plain-language host inhibit reason banner in v1 and defer speed presets (use a single fixed manual drive speed).
D. **Defer both to post-v1** — Exclude both manual speed presets and the plain-language inhibit reason banner from v1 requirements.
X. Other (please specify)

[Answer]: A

---

## Q4. [Robot Operator] Measurable safety timing, deadman cutoff, and live UI update rate targets (NFRs)

Simulation currently expires stale velocity commands after `500 ms` (`SimulationModeGate`), while physical ESP32-S3 firmware enforces a `250 ms` drive packet watchdog inside a `2000 ms` `DRIVE_PERMISSION` window (`500 ms` renewal). Which measurable timing and update-rate thresholds should govern v1 acceptance testing on the local LAN/Wi-Fi?

A. **Tight local-LAN safety and live-view targets (Recommended)** — Browser hold-heartbeat every `100 ms`; browser explicit stop sent within `<= 50 ms` of button/key release, tab blur, or visibility loss; host manual command lease timeout `<= 300 ms` (renewing physical C3 permission while actively driving and issuing explicit C3 `STOP` on release/expiry before firmware watchdog fault); end-to-end deadman command cutoff `<= 350 ms` on local LAN; robot pose/mode/status updates `>= 5 Hz` (`<= 200 ms`); 2D occupancy grid updates `>= 1 Hz` (`<= 1.0 s`).
B. **Relaxed Wi-Fi tolerance targets** — Browser hold-heartbeat every `200 ms`; host manual command lease timeout `<= 500 ms`; end-to-end deadman command cutoff `<= 500 ms`; pose/mode/status updates `>= 2 Hz` (`<= 500 ms`); 2D occupancy grid updates `>= 0.5 Hz` (`<= 2.0 s`).
C. **High-frequency targets** — Browser hold-heartbeat every `50 ms`; host manual command lease timeout `<= 200 ms`; end-to-end deadman command cutoff `<= 250 ms`; pose/mode/status updates `>= 10 Hz` (`<= 100 ms`); 2D occupancy grid updates `>= 2 Hz` (`<= 500 ms`).
D. **Deadman timeout only; best-effort UI refresh** — Specify only a `<= 500 ms` host manual command lease timeout and leave pose/status and map refresh frequencies unspecified (best-effort).
X. Other (please specify)

[Answer]: A

---

## Q5. [Robot Operator] Automatic stale-tab recovery when the controlling browser tab drops Wi-Fi or sleeps

Only one browser tab may hold **Controlling** ownership at a time while other tabs remain in **Read-Only Viewing**. If a controlling phone or laptop browser tab abruptly loses Wi-Fi, crashes, or enters mobile background sleep without clicking **Release Control**, how should control-lock ownership recover after motion is stopped?

A. **Immediate motion stop + automatic control-lock expiry after 3.0 seconds (Recommended)** — Zero manual velocity immediately upon drive-lease expiry (`<= 300 ms`) and automatically release the stale tab's **Controlling** ownership after `3.0 s` of missed tab-session heartbeats (returning the host to **No Active Controller** so any live tab can claim control immediately, while stationary takeover from another live tab also works without waiting).
B. **Immediate motion stop + 10.0-second control-lock grace period** — Zero manual velocity immediately on drive-lease expiry, hold the disconnected tab's control lock for `10.0 s` across brief Wi-Fi drops, and allow stationary takeover from another live tab during that window.
C. **Immediate motion stop only; never auto-expire control ownership** — Zero manual velocity on drive-lease expiry, but keep control ownership assigned to the disconnected tab indefinitely until it reconnects or another tab performs an explicit stationary **Take Control** takeover.
D. **Instantaneous lock revocation (`<= 500 ms`)** — Revoke both manual velocity and **Controlling** tab ownership simultaneously within `500 ms` of any missed heartbeat.
X. Other (please specify)

[Answer]: A

---

## Q6. [Developer] Local web server network binding, default port, and operator URL discovery

The web UI runs locally on the Ubuntu 26.04 LTS operator laptop (`C-02`) and must be accessible from both a browser on that laptop and a phone/tablet browser on the same local Wi-Fi network (`C-07`), while ROS 2 DDS remains isolated to `LOCALHOST` (`C-01`). What default network binding and port behavior should v1 require?

A. **Bind `0.0.0.0:8080` by default with launch/CLI overrides and startup URL printout (Recommended)** — Default the HTTP/WebSocket web gateway to `0.0.0.0:8080`, expose configurable `--host` and `--port` launch/CLI parameters (allowing `127.0.0.1` laptop-only restriction or alternate ports when needed), and print clickable `localhost` and detected LAN IPv4 URLs in the startup console output.
B. **Bind `127.0.0.1:8080` by default (laptop-only unless `--host 0.0.0.0` is passed)** — Default to loopback-only and require an explicit launch override whenever connecting from a phone or tablet over local Wi-Fi.
C. **Bind `0.0.0.0` on a random ephemeral port (`0`)** — Assign a new dynamic port on every launch and print the chosen URL in the terminal.
D. **Hardcode `0.0.0.0:3000` without launch/CLI overrides** — Use a fixed non-configurable bind address and port across all launches.
X. Other (please specify)

[Answer]: A

---

## Consolidated Summary Confirmation

- **Known Map vs. Discovering Map rule (Q1)**: Show **Known Map** when a previously saved map is loaded (`select-map`) and autonomous exploration is not actively running (`stopped`/`paused`/localizing); show **Discovering Map** when the session started on a new map (`create-map`) OR whenever autonomous frontier exploration is actively `running` or `recovering`.
- **Active mapping session & mode-switching flow (Q2 — narrows Ideation `EX-01`)**: While an autonomous mapping session is actively running, hide `Switch to Manual` and show a **Stop** button instead. Pressing **Stop** halts/pauses the active mapping session and reveals **Switch to Manual** (ensuring the active autonomous mapping session is cleanly paused before switching the motion gate to `manual`) and **Resume** (to continue the mapping session). While in `manual` mode, show **Switch to Auto**; pressing it checks that the robot is stationary and switches the motion gate back to `autonomous` only if stationary (returning cleanly to `autonomous` paused state when a mapping session exists, without auto-moving until **Resume** is pressed). Session creation, saved-map selection, and saved-map CRUD remain in the `laptop_mapping_operator` CLI.
- **Secondary v1 features (Q3)**: Include two manual speed presets (**Slow** `50%` = `0.075 m/s` linear, `0.30 rad/s` angular as default on manual entry; **Normal** `100%` = `0.15 m/s` linear, `0.60 rad/s` angular) and a read-only plain-language host inhibit reason banner as v1 `Should-Have` requirements.
- **Safety timing & live UI update NFRs (Q4)**: Browser hold-heartbeat `100 ms`; explicit stop within `<= 50 ms` of release/blur/visibility-loss; host manual command lease timeout `<= 300 ms` (renewing physical C3 permission while held and sending explicit C3 `STOP` on release/expiry before the `250 ms` firmware watchdog); end-to-end deadman command cutoff `<= 350 ms` on LAN; pose/mode/status UI updates `>= 5 Hz` (`<= 200 ms`); 2D occupancy grid updates `>= 1 Hz` (`<= 1.0 s`).
- **Stale controlling-tab recovery (Q5)**: Zero manual velocity immediately upon drive-lease expiry (`<= 300 ms`) and automatically release stale **Controlling** tab ownership after `3.0 s` of missed tab-session heartbeats, while stationary takeover from another live tab remains available at any time.
- **Local web server bind & URL discovery (Q6)**: Default HTTP/WebSocket gateway to `0.0.0.0:8080` with configurable `--host` and `--port` overrides (including `127.0.0.1` laptop-only mode) and print `localhost` plus detected LAN IPv4 URLs on startup, keeping ROS 2 DDS `LOCALHOST`-isolated.

Does this all look correct before I generate the artifact?

- Looks correct
- Request changes

[Answer]: Looks correct
