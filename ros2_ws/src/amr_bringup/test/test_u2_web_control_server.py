"""TDD tests for U2 stdlib asyncio HTTP/1.1 + RFC 6455 WebSocket server & CLI."""

import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import struct
import zlib

from amr_bringup.web_control.server import (
    BrowserClientSession,
    EXIT_BIND_ERROR,
    EXIT_INVALID_CONFIG,
    WebControlGatewayServer,
    detect_lan_ipv4_addresses,
    encode_ws_frame,
    format_startup_urls,
    main,
    validate_host,
    validate_static_dir,
)


class FakeIpc:
    """In-memory deterministic stand-in for LocalUnixIpcClients."""

    def __init__(self, profile='simulation'):
        self.profile = profile
        self.mapping_ok = True
        self.gate_ok = True
        self.mode = 'autonomous'
        self.transition = 'idle'
        self.stationary = True
        self.phase = 'running'
        self.can_resume = False
        self.map_rev = 1
        self.stops = []
        self.drives = []
        self.init_calls = 0

    def get_mapping_status(self):
        if not self.mapping_ok:
            return {'ok': False, 'unavailable': True}
        return {
            'ok': True,
            'sessionId': 's1',
            'mapId': 'lab',
            'sessionOrigin': 'created',
            'phase': self.phase,
            'canResume': self.can_resume,
            'mapRevision': self.map_rev,
            'mapMonotonicNs': 1_000,
            'pose': {'x': 1.0, 'y': 2.0, 'yaw': 0.5},
            'poseValid': True,
            'poseMonotonicNs': 1_000,
            'faultReason': None,
        }

    def pause_mapping(self):
        self.phase = 'paused'
        self.can_resume = True
        return {'ok': True, 'phase': 'paused', 'reason': None}

    def resume_mapping(self):
        self.phase = 'running'
        self.can_resume = False
        return {'ok': True, 'phase': 'running', 'reason': None}

    def get_map_snapshot(self, known_revision=0):
        if not self.mapping_ok:
            return {'ok': False, 'hasMap': False, 'mapRevision': 0}
        if known_revision == self.map_rev:
            return {'ok': True, 'hasMap': True, 'unchanged': True, 'mapRevision': self.map_rev}
        raw = bytes([0, 0, 100, 255])
        return {
            'ok': True,
            'hasMap': True,
            'mapRevision': self.map_rev,
            'mapId': 'lab',
            'frameId': 'map',
            'width': 2,
            'height': 2,
            'resolution': 0.05,
            'origin': {'x': 0.0, 'y': 0.0, 'yaw': 0.0},
            'encoding': 'zlib-i8-base64',
            'occupancyZlibBase64': base64.b64encode(zlib.compress(raw, level=1)).decode('ascii'),
        }

    def get_gate_state(self):
        if not self.gate_ok:
            return {'ok': False, 'unavailable': True}
        return {
            'ok': True,
            'profile': self.profile,
            'mode': self.mode,
            'gateEpoch': 'epoch-1',
            'modeGeneration': 1,
            'transitionState': self.transition,
            'stationary': self.stationary,
            'linearVelocityMps': 0.0,
            'angularVelocityRadps': 0.0,
            'hardwareInhibited': False,
            'faultReason': None,
        }

    def init_autonomous(self):
        self.init_calls += 1
        return {'ok': True, 'mode': 'autonomous', 'reason': None}

    def request_mode(self, mode):
        self.mode = mode
        self.transition = 'idle'
        return {'ok': True, 'accepted': True, 'transitionState': 'idle', 'reason': None}

    def send_drive(self, **kwargs):
        self.drives.append(kwargs)
        return {'ok': True, 'accepted': True, 'clampedLinearMps': kwargs['linear_mps']}

    def send_stop(self, reason):
        self.stops.append(reason)
        return {'ok': True, 'accepted': True, 'stopped': True, 'reason': None}


def _make_static_dir(tmp_path: Path) -> Path:
    sdir = tmp_path / 'static'
    sdir.mkdir()
    index = b'<!doctype html><html><body>OK</body></html>'
    app_js = b'console.log("ok");'
    (sdir / 'index.html').write_bytes(index)
    (sdir / 'app.js').write_bytes(app_js)
    manifest = {
        'schemaVersion': '1.0.0',
        'entrypoint': 'index.html',
        'files': [
            {'path': 'app.js', 'sha256': hashlib.sha256(app_js).hexdigest(), 'bytes': len(app_js)},
            {'path': 'index.html', 'sha256': hashlib.sha256(index).hexdigest(), 'bytes': len(index)},
        ],
    }
    (sdir / 'asset-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    return sdir


async def _http_call(port: int, method: str, target: str) -> tuple[int, dict[str, str], bytes]:
    reader, writer = await asyncio.open_connection('127.0.0.1', port)
    try:
        writer.write(f'{method} {target} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n'.encode('ascii'))
        await writer.drain()
        raw = await reader.read()
    finally:
        writer.close()
        await writer.wait_closed()
    head, body = raw.split(b'\r\n\r\n', 1)
    lines = head.decode('ascii').split('\r\n')
    status_code = int(lines[0].split()[1])
    headers = {}
    for line in lines[1:]:
        k, v = line.split(':', 1)
        headers[k.strip().lower()] = v.strip()
    return status_code, headers, body


def _mask_ws_frame(opcode: int, payload: bytes, *, fin: bool = True, masked: bool = True) -> bytes:
    b0 = (0x80 if fin else 0x00) | (opcode & 0x0F)
    length = len(payload)
    mask_bit = 0x80 if masked else 0x00
    out = bytearray([b0])
    if length < 126:
        out.append(mask_bit | length)
    elif length < 65536:
        out.append(mask_bit | 126)
        out.extend(struct.pack('!H', length))
    else:
        out.append(mask_bit | 127)
        out.extend(struct.pack('!Q', length))
    if masked:
        mask = b'\x12\x34\x56\x78'
        out.extend(mask)
        out.extend(bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))
    else:
        out.extend(payload)
    return bytes(out)


async def _read_server_ws_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    hdr = await asyncio.wait_for(reader.readexactly(2), timeout=2.0)
    opcode = hdr[0] & 0x0F
    length = hdr[1] & 0x7F
    if length == 126:
        length = struct.unpack('!H', await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack('!Q', await reader.readexactly(8))[0]
    payload = await asyncio.wait_for(reader.readexactly(length), timeout=2.0)
    return opcode, payload


async def _ws_connect(port: int):
    reader, writer = await asyncio.open_connection('127.0.0.1', port)
    key = base64.b64encode(os.urandom(16)).decode('ascii')
    req = (
        'GET /ws/v1/session HTTP/1.1\r\n'
        'Host: localhost\r\n'
        'Upgrade: websocket\r\n'
        'Connection: Upgrade\r\n'
        f'Sec-WebSocket-Key: {key}\r\n'
        'Sec-WebSocket-Version: 13\r\n\r\n'
    )
    writer.write(req.encode('ascii'))
    await writer.drain()
    head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), timeout=2.0)
    assert b'101 Switching Protocols' in head
    return reader, writer


def test_cli_validation_startup_urls_and_exit_codes(tmp_path):
    sdir = _make_static_dir(tmp_path)
    assert validate_static_dir(sdir) == sdir
    rt = tmp_path / 'rt'
    rt.mkdir(mode=0o700)

    # Exact C-RUN-01 banner lines
    lines_all = format_startup_urls('0.0.0.0', 8080, lan_ips=['192.168.1.50'])
    assert lines_all == [
        'AMR Web Control UI (local): http://localhost:8080/',
        'AMR Web Control UI (LAN):   http://192.168.1.50:8080/',
    ]
    lines_local = format_startup_urls('127.0.0.1', 8080, lan_ips=['192.168.1.50'])
    assert lines_local == ['AMR Web Control UI (local): http://localhost:8080/']

    # Invalid port -> exit 2
    assert (
        main(
            [
                '--profile',
                'simulation',
                '--runtime-dir',
                str(rt),
                '--static-dir',
                str(sdir),
                '--port',
                '99999',
            ]
        )
        == EXIT_INVALID_CONFIG
    )
    # Missing static manifest -> exit 2
    bad_static = tmp_path / 'bad_static'
    bad_static.mkdir()
    assert (
        main(
            [
                '--profile',
                'simulation',
                '--runtime-dir',
                str(rt),
                '--static-dir',
                str(bad_static),
            ]
        )
        == EXIT_INVALID_CONFIG
    )
    assert EXIT_BIND_ERROR == 3


def test_http_static_csp_health_snapshot_and_path_traversal(tmp_path):
    async def _run():
        sdir = _make_static_dir(tmp_path)
        ipc = FakeIpc()
        srv = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc,
        )
        await srv.start()
        try:
            port = srv.bound_port
            code, hdrs, body = await _http_call(port, 'GET', '/')
            assert code == 200
            assert hdrs['content-security-policy'] == "default-src 'self'"
            assert hdrs['x-content-type-options'] == 'nosniff'
            assert b'OK' in body

            # Path traversal rejected
            c404, _, _ = await _http_call(port, 'GET', '/../../etc/passwd')
            assert c404 == 404

            # Non-GET rejected with 405
            c405, _, _ = await _http_call(port, 'POST', '/api/v1/health')
            assert c405 == 405

            # Health OK and snapshot 200
            ch, hh, bh = await _http_call(port, 'GET', '/api/v1/health')
            assert ch == 200 and hh['cache-control'] == 'no-store'
            health = json.loads(bh)
            assert health['status'] == 'ok' and health['apiVersion'] == '1.0.0'

            cs, hs, bs = await _http_call(port, 'GET', '/api/v1/snapshot')
            assert cs == 200 and hs['cache-control'] == 'no-store'
            snap = json.loads(bs)
            assert snap['ownershipState'] == 'no_controller'

            # Backend down -> health degraded, snapshot 503
            ipc.mapping_ok = False
            ipc.gate_ok = False
            await srv.poll_once()
            ch2, _, bh2 = await _http_call(port, 'GET', '/api/v1/health')
            assert ch2 == 200 and json.loads(bh2)['status'] == 'degraded'
            cs2, _, bs2 = await _http_call(port, 'GET', '/api/v1/snapshot')
            assert cs2 == 503 and json.loads(bs2)['code'] == 'BACKEND_UNAVAILABLE'
        finally:
            await srv.stop()

    asyncio.run(_run())


def test_websocket_rfc6455_control_drive_6_clients_and_invalid_payload(tmp_path):
    async def _run():
        sdir = _make_static_dir(tmp_path)
        ipc = FakeIpc()
        srv = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc,
        )
        await srv.start()
        conns = []
        try:
            port = srv.bound_port
            # Connect 6 tabs (1 controller + 5 read-only viewers)
            for _ in range(6):
                r, w = await _ws_connect(port)
                conns.append((r, w))
                op1, p1 = await _read_server_ws_frame(r)
                assert op1 == 0x1 and json.loads(p1)['type'] == 'welcome'
                op2, p2 = await _read_server_ws_frame(r)
                assert op2 == 0x1 and json.loads(p2)['type'] == 'status'
                op3, p3 = await _read_server_ws_frame(r)
                assert op3 == 0x1 and json.loads(p3)['type'] == 'map'

            r0, w0 = conns[0]

            # PING -> PONG
            w0.write(_mask_ws_frame(0x9, b'hi'))
            await w0.drain()
            while True:
                op, pl = await _read_server_ws_frame(r0)
                if op == 0xA:
                    assert pl == b'hi'
                    break

            # Fragmented take_control message
            msg = json.dumps({'type': 'take_control', 'requestId': 'req-1'}).encode('utf-8')
            w0.write(_mask_ws_frame(0x1, msg[:10], fin=False))
            w0.write(_mask_ws_frame(0x0, msg[10:], fin=True))
            await w0.drain()
            epoch = 0
            while True:
                op, pl = await _read_server_ws_frame(r0)
                if op == 0x1:
                    frame = json.loads(pl)
                    if frame['type'] == 'command_result' and frame['requestId'] == 'req-1':
                        assert frame['accepted'] is True
                        epoch = frame['controlEpoch']
                        break

            # Stop mapping -> switch_mode(manual) -> drive_hold -> drive_stop
            for payload in (
                {'type': 'stop_mapping', 'requestId': 'req-2', 'controlEpoch': epoch},
                {'type': 'switch_mode', 'requestId': 'req-3', 'controlEpoch': epoch, 'targetMode': 'manual'},
            ):
                w0.write(_mask_ws_frame(0x1, json.dumps(payload).encode('utf-8')))
                await w0.drain()
                while True:
                    op, pl = await _read_server_ws_frame(r0)
                    if op == 0x1:
                        frame = json.loads(pl)
                        if frame['type'] == 'command_result' and frame['requestId'] == payload['requestId']:
                            assert frame['accepted'] is True
                            break

            w0.write(
                _mask_ws_frame(
                    0x1,
                    json.dumps(
                        {
                            'type': 'drive_hold',
                            'controlEpoch': epoch,
                            'seq': 1,
                            'linearMps': 0.075,
                            'angularRadps': 0.0,
                        }
                    ).encode('utf-8'),
                )
            )
            w0.write(
                _mask_ws_frame(
                    0x1,
                    json.dumps(
                        {
                            'type': 'drive_stop',
                            'controlEpoch': epoch,
                            'seq': 2,
                            'reason': 'release',
                        }
                    ).encode('utf-8'),
                )
            )
            # Binary frame rejected cleanly with INVALID_PAYLOAD
            w0.write(_mask_ws_frame(0x2, b'\x01\x02'))
            await w0.drain()

            while True:
                op, pl = await _read_server_ws_frame(r0)
                if op == 0x1:
                    frame = json.loads(pl)
                    if frame['type'] == 'command_result' and frame['code'] == 'INVALID_PAYLOAD':
                        break

            assert len(ipc.drives) == 1
            assert 'release' in ipc.stops

            # Oversized (> 64 KiB) frame on viewer tab 1 returns INVALID_PAYLOAD without disconnecting tab 0
            r1, w1 = conns[1]
            w1.write(_mask_ws_frame(0x1, b'x' * 70000))
            await w1.drain()
            while True:
                op, pl = await _read_server_ws_frame(r1)
                if op == 0x1:
                    frame = json.loads(pl)
                    if frame['type'] == 'command_result':
                        assert frame['code'] == 'INVALID_PAYLOAD'
                        break

            # Malformed JSON, PONG, and CLOSE on viewer tab 2
            r2, w2 = conns[2]
            w2.write(_mask_ws_frame(0xA, b''))
            w2.write(_mask_ws_frame(0x1, b'{not-json'))
            await w2.drain()
            while True:
                op, pl = await _read_server_ws_frame(r2)
                if op == 0x1:
                    frame = json.loads(pl)
                    if frame['type'] == 'command_result':
                        assert frame['code'] == 'INVALID_PAYLOAD'
                        break
            w2.write(_mask_ws_frame(0x8, struct.pack('!H', 1000)))
            await w2.drain()
            while True:
                op, _ = await _read_server_ws_frame(r2)
                if op == 0x8:
                    break

            # Unmasked frame on viewer tab 3 triggers 1002 protocol close
            r3, w3 = conns[3]
            w3.write(_mask_ws_frame(0x1, b'{}', masked=False))
            await w3.drain()
            while True:
                op, pl = await _read_server_ws_frame(r3)
                if op == 0x8:
                    assert struct.unpack('!H', pl[:2])[0] == 1002
                    break
        finally:
            for _, w in conns:
                w.close()
            await srv.stop()

    asyncio.run(_run())


def test_async_mode_switch_polling_resume_errors_and_bind_exit_code(tmp_path):
    import socket as sock_mod

    sdir = _make_static_dir(tmp_path)
    rt = tmp_path / 'rt_bind'
    rt.mkdir(mode=0o700)
    assert validate_host('localhost') == '127.0.0.1'
    assert isinstance(detect_lan_ipv4_addresses(), list)
    assert len(encode_ws_frame(0x1, b'a' * 200)) == 204
    assert len(encode_ws_frame(0x1, b'a' * 70000)) == 70010

    # Queue eviction on slow viewer
    sess = BrowserClientSession('s1', '127.0.0.1:1', '1.0.0', 0, None)  # type: ignore[arg-type]
    for _ in range(40):
        assert sess.enqueue(b'x', is_controller=False) is True
    assert sess.enqueue(b'y', is_controller=True) is False

    # Occupied port -> main() returns EXIT_BIND_ERROR (3)
    with sock_mod.socket(sock_mod.AF_INET, sock_mod.SOCK_STREAM) as blocker:
        blocker.bind(('127.0.0.1', 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        rc = main(
            [
                '--host',
                '127.0.0.1',
                '--port',
                str(busy_port),
                '--profile',
                'simulation',
                '--runtime-dir',
                str(rt),
                '--static-dir',
                str(sdir),
            ]
        )
        assert rc == EXIT_BIND_ERROR

    async def _run_async():
        class TransitionIpc(FakeIpc):
            def __init__(self):
                super().__init__()
                self.polls = 0
                self.fail_resume = True

            def request_mode(self, mode):
                self.polls = 0
                self.transition = 'transitioning'
                return {'ok': True, 'accepted': True, 'transitionState': 'transitioning', 'reason': None}

            def get_gate_state(self):
                self.polls += 1
                if self.polls >= 2 and self.transition == 'transitioning':
                    self.mode = 'manual'
                    self.transition = 'idle'
                return super().get_gate_state()

            def resume_mapping(self):
                if self.fail_resume:
                    return {'ok': False, 'reason': 'saving checkpoint'}
                return super().resume_mapping()

        ipc = TransitionIpc()
        ipc.phase = 'paused'
        ipc.can_resume = True
        srv = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc,
            startup_mode='autonomous',
        )
        await srv.start()
        try:
            port = srv.bound_port
            # Malformed HTTP request line -> 400
            r_bad, w_bad = await asyncio.open_connection('127.0.0.1', port)
            w_bad.write(b'BADLINE\r\n\r\n')
            await w_bad.drain()
            raw = await r_bad.read()
            w_bad.close()
            assert b'400 Bad Request' in raw

            # Missing Sec-WebSocket-Key -> 400
            r_ws, w_ws = await asyncio.open_connection('127.0.0.1', port)
            w_ws.write(b'GET /ws/v1/session HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n\r\n')
            await w_ws.drain()
            raw_ws = await r_ws.read()
            w_ws.close()
            assert b'400 Bad Request' in raw_ws

            # Async transitioning switch_mode + resume_mapping error code mapping
            r, w = await _ws_connect(port)
            try:
                for _ in range(3):
                    await _read_server_ws_frame(r)
                w.write(_mask_ws_frame(0x1, json.dumps({'type': 'take_control', 'requestId': 't1'}).encode('utf-8')))
                await w.drain()
                epoch = 0
                while True:
                    op, pl = await _read_server_ws_frame(r)
                    if op == 0x1:
                        f = json.loads(pl)
                        if f['type'] == 'command_result' and f['requestId'] == 't1':
                            epoch = f['controlEpoch']
                            break

                # Resume fails with 'saving' -> MAPPING_SAVING
                w.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'resume_mapping',
                                'requestId': 'res1',
                                'controlEpoch': epoch,
                            }
                        ).encode('utf-8'),
                    )
                )
                await w.drain()
                while True:
                    op, pl = await _read_server_ws_frame(r)
                    if op == 0x1:
                        f = json.loads(pl)
                        if f['type'] == 'command_result' and f['requestId'] == 'res1':
                            assert f['accepted'] is False and f['code'] == 'MAPPING_SAVING'
                            break

                # Switch to manual polls transitioning -> idle asynchronously
                w.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'sw1',
                                'controlEpoch': epoch,
                                'targetMode': 'manual',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w.drain()
                while True:
                    op, pl = await _read_server_ws_frame(r)
                    if op == 0x1:
                        f = json.loads(pl)
                        if f['type'] == 'command_result' and f['requestId'] == 'sw1':
                            assert f['accepted'] is True
                            break

                # Map revision advance broadcasts new map, then map unavailable clears map
                ipc.map_rev = 2
                await srv.poll_once()
                while True:
                    op, pl = await _read_server_ws_frame(r)
                    if op == 0x1:
                        f = json.loads(pl)
                        if f['type'] == 'map' and f['data']['mapRevision'] == 2:
                            break

                # Switch to auto fails cleanly when gate transitions to faulted
                ipc.request_mode = lambda m: {'ok': True, 'accepted': True, 'transitionState': 'transitioning'}
                ipc.get_gate_state = lambda: {
                    'ok': True,
                    'profile': 'simulation',
                    'mode': 'manual',
                    'gateEpoch': 'e1',
                    'modeGeneration': 2,
                    'transitionState': 'faulted',
                    'stationary': True,
                    'linearVelocityMps': 0.0,
                    'angularVelocityRadps': 0.0,
                    'hardwareInhibited': True,
                    'faultReason': 'fault',
                }
                w.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'sw2',
                                'controlEpoch': epoch,
                                'targetMode': 'autonomous',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w.drain()
                while True:
                    op, pl = await _read_server_ws_frame(r)
                    if op == 0x1:
                        f = json.loads(pl)
                        if f['type'] == 'command_result' and f['requestId'] == 'sw2':
                            assert f['accepted'] is False and f['code'] == 'HARDWARE_INHIBITED'
                            break
            finally:
                w.close()
        finally:
            await srv.stop()

    asyncio.run(_run_async())


def test_gateway_end_to_end_against_live_u1_mapping_sockets(tmp_path):
    """Real AF_UNIX integration test: U2 WebControlGateway talking to live U1 LaptopMappingService."""
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.laptop_mapping_node import LaptopMappingService
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.web_control.ipc_clients import LocalUnixIpcClients

    sdir = _make_static_dir(tmp_path)
    rt = tmp_path / 'live_rt'
    rt.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()
    backend = SlamToolboxBackendAdapter(width=20, height=20, resolution=0.1)

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=rt,
        map_root=tmp_path / 'live_maps',
        clock=lambda: fixture.now_ns,
        backend=backend,
    ) as svc:
        svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'Live'})
        map_id = svc.status_snapshot()['mapId']
        backend.apply_observation(
            map_id=map_id,
            pose=PoseEstimate('map', 0.5, 0.5, 0.0, True, fixture.now_ns),
            free_cells=[(1, 1)],
            occupied_cells=[(2, 2)],
            observed_at_ns=fixture.now_ns,
        )
        svc.step_once()

        ipc = LocalUnixIpcClients(rt, profile='simulation')

        async def _run_e2e():
            srv = WebControlGatewayServer(
                host='127.0.0.1',
                port=0,
                profile='simulation',
                static_dir=sdir,
                ipc=ipc,
            )
            pump_stop = False

            async def _pump():
                while not pump_stop:
                    svc.poll_operator()
                    await asyncio.sleep(0.005)

            pumper = asyncio.create_task(_pump())
            await srv.start()
            try:
                cs, _, bs = await _http_call(srv.bound_port, 'GET', '/api/v1/snapshot')
                assert cs == 200
                snap = json.loads(bs)
                assert snap['mapClassification'] == 'discovering'
                assert srv.projector.current_map is not None
                assert srv.projector.current_map.width == 20
            finally:
                await srv.stop()
                pump_stop = True
                await pumper

        asyncio.run(_run_e2e())


def test_server_review_fixes_map_clear_ws_lifecycle_ipc_errors_and_413(tmp_path, monkeypatch):
    import amr_bringup.web_control.server as srv_mod
    from amr_bringup.web_control.coordinator import AuditLogger

    sdir = _make_static_dir(tmp_path)
    events = []
    ipc = FakeIpc()
    # Start in autonomous idle so startup_mode='autonomous' skips init_autonomous
    ipc.mode = 'autonomous'

    async def _run_fixes():
        srv = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc,
            startup_mode='autonomous',
            audit=AuditLogger('simulation', sink=events.append),
        )
        await srv.start()
        try:
            # 1) HTTP > 64 KiB header returns 413 JSON INVALID_PAYLOAD
            reader, writer = await asyncio.open_connection('127.0.0.1', srv.bound_port)
            try:
                huge_hdr = 'X-Big: ' + ('a' * 70000) + '\r\n'
                writer.write(f'GET /api/v1/health HTTP/1.1\r\nHost: 127.0.0.1\r\n{huge_hdr}\r\n'.encode('ascii'))
                await writer.drain()
                raw = await asyncio.wait_for(reader.read(), timeout=2.0)
                assert b'413 Payload Too Large' in raw
                assert b'INVALID_PAYLOAD' in raw
            finally:
                writer.close()

            # 2) Two WS clients: verify single snapshotSeq per broadcast, control_demoted, map clear
            r1, w1 = await _ws_connect(srv.bound_port)
            r2, w2 = await _ws_connect(srv.bound_port)
            try:
                for rr in (r1, r2):
                    for _ in range(3):
                        await _read_server_ws_frame(rr)

                # Tab 1 takes control
                w1.write(_mask_ws_frame(0x1, json.dumps({'type': 'take_control', 'requestId': 'c1'}).encode('utf-8')))
                await w1.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r1)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'c1':
                        assert f['controlEpoch'] >= 1
                        break

                # Broadcast status increments snapshotSeq ONCE for both tabs
                srv._broadcast_status()
                seq_seen = {}
                for tag, rr in (('t1', r1), ('t2', r2)):
                    while True:
                        _, pl = await _read_server_ws_frame(rr)
                        f = json.loads(pl)
                        if f['type'] == 'status':
                            seq_seen[tag] = (f['data']['snapshotSeq'], f['data']['ownershipState'])
                            break
                assert seq_seen['t1'][0] == seq_seen['t2'][0]
                assert seq_seen['t1'][1] == 'controlling'
                assert seq_seen['t2'][1] == 'controlled_elsewhere'

                # Transition to No Map Loaded broadcasts empty_map_wire
                ipc.mapping_ok = False
                await srv.poll_once()
                got_clear = False
                for _ in range(6):
                    _, pl = await _read_server_ws_frame(r1)
                    f = json.loads(pl)
                    if f['type'] == 'map' and f['data']['mapClassification'] == 'none':
                        assert f['data']['width'] == 0 and f['data']['occupancyRleBase64'] == ''
                        got_clear = True
                        break
                assert got_clear

                # Tab 2 takes over -> Tab 1 receives control_demoted
                w2.write(_mask_ws_frame(0x1, json.dumps({'type': 'take_control', 'requestId': 'c2'}).encode('utf-8')))
                await w2.drain()
                ep2 = 0
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'c2':
                        ep2 = f['controlEpoch']
                        break
                demoted = False
                for _ in range(6):
                    _, pl = await _read_server_ws_frame(r1)
                    f = json.loads(pl)
                    if f['type'] == 'control_demoted':
                        demoted = True
                        break
                assert demoted

                # Drive IPC rejection clears lease & sends command_result; stop IPC error audits ERROR
                ipc.mode = 'manual'
                await srv.poll_once()
                orig_drive = ipc.send_drive
                orig_stop = ipc.send_stop
                ipc.send_drive = lambda **kw: {'ok': True, 'accepted': False, 'reason': 'inhibited'}
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'drive_hold',
                                'controlEpoch': ep2,
                                'seq': 1,
                                'linearMps': 0.05,
                                'angularRadps': 0.0,
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['action'] == 'drive_hold':
                        assert f['accepted'] is False and f['code'] == 'HARDWARE_INHIBITED'
                        break
                ipc.send_stop = lambda reason: {'ok': False, 'unavailable': True, 'reason': 'sock down'}
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'drive_stop',
                                'controlEpoch': ep2,
                                'seq': 2,
                                'reason': 'stop_button',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                await asyncio.sleep(0.05)
                assert any('stop_ipc_failed' in e for e in events)
                ipc.send_drive = orig_drive
                ipc.send_stop = orig_stop

                # Mapping error mapping: 'pending save unresolved' -> MAPPING_SAVING, 'fresh' -> HARDWARE_INHIBITED
                ipc.mode = 'autonomous'
                ipc.mapping_ok = True
                ipc.phase = 'paused'
                ipc.can_resume = True
                await srv.poll_once()
                ipc.resume_mapping = lambda: {'ok': False, 'reason': 'pending save unresolved'}
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'resume_mapping',
                                'requestId': 'r_save',
                                'controlEpoch': ep2,
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'r_save':
                        assert f['code'] == 'MAPPING_SAVING'
                        break

                ipc.resume_mapping = lambda: {'ok': False, 'reason': 'required inputs not fresh'}
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'resume_mapping',
                                'requestId': 'r_fresh',
                                'controlEpoch': ep2,
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'r_fresh':
                        assert f['code'] == 'HARDWARE_INHIBITED'
                        break

                # Aborted mode switch (idle with mode != target) fails immediately
                ipc.mode = 'manual'
                ipc.request_mode = lambda m: {'ok': True, 'accepted': True, 'transitionState': 'transitioning'}
                ipc.get_gate_state = lambda: {
                    'ok': True,
                    'profile': 'simulation',
                    'mode': 'manual',
                    'gateEpoch': 'e1',
                    'modeGeneration': 2,
                    'transitionState': 'idle',
                    'stationary': True,
                    'linearVelocityMps': 0.0,
                    'angularVelocityRadps': 0.0,
                    'hardwareInhibited': False,
                    'faultReason': None,
                }
                await srv.poll_once()
                await srv.poll_once()
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'sw_abort',
                                'controlEpoch': ep2,
                                'targetMode': 'autonomous',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'sw_abort':
                        assert f['accepted'] is False and f['code'] == 'HARDWARE_INHIBITED'
                        break
                assert srv.coordinator.in_flight_mode_target is None

                # Mode switch timeout fails cleanly with BACKEND_UNAVAILABLE
                monkeypatch.setattr(srv_mod, 'MODE_SWITCH_TIMEOUT_S', 0.06)
                monkeypatch.setattr(srv_mod, 'MODE_POLL_INTERVAL_S', 0.02)
                ipc.get_gate_state = lambda: {
                    'ok': True,
                    'profile': 'simulation',
                    'mode': 'manual',
                    'gateEpoch': 'e1',
                    'modeGeneration': 2,
                    'transitionState': 'transitioning',
                    'stationary': True,
                    'linearVelocityMps': 0.0,
                    'angularVelocityRadps': 0.0,
                    'hardwareInhibited': False,
                    'faultReason': None,
                }
                w2.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'sw_to',
                                'controlEpoch': ep2,
                                'targetMode': 'autonomous',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w2.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r2)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'sw_to':
                        assert f['accepted'] is False and f['code'] == 'BACKEND_UNAVAILABLE'
                        break
                assert srv.coordinator.in_flight_mode_target is None

                # Fill client outbound queue to max and disconnect cleanly (no deadlock!)
                sess1 = next(iter(srv._clients.values()))
                while not sess1.queue.full():
                    sess1.queue.put_nowait(b'x')
                w1.write(b'\x81\x85\x00')  # Truncated mid-frame mask key + EOF
                await w1.drain()
                w1.close()
                await asyncio.sleep(0.05)
            finally:
                w1.close()
                w2.close()
        finally:
            await srv.stop()

    asyncio.run(_run_fixes())


def test_server_startup_manual_retry_loops_and_serve_forever(tmp_path, monkeypatch):
    import amr_bringup.web_control.server as srv_mod

    sdir = _make_static_dir(tmp_path)
    ipc = FakeIpc()
    attempts = {'n': 0}

    def _flaky_mode(target):
        attempts['n'] += 1
        if attempts['n'] == 1:
            return {'ok': True, 'accepted': False, 'reason': 'warming up'}
        ipc.mode = target
        return {'ok': True, 'accepted': True, 'transitionState': 'idle'}

    ipc.request_mode = _flaky_mode
    monkeypatch.setattr(srv_mod, 'TICK_INTERVAL_S', 0.01)
    monkeypatch.setattr(srv_mod, 'STATUS_POLL_INTERVAL_S', 0.01)

    async def _run_manual_and_loops():
        srv = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc,
            startup_mode='manual',
        )
        await srv.start()
        try:
            # First poll failed -> _startup_mode_applied False; second poll succeeds
            assert attempts['n'] >= 1
            await asyncio.sleep(0.05)
            assert srv._startup_mode_applied is True
            assert srv._gate_state['mode'] == 'manual'
        finally:
            await srv.stop()

        # Exercise _serve_forever with immediate stop signal
        srv2 = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=FakeIpc(),
        )
        loop = asyncio.get_running_loop()
        orig_add = loop.add_signal_handler
        callbacks = []

        def _capture_sig(sig, cb, *a):
            callbacks.append(cb)
            orig_add(sig, cb, *a)

        monkeypatch.setattr(loop, 'add_signal_handler', _capture_sig)
        task = asyncio.create_task(srv_mod._serve_forever(srv2, '127.0.0.1'))
        await asyncio.sleep(0.03)
        assert callbacks
        callbacks[0]()
        await asyncio.wait_for(task, timeout=2.0)

        # Cover BrowserClientSession full-queue eviction (viewer evicts oldest; controller rejects when full)
        s = srv_mod.BrowserClientSession(
            client_session_id='sid',
            remote_address='127.0.0.1',
            protocol_version=1,
            connected_at_ns=0,
            writer=object(),
            queue=asyncio.Queue(maxsize=1),
        )
        assert s.enqueue(b'a', is_controller=False) is True
        assert s.enqueue(b'b', is_controller=False) is True
        assert s.enqueue(b'c', is_controller=True) is False
        assert s.queue.get_nowait() == b'b'

        # Cover immediate request_mode rejection and mid-transition gate disconnect
        ipc3 = FakeIpc()
        ipc3.mode = 'manual'
        srv3 = WebControlGatewayServer(
            host='127.0.0.1',
            port=0,
            profile='simulation',
            static_dir=sdir,
            ipc=ipc3,
            startup_mode='manual',
        )
        await srv3.start()
        try:
            r3, w3 = await _ws_connect(srv3.bound_port)
            try:
                for _ in range(3):
                    await _read_server_ws_frame(r3)
                w3.write(_mask_ws_frame(0x1, json.dumps({'type': 'take_control', 'requestId': 'k1'}).encode('utf-8')))
                await w3.drain()
                ep3 = 0
                while True:
                    _, pl = await _read_server_ws_frame(r3)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'k1':
                        ep3 = f['controlEpoch']
                        break
                ipc3.request_mode = lambda m: {'ok': False, 'unavailable': True}
                w3.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'k2',
                                'controlEpoch': ep3,
                                'targetMode': 'autonomous',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w3.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r3)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'k2':
                        assert f['code'] == 'BACKEND_UNAVAILABLE'
                        break
                ipc3.request_mode = lambda m: {'ok': True, 'accepted': True, 'transitionState': 'transitioning'}
                ipc3.get_gate_state = lambda: {'ok': False, 'unavailable': True}
                w3.write(
                    _mask_ws_frame(
                        0x1,
                        json.dumps(
                            {
                                'type': 'switch_mode',
                                'requestId': 'k3',
                                'controlEpoch': ep3,
                                'targetMode': 'autonomous',
                            }
                        ).encode('utf-8'),
                    )
                )
                await w3.drain()
                while True:
                    _, pl = await _read_server_ws_frame(r3)
                    f = json.loads(pl)
                    if f['type'] == 'command_result' and f['requestId'] == 'k3':
                        assert f['code'] == 'BACKEND_UNAVAILABLE'
                        break
            finally:
                w3.close()
        finally:
            await srv3.stop()

    asyncio.run(_run_manual_and_loops())
    assert main(['--help']) == 0
