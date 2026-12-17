"""TDD tests for U2 local AF_UNIX IPC adapters (`C-IPC-01`, `C-IPC-02`)."""

import json
import socket
import struct
import threading

import pytest

from amr_bringup.web_control.ipc_clients import (
    LocalUnixIpcClients,
    seqpacket_request,
    stream_map_request,
    validate_runtime_dir,
)


def _serve_once_seqpacket(sock_path, handler):
    sock_path.unlink(missing_ok=True)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    srv.bind(str(sock_path))
    srv.listen(4)
    srv.settimeout(2.0)

    def _run():
        try:
            conn, _ = srv.accept()
            with conn:
                req = json.loads(conn.recv(16384).decode('utf-8'))
                resp = handler(req)
                conn.sendall(json.dumps(resp).encode('utf-8'))
        finally:
            srv.close()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return thread


def _serve_once_stream(sock_path, handler):
    sock_path.unlink(missing_ok=True)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    srv.listen(4)
    srv.settimeout(2.0)

    def _run():
        try:
            conn, _ = srv.accept()
            with conn:
                hdr = conn.recv(4)
                length = struct.unpack('!I', hdr)[0]
                body = conn.recv(length)
                req = json.loads(body.decode('utf-8'))
                resp = handler(req)
                raw = json.dumps(resp).encode('utf-8')
                conn.sendall(struct.pack('!I', len(raw)) + raw)
        finally:
            srv.close()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return thread


def test_validate_runtime_dir_enforces_0700_owner_non_symlink(tmp_path):
    good = tmp_path / 'rt_ok'
    good.mkdir(mode=0o700)
    assert validate_runtime_dir(good) == good

    loose = tmp_path / 'rt_loose'
    loose.mkdir(mode=0o755)
    loose.chmod(0o755)
    with pytest.raises(ValueError, match='0700'):
        validate_runtime_dir(loose)

    link = tmp_path / 'rt_link'
    link.symlink_to(good)
    with pytest.raises(ValueError, match='symlink'):
        validate_runtime_dir(link)

    with pytest.raises(ValueError, match='exist'):
        validate_runtime_dir(tmp_path / 'missing')


def test_ipc_clients_simulation_and_physical_sockets_and_c_ipc_02_protocol(tmp_path):
    rt = tmp_path / 'rt'
    rt.mkdir(mode=0o700)
    clients = LocalUnixIpcClients(rt, profile='simulation')

    t1 = _serve_once_seqpacket(rt / 'laptop_status.sock', lambda r: {'ok': True, 'op': r['op'], 'phase': 'running'})
    assert clients.get_mapping_status()['phase'] == 'running'
    t1.join(timeout=2.0)

    t2 = _serve_once_seqpacket(rt / 'laptop_operator.sock', lambda r: {'ok': True, 'phase': 'saving', 'op': r['op']})
    assert clients.pause_mapping()['op'] == 'pause'
    t2.join(timeout=2.0)

    t3 = _serve_once_seqpacket(rt / 'laptop_operator.sock', lambda r: {'ok': True, 'phase': 'running', 'op': r['op']})
    assert clients.resume_mapping()['op'] == 'resume'
    t3.join(timeout=2.0)

    t4 = _serve_once_stream(
        rt / 'laptop_map.sock',
        lambda r: {'ok': True, 'hasMap': True, 'unchanged': True, 'mapRevision': r['knownRevision']},
    )
    assert clients.get_map_snapshot(known_revision=7)['unchanged'] is True
    t4.join(timeout=2.0)

    seen_mode = {}
    t5 = _serve_once_seqpacket(
        rt / 'operator.sock',
        lambda r: seen_mode.update(r) or {'ok': True, 'accepted': True, 'transitionState': 'transitioning'},
    )
    resp = clients.request_mode('manual')
    t5.join(timeout=2.0)
    assert resp['accepted'] is True
    assert seen_mode == {'op': 'mode', 'mode': 'manual', 'protocol': 'c-ipc-02'}

    seen_drive = {}
    t6 = _serve_once_seqpacket(
        rt / 'operator.sock',
        lambda r: seen_drive.update(r) or {'ok': True, 'accepted': True},
    )
    assert (
        clients.send_drive(
            seq=5,
            linear_mps=0.1,
            angular_radps=0.0,
            lease_duration_ms=280,
            gate_epoch='epoch-uuid',
            mode_generation=2,
        )['accepted']
        is True
    )
    t6.join(timeout=2.0)
    assert seen_drive['gateEpoch'] == 'epoch-uuid'
    assert seen_drive['modeGeneration'] == 2

    t7 = _serve_once_seqpacket(rt / 'operator.sock', lambda r: {'ok': True, 'stopped': True, 'reason': r['reason']})
    assert clients.send_stop('release')['stopped'] is True
    t7.join(timeout=2.0)

    # Physical profile targets physical_operator.sock
    phys = LocalUnixIpcClients(rt, profile='physical')
    t8 = _serve_once_seqpacket(rt / 'physical_operator.sock', lambda r: {'ok': True, 'profile': 'physical'})
    assert phys.get_gate_state()['profile'] == 'physical'
    t8.join(timeout=2.0)

    t9 = _serve_once_seqpacket(rt / 'physical_operator.sock', lambda r: {'ok': True, 'mode': 'autonomous'})
    assert phys.init_autonomous()['mode'] == 'autonomous'
    t9.join(timeout=2.0)


def test_ipc_clients_degrade_gracefully_on_missing_or_corrupt_sockets(tmp_path):
    rt = tmp_path / 'rt_err'
    rt.mkdir(mode=0o700)
    with pytest.raises(ValueError, match='profile'):
        LocalUnixIpcClients(rt, profile='invalid')

    res_seq = seqpacket_request(rt / 'absent.sock', {'op': 'state'}, timeout_s=0.1)
    assert res_seq['ok'] is False and res_seq['unavailable'] is True

    res_stream = stream_map_request(rt / 'absent_map.sock', {'op': 'map_snapshot'}, timeout_s=0.1)
    assert res_stream['ok'] is False and res_stream['unavailable'] is True

    # Oversized stream header rejected safely
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock_path = rt / 'bad_map.sock'
    srv.bind(str(sock_path))
    srv.listen(2)

    def _bad():
        conn, _ = srv.accept()
        with conn:
            conn.recv(1024)
            conn.sendall(struct.pack('!I', 99_000_000))
        srv.close()

    t = threading.Thread(target=_bad, daemon=True)
    t.start()
    bad_res = stream_map_request(sock_path, {'op': 'map_snapshot'}, timeout_s=0.5, max_bytes=1024)
    t.join(timeout=2.0)
    assert bad_res['ok'] is False and bad_res['unavailable'] is True
