"""Authenticated C3 datagram framing and laptop-side peer handshake."""

import hmac
import secrets
import struct
from dataclasses import dataclass, field
from enum import IntEnum

MAX_PACKET = 1200
CONTROL_PACKET = 256
HEADER = struct.Struct('!BBH16sI')
TAG_SIZE = 32
VERSION = 1
ZERO_ID = bytes(16)
HELLO_INIT = struct.Struct('!16sH16s')
HELLO_CHALLENGE = struct.Struct('!B16s16s16s')
HELLO_CONFIRM = struct.Struct('!16s16s')
DRIVE_PERMISSION = struct.Struct('!16s16s')
DRIVE = struct.Struct('!16s16s16sffQ')
STOP = DRIVE_PERMISSION
ACK = struct.Struct('!I16sQ')
HEALTH = struct.Struct('!Q16sBBBBB')
OBSERVATION = struct.Struct('!BQ')


class Kind(IntEnum):
    HELLO_INIT = 1
    HELLO_CHALLENGE = 2
    HELLO_CONFIRM = 3
    OBSERVATION = 4
    HEALTH = 5
    DRIVE_PERMISSION = 6
    DRIVE = 7
    STOP = 8
    ACK = 9


class ProtocolError(ValueError):
    """A frame failed an authentication or format boundary."""


@dataclass(frozen=True)
class Frame:
    kind: Kind
    epoch: bytes
    sequence: int
    payload: bytes


def encode(kind: Kind, epoch: bytes, sequence: int, payload: bytes, key: bytes) -> bytes:
    limit = MAX_PACKET if kind == Kind.OBSERVATION else CONTROL_PACKET
    if (
        len(epoch) != 16
        or len(key) != TAG_SIZE
        or not 0 <= sequence <= 0xFFFFFFFF
        or len(payload) > limit - HEADER.size - TAG_SIZE
    ):
        raise ProtocolError('invalid C3 frame size, sequence or identity')
    # C3 1.0 packs the version and reserved-zero flags in one octet.
    body = HEADER.pack(VERSION << 4, Kind(kind), len(payload), epoch, sequence) + payload
    return body + hmac.digest(key, body, 'sha256')


def inspect(data: bytes) -> Kind:
    if not HEADER.size + TAG_SIZE <= len(data) <= MAX_PACKET:
        raise ProtocolError('invalid C3 datagram size')
    version_flags, kind_raw, length, _, _ = HEADER.unpack_from(data)
    if version_flags != VERSION << 4 or len(data) != HEADER.size + length + TAG_SIZE:
        raise ProtocolError('unsupported C3 version, flags or payload length')
    try:
        kind = Kind(kind_raw)
    except ValueError as exc:
        raise ProtocolError('unknown C3 message kind') from exc
    if kind != Kind.OBSERVATION and len(data) > CONTROL_PACKET:
        raise ProtocolError('oversized C3 control frame')
    return kind


def decode(data: bytes, key: bytes) -> Frame:
    kind = inspect(data)
    if len(key) != TAG_SIZE or not hmac.compare_digest(hmac.digest(key, data[:-TAG_SIZE], 'sha256'), data[-TAG_SIZE:]):
        raise ProtocolError('C3 frame authentication failed')
    _, _, _, epoch, sequence = HEADER.unpack_from(data)
    return Frame(kind, epoch, sequence, data[HEADER.size : -TAG_SIZE])


@dataclass(frozen=True)
class PeerSession:
    connection_epoch: bytes
    controller_epoch: bytes
    key: bytes = field(repr=False)


class ClientHandshake:
    def __init__(self, key: bytes, identity: str, random_bytes=secrets.token_bytes):
        peer = identity.encode('utf-8')
        if len(key) != TAG_SIZE or not 1 <= len(peer) <= 16 or b'\0' in peer:
            raise ProtocolError('invalid C3 peer configuration')
        self._key = key
        self._peer = peer
        self._random = random_bytes
        self._nonce = None

    def start(self) -> bytes:
        self._nonce = self._random(16)
        payload = HELLO_INIT.pack(self._peer, VERSION, self._nonce)
        return encode(Kind.HELLO_INIT, ZERO_ID, 0, payload, self._key)

    def accept_challenge(self, wire: bytes) -> tuple[bytes, PeerSession]:
        frame = decode(wire, self._key)
        if (
            self._nonce is None
            or frame.kind != Kind.HELLO_CHALLENGE
            or frame.epoch != ZERO_ID
            or frame.sequence != 0
            or len(frame.payload) != HELLO_CHALLENGE.size
        ):
            raise ProtocolError('unexpected C3 challenge')
        version, controller, controller_nonce, echo = HELLO_CHALLENGE.unpack(frame.payload)
        if version != VERSION or controller == ZERO_ID or echo != self._nonce:
            raise ProtocolError('C3 challenge does not match current hello')
        connection = self._random(16)
        key = hmac.digest(
            self._key,
            b'c3-sess-v1' + connection + controller + self._nonce + controller_nonce,
            'sha256',
        )
        self._nonce = None
        confirm = encode(Kind.HELLO_CONFIRM, connection, 0, HELLO_CONFIRM.pack(connection, controller_nonce), key)
        return confirm, PeerSession(connection, controller, key)
