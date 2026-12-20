"""Owner-only local AF_UNIX IPC adapters (`C-IPC-01`, `C-IPC-02`)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import struct

SEQPACKET_MAX_BYTES = 16384
MAP_STREAM_MAX_BYTES = 8 * 1024 * 1024

STATUS_TIMEOUT_S = 0.15
MAP_TIMEOUT_S = 0.50
OPERATOR_TIMEOUT_S = 2.00
GATE_STATE_TIMEOUT_S = 0.15
GATE_CMD_TIMEOUT_S = 0.20
GATE_MODE_TIMEOUT_S = 0.50


def validate_runtime_dir(path: str | Path) -> Path:
    """Validate that runtime_dir exists, is not a symlink, is owned by uid, and is mode 0700."""
    runtime = Path(path)
    if runtime.is_symlink():
        raise ValueError(f'runtime_dir must not be a symlink: {runtime}')
    if not runtime.exists() or not runtime.is_dir():
        raise ValueError(f'runtime_dir does not exist or is not a directory: {runtime}')
    info = runtime.stat()
    if info.st_uid != os.getuid() or (info.st_mode & 0o077) != 0:
        raise ValueError(f'runtime_dir must be owned by current user with 0700 permissions: {runtime}')
    return runtime


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        chunk = sock.recv(min(65536, size - len(buf)))
        if not chunk:
            raise ConnectionError('unexpected EOF on Unix stream socket')
        buf.extend(chunk)
    return bytes(buf)


def seqpacket_request(socket_path: Path, payload: dict, timeout_s: float) -> dict:
    """Send one JSON datagram over AF_UNIX SOCK_SEQPACKET and return parsed dict."""
    try:
        raw_req = json.dumps(payload, allow_nan=False).encode('utf-8')
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
            peer.settimeout(timeout_s)
            peer.connect(str(socket_path))
            peer.sendall(raw_req)
            raw_resp = peer.recv(SEQPACKET_MAX_BYTES)
        if not raw_resp:
            return {'ok': False, 'unavailable': True, 'error': 'empty IPC response'}
        parsed = json.loads(raw_resp.decode('utf-8'))
        if not isinstance(parsed, dict):
            return {'ok': False, 'unavailable': True, 'error': 'non-object IPC response'}
        return parsed
    except (OSError, TimeoutError, ValueError, UnicodeError) as exc:
        return {'ok': False, 'unavailable': True, 'error': str(exc)}


def stream_map_request(
    socket_path: Path,
    payload: dict,
    timeout_s: float,
    max_bytes: int = MAP_STREAM_MAX_BYTES,
) -> dict:
    """Send one uint32_be length-prefixed JSON request over AF_UNIX SOCK_STREAM."""
    try:
        raw_req = json.dumps(payload, allow_nan=False).encode('utf-8')
        frame = struct.pack('!I', len(raw_req)) + raw_req
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            peer.settimeout(timeout_s)
            peer.connect(str(socket_path))
            peer.sendall(frame)
            header = _recv_exact(peer, 4)
            length = struct.unpack('!I', header)[0]
            if length == 0 or length > max_bytes:
                return {
                    'ok': False,
                    'unavailable': True,
                    'hasMap': False,
                    'mapRevision': 0,
                    'error': f'invalid map frame length: {length}',
                }
            body = _recv_exact(peer, length)
        parsed = json.loads(body.decode('utf-8'))
        if not isinstance(parsed, dict):
            return {
                'ok': False,
                'unavailable': True,
                'hasMap': False,
                'mapRevision': 0,
                'error': 'non-object map IPC response',
            }
        return parsed
    except (OSError, TimeoutError, ValueError, UnicodeError) as exc:
        return {
            'ok': False,
            'unavailable': True,
            'hasMap': False,
            'mapRevision': 0,
            'error': str(exc),
        }


class LocalUnixIpcClients:
    """Typed client wrapper for U1 C-IPC-01 and C-IPC-02 owner-only Unix sockets."""

    def __init__(self, runtime_dir: Path, profile: str) -> None:
        if profile not in ('simulation', 'physical'):
            raise ValueError(f'unsupported profile: {profile}')
        self.runtime_dir = validate_runtime_dir(runtime_dir)
        self.profile = profile
        self.status_sock = self.runtime_dir / 'laptop_status.sock'
        self.operator_sock = self.runtime_dir / 'laptop_operator.sock'
        self.map_sock = self.runtime_dir / 'laptop_map.sock'
        gate_name = 'physical_operator.sock' if profile == 'physical' else 'operator.sock'
        self.gate_sock = self.runtime_dir / gate_name

    def get_mapping_status(self) -> dict:
        return seqpacket_request(self.status_sock, {'op': 'status'}, STATUS_TIMEOUT_S)

    def pause_mapping(self) -> dict:
        return seqpacket_request(self.operator_sock, {'op': 'pause'}, OPERATOR_TIMEOUT_S)

    def resume_mapping(self) -> dict:
        return seqpacket_request(self.operator_sock, {'op': 'resume'}, OPERATOR_TIMEOUT_S)

    def get_map_snapshot(self, known_revision: int = 0) -> dict:
        return stream_map_request(
            self.map_sock,
            {'op': 'map_snapshot', 'knownRevision': max(0, int(known_revision))},
            MAP_TIMEOUT_S,
        )

    def get_gate_state(self) -> dict:
        return seqpacket_request(self.gate_sock, {'op': 'state'}, GATE_STATE_TIMEOUT_S)

    def init_autonomous(self) -> dict:
        return seqpacket_request(self.gate_sock, {'op': 'init_autonomous'}, GATE_MODE_TIMEOUT_S)

    def request_mode(self, mode: str) -> dict:
        return seqpacket_request(
            self.gate_sock,
            {'op': 'mode', 'mode': mode, 'protocol': 'c-ipc-02'},
            GATE_MODE_TIMEOUT_S,
        )

    def send_drive(
        self,
        *,
        seq: int,
        linear_mps: float,
        angular_radps: float,
        lease_duration_ms: int,
        gate_epoch: str,
        mode_generation: int,
    ) -> dict:
        return seqpacket_request(
            self.gate_sock,
            {
                'op': 'drive',
                'seq': int(seq),
                'linearMps': float(linear_mps),
                'angularRadps': float(angular_radps),
                'leaseDurationMs': int(lease_duration_ms),
                'gateEpoch': str(gate_epoch),
                'modeGeneration': int(mode_generation),
            },
            GATE_CMD_TIMEOUT_S,
        )

    def send_stop(self, reason: str) -> dict:
        return seqpacket_request(self.gate_sock, {'op': 'stop', 'reason': str(reason)}, GATE_CMD_TIMEOUT_S)

    def clear_inhibit(self) -> dict:
        return seqpacket_request(self.gate_sock, {'op': 'clear_inhibit'}, GATE_MODE_TIMEOUT_S)
