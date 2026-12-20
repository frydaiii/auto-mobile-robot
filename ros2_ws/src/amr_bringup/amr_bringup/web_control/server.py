"""Zero-dependency stdlib asyncio HTTP/1.1 + RFC 6455 WebSocket gateway & CLI (`C-UI-01`, `C-UI-02`, `C-RUN-01`)."""

from __future__ import annotations

import argparse
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import hashlib
import ipaddress
import json
import mimetypes
from pathlib import Path
import signal
import socket
import struct
import sys
import time
from typing import Any, Callable
from urllib.parse import unquote
import uuid

from .coordinator import AuditLogger, CommandOutcome, OperatorControlCoordinator, make_command_result
from .ipc_clients import LocalUnixIpcClients, validate_runtime_dir
from .projector import (
    LiveMapTelemetryProjector,
    classify_mapping_status,
    empty_map_wire,
    personalize_status_snapshot,
)

WS_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
MAX_CLIENT_FRAME_BYTES = 65536
HTTP_READ_TIMEOUT_S = 2.0
TICK_INTERVAL_S = 0.05
STATUS_POLL_INTERVAL_S = 0.20
MAP_POLL_INTERVAL_S = 1.00
MODE_SWITCH_TIMEOUT_S = 2.50
MODE_POLL_INTERVAL_S = 0.05
CLIENT_QUEUE_MAX = 32

EXIT_OK = 0
EXIT_INVALID_CONFIG = 2
EXIT_BIND_ERROR = 3

CONTENT_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.mjs': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.svg': 'image/svg+xml',
}


class WsProtocolError(Exception):
    """Raised when an RFC 6455 client violates WebSocket framing."""

    def __init__(self, close_code: int, message: str) -> None:
        super().__init__(message)
        self.close_code = close_code


class WsPayloadTooLarge(WsProtocolError):
    """Raised when an inbound client WebSocket payload exceeds 64 KiB."""

    def __init__(self) -> None:
        super().__init__(1009, 'WebSocket frame exceeded 64 KiB cap')


def compute_ws_accept(sec_ws_key: str) -> str:
    digest = hashlib.sha1((sec_ws_key.strip() + WS_GUID).encode('ascii')).digest()
    return base64.b64encode(digest).decode('ascii')


def encode_ws_frame(opcode: int, payload: bytes) -> bytes:
    header = bytearray([0x80 | (opcode & 0x0F)])
    length = len(payload)
    if length < 126:
        header.append(length)
    elif length < 65536:
        header.append(126)
        header.extend(struct.pack('!H', length))
    else:
        header.append(127)
        header.extend(struct.pack('!Q', length))
    return bytes(header) + payload


async def _read_single_ws_frame(reader: asyncio.StreamReader, max_bytes: int) -> tuple[bool, int, bytes] | None:
    try:
        hdr = await reader.readexactly(2)
        fin = bool(hdr[0] & 0x80)
        opcode = hdr[0] & 0x0F
        masked = bool(hdr[1] & 0x80)
        if not masked:
            raise WsProtocolError(1002, 'Client WebSocket frames must be masked')
        length = hdr[1] & 0x7F
        if length == 126:
            length = struct.unpack('!H', await reader.readexactly(2))[0]
        elif length == 127:
            length = struct.unpack('!Q', await reader.readexactly(8))[0]
        if length > max_bytes:
            raise WsPayloadTooLarge()
        mask_key = await reader.readexactly(4)
        raw = await reader.readexactly(length) if length > 0 else b''
    except (asyncio.IncompleteReadError, ConnectionError):
        return None
    unmasked = bytes(b ^ mask_key[i & 3] for i, b in enumerate(raw))
    return fin, opcode, unmasked


async def read_ws_message(
    reader: asyncio.StreamReader,
    send_pong: Callable[[bytes], None],
    max_bytes: int = MAX_CLIENT_FRAME_BYTES,
) -> tuple[int, bytes] | None:
    """Read one complete (possibly fragmented) RFC 6455 message, answering PING frames inline."""
    msg_opcode: int | None = None
    chunks = bytearray()
    while True:
        frame = await _read_single_ws_frame(reader, max_bytes)
        if frame is None:
            return None
        fin, opcode, payload = frame
        if opcode == 0x8:
            return 0x8, payload
        if opcode == 0x9:
            send_pong(payload)
            continue
        if opcode == 0xA:
            continue
        if opcode in (0x1, 0x2):
            if msg_opcode is not None:
                raise WsProtocolError(1002, 'Nested data frame during fragmentation')
            msg_opcode = opcode
        elif opcode == 0x0:
            if msg_opcode is None:
                raise WsProtocolError(1002, 'Unexpected continuation frame')
        else:
            raise WsProtocolError(1002, f'Unsupported opcode: {opcode}')
        if len(chunks) + len(payload) > max_bytes:
            raise WsPayloadTooLarge()
        chunks.extend(payload)
        if fin:
            return msg_opcode, bytes(chunks)


def validate_static_dir(path: str | Path) -> Path:
    """Validate that static_dir contains index.html and a valid C-PKG-01 asset-manifest.json."""
    static_dir = Path(path)
    if not static_dir.is_dir():
        raise ValueError(f'static_dir does not exist or is not a directory: {static_dir}')
    index_path = static_dir / 'index.html'
    manifest_path = static_dir / 'asset-manifest.json'
    if not index_path.is_file() or not manifest_path.is_file():
        raise ValueError(f'static_dir must contain index.html and asset-manifest.json: {static_dir}')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (
        not isinstance(manifest, dict)
        or manifest.get('schemaVersion') != '1.0.0'
        or manifest.get('entrypoint') != 'index.html'
        or not isinstance(manifest.get('files'), list)
    ):
        raise ValueError(f'invalid C-PKG-01 asset-manifest.json in {static_dir}')
    return static_dir


def validate_host(host: str) -> str:
    if host == 'localhost':
        return '127.0.0.1'
    ipaddress.ip_address(host)
    return host


def detect_lan_ipv4_addresses() -> list[str]:
    """Detect non-loopback local IPv4 addresses without performing external network traffic."""
    found: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith('127.') and ip not in found:
                found.append(ip)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('10.255.255.255', 1))
            ip = probe.getsockname()[0]
            if not ip.startswith('127.') and ip not in found:
                found.append(ip)
    except OSError:
        pass
    return found


def format_startup_urls(host: str, port: int, lan_ips: list[str] | None = None) -> list[str]:
    """Build exact C-RUN-01 stdout startup URL lines."""
    lines = [f'AMR Web Control UI (local): http://localhost:{port}/']
    if host == '0.0.0.0':
        ips = detect_lan_ipv4_addresses() if lan_ips is None else lan_ips
        for ip in ips:
            lines.append(f'AMR Web Control UI (LAN):   http://{ip}:{port}/')
    return lines


@dataclass
class BrowserClientSession:
    client_session_id: str
    remote_address: str
    protocol_version: str
    connected_at_ns: int
    writer: asyncio.StreamWriter
    queue: asyncio.Queue[bytes | None] = field(default_factory=lambda: asyncio.Queue(maxsize=CLIENT_QUEUE_MAX))
    last_sent_map_revision: int = -1

    def enqueue(self, frame_bytes: bytes, *, is_controller: bool) -> bool:
        try:
            self.queue.put_nowait(frame_bytes)
            return True
        except asyncio.QueueFull:
            if not is_controller:
                try:
                    self.queue.get_nowait()
                    self.queue.put_nowait(frame_bytes)
                    return True
                except asyncio.QueueEmpty:
                    return False
            return False


class WebControlGatewayServer:
    """Offline local HTTP/1.1 + RFC 6455 WebSocket gateway server."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        profile: str,
        static_dir: Path,
        ipc: Any,
        startup_mode: str = 'autonomous',
        clock_ns: Callable[[], int] = time.monotonic_ns,
        audit: AuditLogger | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.profile = profile
        self.static_dir = validate_static_dir(static_dir).resolve()
        self._allowed_static = self._load_static_allowlist(self.static_dir)
        self.ipc = ipc
        self.startup_mode = startup_mode
        self._clock_ns = clock_ns
        self.audit = audit or AuditLogger(profile=profile, clock_ns=clock_ns, sink=lambda _: None)
        self.coordinator = OperatorControlCoordinator(profile=profile, clock_ns=clock_ns, audit=self.audit)
        self.projector = LiveMapTelemetryProjector(profile=profile, clock_ns=clock_ns)

        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='amr-ipc')
        self._server: asyncio.AbstractServer | None = None
        self._tasks: list[asyncio.Task[Any]] = []
        self._bg_tasks: set[asyncio.Task[Any]] = set()
        self._clients: dict[str, BrowserClientSession] = {}
        self._mapping_status: dict = {'ok': False}
        self._gate_state: dict = {'ok': False}
        self._last_map_poll_ns = 0
        self._startup_mode_applied = False
        self._stopped = False

    @property
    def bound_port(self) -> int:
        if self._server is None or not self._server.sockets:
            return self.port
        return int(self._server.sockets[0].getsockname()[1])

    async def _run_ipc(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, lambda: fn(*args, **kwargs))

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle_connection, self.host, self.port)
        await self.poll_once()
        self._tasks = [
            asyncio.create_task(self._tick_loop()),
            asyncio.create_task(self._poll_loop()),
        ]
        self.audit.log('gateway_started', details={'host': self.host, 'port': self.bound_port})

    @staticmethod
    def _enqueue_close_sentinel(session: BrowserClientSession) -> None:
        if session.queue.full():
            try:
                session.queue.get_nowait()
            except asyncio.QueueEmpty:  # pragma: no cover
                pass
        session.queue.put_nowait(None)

    def _spawn_command_task(self, coro: Any) -> asyncio.Task[Any]:
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        return task

    async def stop(self) -> None:
        self._stopped = True
        pending = [*self._tasks, *self._bg_tasks]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        self._tasks.clear()
        self._bg_tasks.clear()
        for session in list(self._clients.values()):
            self._enqueue_close_sentinel(session)
            session.writer.close()
        self._clients.clear()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        self._executor.shutdown(wait=False, cancel_futures=True)

    async def poll_once(self) -> None:
        """Poll U1 mapping status, gate state, and map snapshot when revision advances."""
        mapping_status, gate_state = await asyncio.gather(
            self._run_ipc(self.ipc.get_mapping_status),
            self._run_ipc(self.ipc.get_gate_state),
        )
        self._mapping_status = mapping_status if isinstance(mapping_status, dict) else {'ok': False}
        self._gate_state = gate_state if isinstance(gate_state, dict) else {'ok': False}

        if not self._startup_mode_applied and self._gate_state.get('ok'):
            if self._gate_state.get('mode') == self.startup_mode and self._gate_state.get('transitionState') == 'idle':
                self._startup_mode_applied = True
            else:
                if self.startup_mode == 'autonomous':
                    resp = await self._run_ipc(self.ipc.init_autonomous)
                    applied = isinstance(resp, dict) and bool(resp.get('ok'))
                else:
                    resp = await self._run_ipc(self.ipc.request_mode, 'manual')
                    applied = isinstance(resp, dict) and bool(resp.get('ok')) and bool(resp.get('accepted'))
                if applied:
                    self._startup_mode_applied = True
                    refreshed = await self._run_ipc(self.ipc.get_gate_state)
                    if isinstance(refreshed, dict):
                        self._gate_state = refreshed

        map_classification = classify_mapping_status(self._mapping_status)
        now_ns = self._clock_ns()
        reported_rev = int(self._mapping_status.get('mapRevision') or 0) if self._mapping_status.get('ok') else 0
        clearing_map = map_classification == 'none' and self.projector.current_map is not None
        should_poll_map = (
            clearing_map
            or reported_rev != self.projector.known_map_revision
            or now_ns - self._last_map_poll_ns >= int(MAP_POLL_INTERVAL_S * 1_000_000_000)
        )
        if should_poll_map:
            self._last_map_poll_ns = now_ns
            raw_map = (
                {'ok': True, 'hasMap': False}
                if map_classification == 'none'
                else await self._run_ipc(self.ipc.get_map_snapshot, self.projector.known_map_revision)
            )
            changed, snap = self.projector.update_map_snapshot(raw_map, map_classification)
            if changed:
                await self._broadcast_map(snap, map_classification)

    async def _poll_loop(self) -> None:
        while not self._stopped:
            await asyncio.sleep(STATUS_POLL_INTERVAL_S)
            await self.poll_once()
            self._broadcast_status()

    async def _tick_loop(self) -> None:
        while not self._stopped:
            await asyncio.sleep(TICK_INTERVAL_S)
            outcome = self.coordinator.tick()
            await self._apply_outcome(None, outcome)

    def _send_json(self, session: BrowserClientSession, payload: dict) -> None:
        raw = json.dumps(payload, allow_nan=False, separators=(',', ':')).encode('utf-8')
        frame = encode_ws_frame(0x1, raw)
        is_ctrl = session.client_session_id == self.coordinator.holder_session_id
        session.enqueue(frame, is_controller=is_ctrl)

    def _broadcast_status(self) -> None:
        clients = list(self._clients.values())
        if not clients:
            return
        holder = self.coordinator.holder_session_id
        epoch = self.coordinator.control_epoch
        preset = self.coordinator.speed_preset
        base_snap = self.projector.build_status_snapshot(
            mapping_status=self._mapping_status,
            gate_state=self._gate_state,
            holder_session_id=holder,
            control_epoch=epoch,
            speed_preset=preset,
            for_session_id=None,
        )
        viewer_frame = encode_ws_frame(
            0x1,
            json.dumps({'type': 'status', 'data': base_snap}, allow_nan=False, separators=(',', ':')).encode('utf-8'),
        )
        ctrl_frame = None
        if holder is not None:
            ctrl_snap = personalize_status_snapshot(base_snap, holder_session_id=holder, for_session_id=holder)
            ctrl_frame = encode_ws_frame(
                0x1,
                json.dumps({'type': 'status', 'data': ctrl_snap}, allow_nan=False, separators=(',', ':')).encode(
                    'utf-8'
                ),
            )
        for session in clients:
            is_ctrl = holder is not None and session.client_session_id == holder
            session.enqueue(ctrl_frame if (is_ctrl and ctrl_frame is not None) else viewer_frame, is_controller=is_ctrl)

    async def _broadcast_map(self, snap: Any, map_classification: str) -> None:
        payload = snap.to_wire(map_classification) if snap is not None else empty_map_wire(0)
        rev = payload['mapRevision']
        frame_bytes = encode_ws_frame(
            0x1,
            json.dumps({'type': 'map', 'data': payload}, allow_nan=False, separators=(',', ':')).encode('utf-8'),
        )
        holder = self.coordinator.holder_session_id
        for session in list(self._clients.values()):
            session.last_sent_map_revision = rev
            session.enqueue(frame_bytes, is_controller=(session.client_session_id == holder))

    async def _apply_outcome(self, requester: BrowserClientSession | None, outcome: CommandOutcome) -> None:
        for target_id, demotion in outcome.demotions:
            target = self._clients.get(target_id)
            if target is not None:
                self._send_json(target, demotion)

        if outcome.result is not None and requester is not None:
            self._send_json(requester, outcome.result)

        if outcome.ipc_action is not None:
            action = outcome.ipc_action
            op = action.get('op')
            if op == 'stop':
                resp = await self._run_ipc(self.ipc.send_stop, action['reason'])
                if not isinstance(resp, dict) or not resp.get('ok'):
                    self.audit.log(
                        'stop_ipc_failed',
                        level='ERROR',
                        control_epoch=self.coordinator.control_epoch,
                        client_session_id=requester.client_session_id if requester else None,
                        details={
                            'reason': action['reason'],
                            'ipcError': resp.get('reason') if isinstance(resp, dict) else None,
                        },
                    )
            elif op == 'drive':
                resp = await self._run_ipc(
                    self.ipc.send_drive,
                    seq=action['seq'],
                    linear_mps=action['linearMps'],
                    angular_radps=action['angularRadps'],
                    lease_duration_ms=action['leaseDurationMs'],
                    gate_epoch=action['gateEpoch'],
                    mode_generation=action['modeGeneration'],
                )
                req_id = requester.client_session_id if requester is not None else ''
                follow_up = self.coordinator.on_drive_ipc_result(req_id, resp if isinstance(resp, dict) else {})
                if (
                    follow_up.result is not None
                    and requester is not None
                    and requester.client_session_id in self._clients
                ):
                    self._send_json(requester, follow_up.result)
            elif op in ('pause', 'resume') and requester is not None:
                req_id = str(action.get('requestId', ''))
                self._spawn_command_task(self._execute_mapping_op(requester, op, req_id))
            elif op == 'mode' and requester is not None:
                self._spawn_command_task(
                    self._execute_mode_switch(requester, action['requestId'], action['targetMode'])
                )
            elif op == 'clear_inhibit' and requester is not None:
                req_id = str(action.get('requestId', ''))
                self._spawn_command_task(self._execute_clear_inhibit(requester, req_id))

        if outcome.broadcast_status:
            self._broadcast_status()

    async def _execute_clear_inhibit(self, requester: BrowserClientSession, request_id: str) -> None:
        resp = await self._run_ipc(self.ipc.clear_inhibit)
        if isinstance(resp, dict) and resp.get('ok') and resp.get('recovered'):
            res = make_command_result(
                request_id=request_id,
                action='clear_inhibit',
                accepted=True,
                control_epoch=self.coordinator.control_epoch,
            )
        elif not isinstance(resp, dict) or resp.get('unavailable'):
            res = make_command_result(
                request_id=request_id,
                action='clear_inhibit',
                accepted=False,
                control_epoch=self.coordinator.control_epoch,
                code='BACKEND_UNAVAILABLE',
            )
        else:
            res = make_command_result(
                request_id=request_id,
                action='clear_inhibit',
                accepted=False,
                control_epoch=self.coordinator.control_epoch,
                code='HARDWARE_INHIBITED',
                message='Cannot clear inhibit yet — verify all sensors are fresh and wheels are stopped.',
            )
        await self.poll_once()
        self._broadcast_status()
        if requester.client_session_id in self._clients:
            self._send_json(requester, res)

    async def _execute_mapping_op(self, requester: BrowserClientSession, op: str, request_id: str) -> None:
        action_name = 'stop_mapping' if op == 'pause' else 'resume_mapping'
        fn = self.ipc.pause_mapping if op == 'pause' else self.ipc.resume_mapping
        resp = await self._run_ipc(fn)
        if isinstance(resp, dict) and resp.get('ok'):
            res = make_command_result(
                request_id=request_id,
                action=action_name,
                accepted=True,
                control_epoch=self.coordinator.control_epoch,
            )
        else:
            reason = str((resp or {}).get('reason') or '').lower() if isinstance(resp, dict) else ''
            if not isinstance(resp, dict) or resp.get('unavailable'):
                code = 'BACKEND_UNAVAILABLE'
            elif 'save' in reason or 'saving' in reason:
                code = 'MAPPING_SAVING'
            elif any(token in reason for token in ('fresh', 'fault', 'ineligible', 'inhibit')):
                code = 'HARDWARE_INHIBITED'
            else:
                code = 'NOT_RESUMABLE' if op == 'resume' else 'HARDWARE_INHIBITED'
            res = make_command_result(
                request_id=request_id,
                action=action_name,
                accepted=False,
                control_epoch=self.coordinator.control_epoch,
                code=code,
            )
        await self.poll_once()
        self._broadcast_status()
        if requester.client_session_id in self._clients:
            self._send_json(requester, res)

    async def _execute_mode_switch(self, requester: BrowserClientSession, request_id: str, target_mode: str) -> None:
        def _active_requester() -> BrowserClientSession | None:
            return requester if requester.client_session_id in self._clients else None

        try:
            resp = await self._run_ipc(self.ipc.request_mode, target_mode)
            if not isinstance(resp, dict) or not resp.get('ok') or not resp.get('accepted'):
                code = (
                    'BACKEND_UNAVAILABLE'
                    if (not isinstance(resp, dict) or resp.get('unavailable'))
                    else 'HARDWARE_INHIBITED'
                )
                outcome = self.coordinator.finish_mode_switch(request_id, target_mode, accepted=False, code=code)
                await self._apply_outcome(_active_requester(), outcome)
                return

            deadline = time.monotonic() + MODE_SWITCH_TIMEOUT_S
            while resp.get('transitionState') == 'transitioning':
                await asyncio.sleep(MODE_POLL_INTERVAL_S)
                state = await self._run_ipc(self.ipc.get_gate_state)
                self._gate_state = state if isinstance(state, dict) else {'ok': False}
                self._broadcast_status()
                if not self._gate_state.get('ok'):
                    outcome = self.coordinator.finish_mode_switch(
                        request_id, target_mode, accepted=False, code='BACKEND_UNAVAILABLE'
                    )
                    await self._apply_outcome(_active_requester(), outcome)
                    return
                if self._gate_state.get('transitionState') == 'idle' and self._gate_state.get('mode') == target_mode:
                    break
                if self._gate_state.get('transitionState') == 'faulted' or (
                    self._gate_state.get('transitionState') == 'idle' and self._gate_state.get('mode') != target_mode
                ):
                    outcome = self.coordinator.finish_mode_switch(
                        request_id, target_mode, accepted=False, code='HARDWARE_INHIBITED'
                    )
                    await self._apply_outcome(_active_requester(), outcome)
                    return
                if time.monotonic() >= deadline:
                    outcome = self.coordinator.finish_mode_switch(
                        request_id, target_mode, accepted=False, code='BACKEND_UNAVAILABLE'
                    )
                    await self._apply_outcome(_active_requester(), outcome)
                    return

            await self.poll_once()
            outcome = self.coordinator.finish_mode_switch(request_id, target_mode, accepted=True)
            await self._apply_outcome(_active_requester(), outcome)
        finally:
            self.coordinator.clear_in_flight_mode_switch()

    async def _handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            raw_head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), timeout=HTTP_READ_TIMEOUT_S)
        except asyncio.LimitOverrunError:
            await self._write_http_error(writer, 413, 'INVALID_PAYLOAD', 'HTTP request exceeds 64 KiB cap.')
            return
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionError):
            writer.close()
            return

        if len(raw_head) > MAX_CLIENT_FRAME_BYTES:
            await self._write_http_error(writer, 413, 'INVALID_PAYLOAD', 'HTTP request exceeds 64 KiB cap.')
            return

        lines = raw_head.decode('iso-8859-1', errors='replace').split('\r\n')
        parts = lines[0].split()
        if len(parts) < 3:
            await self._write_http_error(writer, 400, 'INVALID_PAYLOAD', 'Malformed HTTP request line.')
            return
        method, raw_target, _ = parts[0], parts[1], parts[2]
        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ':' in line:
                k, v = line.split(':', 1)
                headers[k.strip().lower()] = v.strip()

        path_only = raw_target.split('?', 1)[0]
        if method == 'GET' and path_only == '/ws/v1/session' and headers.get('upgrade', '').lower() == 'websocket':
            ws_key = headers.get('sec-websocket-key', '')
            if not ws_key:
                await self._write_http_error(writer, 400, 'INVALID_PAYLOAD', 'Missing Sec-WebSocket-Key.')
                return
            await self._handle_websocket(reader, writer, ws_key)
            return

        if method != 'GET':
            await self._write_http_error(writer, 405, 'INVALID_PAYLOAD', 'Only GET is supported.')
            return

        if path_only == '/api/v1/health':
            mapping_ok = bool(self._mapping_status.get('ok'))
            gate_ok = bool(self._gate_state.get('ok'))
            body = {
                'status': 'ok' if (mapping_ok and gate_ok) else 'degraded',
                'apiVersion': '1.0.0',
                'profile': self.profile,
                'mappingConnected': mapping_ok,
                'gateConnected': gate_ok,
                'staticAssetsReady': True,
                'activeViewers': len(self._clients),
                'hasController': self.coordinator.holder_session_id is not None,
            }
            await self._write_http_json(writer, 200, body, no_store=True)
            return

        if path_only == '/api/v1/snapshot':
            if not self._mapping_status.get('ok') and not self._gate_state.get('ok'):
                await self._write_http_error(
                    writer, 503, 'BACKEND_UNAVAILABLE', 'Robot host runtime is temporarily unavailable.'
                )
                return
            snap = self.projector.build_status_snapshot(
                mapping_status=self._mapping_status,
                gate_state=self._gate_state,
                holder_session_id=self.coordinator.holder_session_id,
                control_epoch=self.coordinator.control_epoch,
                speed_preset=self.coordinator.speed_preset,
                is_http_snapshot=True,
            )
            await self._write_http_json(writer, 200, snap, no_store=True)
            return

        await self._serve_static(writer, path_only)

    @staticmethod
    def _load_static_allowlist(static_dir: Path) -> dict[str, Path]:
        """Build explicit manifest-backed static allowlist supporting colcon --symlink-install."""
        manifest = json.loads((static_dir / 'asset-manifest.json').read_text(encoding='utf-8'))
        allowed: dict[str, Path] = {'index.html': static_dir / 'index.html'}
        for entry in manifest.get('files', []):
            if not isinstance(entry, dict):
                continue
            rel = entry.get('path')
            if (
                isinstance(rel, str)
                and rel
                and not rel.startswith('/')
                and '\x00' not in rel
                and '..' not in rel.split('/')
            ):
                candidate = static_dir / rel
                if candidate.is_file():
                    allowed[rel] = candidate
        return allowed

    async def _serve_static(self, writer: asyncio.StreamWriter, path_only: str) -> None:
        decoded = unquote(path_only)
        if '\x00' in decoded or '..' in decoded.split('/'):
            await self._write_http_error(writer, 404, 'NOT_FOUND', 'Asset not found.')
            return
        rel = 'index.html' if decoded in ('', '/') else decoded.lstrip('/')
        candidate = self._allowed_static.get(rel)
        if candidate is None or not candidate.is_file():
            await self._write_http_error(writer, 404, 'NOT_FOUND', 'Asset not found.')
            return
        data = candidate.read_bytes()
        ctype = (
            CONTENT_TYPES.get(candidate.suffix.lower())
            or mimetypes.guess_type(candidate.name)[0]
            or 'application/octet-stream'
        )
        await self._write_http_bytes(writer, 200, data, ctype, no_store=False)

    async def _write_http_json(self, writer: asyncio.StreamWriter, status: int, body: dict, *, no_store: bool) -> None:
        raw = json.dumps(body, allow_nan=False, separators=(',', ':')).encode('utf-8')
        await self._write_http_bytes(writer, status, raw, 'application/json; charset=utf-8', no_store=no_store)

    async def _write_http_error(self, writer: asyncio.StreamWriter, status: int, code: str, message: str) -> None:
        await self._write_http_json(
            writer,
            status,
            {'code': code, 'message': message, 'error': {'code': code, 'message': message}},
            no_store=True,
        )

    async def _write_http_bytes(
        self,
        writer: asyncio.StreamWriter,
        status: int,
        body: bytes,
        content_type: str,
        *,
        no_store: bool,
    ) -> None:
        reasons = {
            200: 'OK',
            400: 'Bad Request',
            404: 'Not Found',
            405: 'Method Not Allowed',
            413: 'Payload Too Large',
            503: 'Service Unavailable',
        }
        reason = reasons.get(status, 'Error')
        lines = [
            f'HTTP/1.1 {status} {reason}',
            f'Content-Type: {content_type}',
            f'Content-Length: {len(body)}',
            "Content-Security-Policy: default-src 'self'",
            'X-Content-Type-Options: nosniff',
            'Connection: close',
        ]
        if no_store:
            lines.append('Cache-Control: no-store')
        head = ('\r\n'.join(lines) + '\r\n\r\n').encode('ascii')
        try:
            writer.write(head + body)
            await writer.drain()
        except OSError:
            pass
        finally:
            writer.close()

    async def _handle_websocket(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, sec_ws_key: str
    ) -> None:
        accept = compute_ws_accept(sec_ws_key)
        handshake = (
            'HTTP/1.1 101 Switching Protocols\r\n'
            'Upgrade: websocket\r\n'
            'Connection: Upgrade\r\n'
            f'Sec-WebSocket-Accept: {accept}\r\n\r\n'
        ).encode('ascii')
        writer.write(handshake)
        await writer.drain()

        peer_info = writer.get_extra_info('peername')
        remote = f'{peer_info[0]}:{peer_info[1]}' if isinstance(peer_info, tuple) and len(peer_info) >= 2 else 'local'
        session = BrowserClientSession(
            client_session_id=f'tab-{uuid.uuid4().hex[:12]}',
            remote_address=remote,
            protocol_version='1.0.0',
            connected_at_ns=self._clock_ns(),
            writer=writer,
        )
        self._clients[session.client_session_id] = session
        self.audit.log('client_connected', client_session_id=session.client_session_id, details={'remote': remote})

        writer_task = asyncio.create_task(self._ws_writer_loop(session))
        try:
            # Full resync on connect/reconnect: welcome + read-only status (+ map if loaded)
            self._send_json(
                session,
                {
                    'type': 'welcome',
                    'apiVersion': '1.0.0',
                    'clientSessionId': session.client_session_id,
                    'driveLeaseTimeoutMs': self.coordinator.welcome_drive_lease_ms,
                    'controlLeaseTimeoutMs': 3000,
                },
            )
            init_status = self.projector.build_status_snapshot(
                mapping_status=self._mapping_status,
                gate_state=self._gate_state,
                holder_session_id=self.coordinator.holder_session_id,
                control_epoch=self.coordinator.control_epoch,
                speed_preset=self.coordinator.speed_preset,
                for_session_id=session.client_session_id,
            )
            self._send_json(session, {'type': 'status', 'data': init_status})
            if self.projector.current_map is not None:
                session.last_sent_map_revision = self.projector.current_map.map_revision
                self._send_json(
                    session,
                    {'type': 'map', 'data': self.projector.current_map.to_wire(init_status['mapClassification'])},
                )

            def _send_pong(payload: bytes) -> None:
                session.enqueue(encode_ws_frame(0xA, payload), is_controller=True)

            while not self._stopped:
                try:
                    msg = await read_ws_message(reader, _send_pong, MAX_CLIENT_FRAME_BYTES)
                except WsPayloadTooLarge:
                    self._send_json(
                        session,
                        make_command_result(
                            request_id='',
                            action='invalid_frame',
                            accepted=False,
                            control_epoch=self.coordinator.control_epoch,
                            code='INVALID_PAYLOAD',
                        ),
                    )
                    session.enqueue(encode_ws_frame(0x8, struct.pack('!H', 1009)), is_controller=True)
                    break
                except WsProtocolError as exc:
                    session.enqueue(encode_ws_frame(0x8, struct.pack('!H', exc.close_code)), is_controller=True)
                    break

                if msg is None:
                    break
                opcode, payload = msg
                if opcode == 0x8:
                    session.enqueue(encode_ws_frame(0x8, payload[:2]), is_controller=True)
                    break
                if opcode != 0x1:
                    self._send_json(
                        session,
                        make_command_result(
                            request_id='',
                            action='invalid_frame',
                            accepted=False,
                            control_epoch=self.coordinator.control_epoch,
                            code='INVALID_PAYLOAD',
                        ),
                    )
                    continue
                try:
                    frame = json.loads(payload.decode('utf-8'))
                except (ValueError, UnicodeError):
                    self._send_json(
                        session,
                        make_command_result(
                            request_id='',
                            action='invalid_frame',
                            accepted=False,
                            control_epoch=self.coordinator.control_epoch,
                            code='INVALID_PAYLOAD',
                        ),
                    )
                    continue

                outcome = self.coordinator.handle_command(
                    session.client_session_id, frame, self._gate_state, self._mapping_status
                )
                if (
                    outcome.ipc_action is not None
                    and outcome.ipc_action.get('op') in ('pause', 'resume')
                    and isinstance(frame.get('requestId'), str)
                ):
                    outcome = CommandOutcome(
                        result=outcome.result,
                        demotions=outcome.demotions,
                        ipc_action={**outcome.ipc_action, 'requestId': frame['requestId']},
                        broadcast_status=outcome.broadcast_status,
                    )
                await self._apply_outcome(session, outcome)
        finally:
            self._clients.pop(session.client_session_id, None)
            disc_outcome = self.coordinator.on_client_disconnect(session.client_session_id)
            await self._apply_outcome(None, disc_outcome)
            self._enqueue_close_sentinel(session)
            await writer_task
            self.audit.log('client_disconnected', client_session_id=session.client_session_id)

    async def _ws_writer_loop(self, session: BrowserClientSession) -> None:
        try:
            while True:
                item = await session.queue.get()
                if item is None:
                    break
                session.writer.write(item)
                await session.writer.drain()
        except OSError:
            pass
        finally:
            session.writer.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if '--ros-args' in raw_argv:
        raw_argv = raw_argv[: raw_argv.index('--ros-args')]
    parser = argparse.ArgumentParser(prog='amr_web_gateway', description='AMR Local Offline Web Control Gateway')
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--profile', choices=('simulation', 'physical'), required=True)
    parser.add_argument('--runtime-dir', required=True)
    parser.add_argument('--static-dir', required=True)
    parser.add_argument('--startup-mode', choices=('autonomous', 'manual'), default='autonomous')
    return parser.parse_args(raw_argv)


async def _serve_forever(server: WebControlGatewayServer, host: str) -> None:
    await server.start()
    for line in format_startup_urls(host, server.bound_port):
        sys.stdout.write(f'{line}\n')
    sys.stdout.flush()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass
    try:
        await stop_event.wait()
    finally:
        await server.stop()


def main(argv: list[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        if not 1 <= args.port <= 65535:
            raise ValueError(f'--port must be between 1 and 65535, got {args.port}')
        host = validate_host(args.host)
        runtime_dir = validate_runtime_dir(args.runtime_dir)
        static_dir = validate_static_dir(args.static_dir)
    except (SystemExit, ValueError, OSError) as exc:
        if isinstance(exc, SystemExit):
            return EXIT_INVALID_CONFIG if exc.code else EXIT_OK
        sys.stderr.write(f'amr_web_gateway: invalid configuration: {exc}\n')
        return EXIT_INVALID_CONFIG

    ipc = LocalUnixIpcClients(runtime_dir=runtime_dir, profile=args.profile)
    server = WebControlGatewayServer(
        host=host,
        port=args.port,
        profile=args.profile,
        static_dir=static_dir,
        ipc=ipc,
        startup_mode=args.startup_mode,
    )
    try:
        asyncio.run(_serve_forever(server, host))
    except OSError as exc:
        sys.stderr.write(f'amr_web_gateway: bind failed on {host}:{args.port}: {exc}\n')
        return EXIT_BIND_ERROR
    except KeyboardInterrupt:
        return EXIT_OK
    return EXIT_OK


if __name__ == '__main__':  # pragma: no cover
    sys.exit(main())
