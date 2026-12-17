from pathlib import Path

import pytest

from amr_bringup.physical_link import (
    HEADER,
    TAG_SIZE,
    ClientHandshake,
    Frame,
    Kind,
    ProtocolError,
    decode,
    encode,
)

KEY = bytes(range(32))
EPOCH = bytes(range(16))
GOLDEN = Path(__file__).resolve().parents[4] / 'firmware/esp32_robot_controller/host/wire_vector.txt'


def test_shared_stop_wire_vector():
    actual = encode(Kind.STOP, EPOCH, 42, bytes(range(16, 48)), KEY)
    assert actual == bytes.fromhex(GOLDEN.read_text())
    assert decode(actual, KEY) == Frame(Kind.STOP, EPOCH, 42, bytes(range(16, 48)))


@pytest.mark.parametrize(
    'transform',
    [
        lambda wire: wire[:-1],
        lambda wire: wire + bytes(1200),
        lambda wire: b'\x20' + wire[1:],
        lambda wire: wire[:2] + b'\x00\x00' + wire[4:],
    ],
)
def test_rejects_invalid_frame_shape(transform):
    wire = encode(Kind.STOP, EPOCH, 42, bytes(32), KEY)
    with pytest.raises(ProtocolError):
        decode(transform(wire), KEY)


def test_rejects_wrong_signing_key():
    wire = encode(Kind.STOP, EPOCH, 42, bytes(32), KEY)
    with pytest.raises(ProtocolError):
        decode(wire, bytes(32))


def test_handshake_binds_echo_new_epoch_and_key():
    nonces = iter((b'l' * 16, b'e' * 16))
    client = ClientHandshake(KEY, 'laptop', lambda count: next(nonces))
    init = decode(client.start(), KEY)
    assert init.payload == b'laptop' + bytes(10) + b'\x00\x01' + b'l' * 16
    with pytest.raises(ProtocolError):
        client.accept_challenge(
            encode(Kind.HELLO_CHALLENGE, bytes(16), 0, b'\x01' + b'c' * 16 + b'n' * 16 + b'x' * 16, KEY)
        )
    challenge = encode(Kind.HELLO_CHALLENGE, bytes(16), 0, b'\x01' + b'c' * 16 + b'n' * 16 + b'l' * 16, KEY)
    confirm, session = client.accept_challenge(challenge)
    assert session.connection_epoch == b'e' * 16
    assert decode(confirm, session.key).payload == b'e' * 16 + b'n' * 16
    with pytest.raises(ProtocolError):
        client.accept_challenge(challenge)


@pytest.mark.parametrize(
    ('epoch', 'sequence', 'payload', 'key'),
    [
        (b'short', 1, b'', KEY),
        (EPOCH, 1, b'', b'short'),
        (EPOCH, -1, b'', KEY),
        (EPOCH, 0x100000000, b'', KEY),
        (EPOCH, 1, bytes(201), KEY),
    ],
)
def test_sender_enforces_control_frame_identity_and_size(epoch, sequence, payload, key):
    with pytest.raises(ProtocolError, match='invalid C3 frame'):
        encode(Kind.STOP, epoch, sequence, payload, key)


def test_receiver_enforces_known_kind_and_control_size_before_decoding():
    wire = encode(Kind.OBSERVATION, EPOCH, 42, bytes(201), KEY)
    with pytest.raises(ProtocolError, match='oversized C3 control frame'):
        decode(wire[:1] + bytes([Kind.STOP]) + wire[2:], KEY)
    unknown_kind = HEADER.pack(0x10, 255, 0, EPOCH, 1) + bytes(TAG_SIZE)
    with pytest.raises(ProtocolError, match='unknown C3 message kind'):
        decode(unknown_kind, KEY)


@pytest.mark.parametrize(
    ('key', 'identity'),
    [
        (b'short', 'valid'),
        (KEY, ''),
        (KEY, 'é' * 9),
        (KEY, 'controller\x00ignored'),
    ],
)
def test_client_identity_rejects_ambiguous_wire_representation(key, identity):
    with pytest.raises(ProtocolError, match='peer configuration'):
        ClientHandshake(key, identity)


def test_unexpected_challenge_cannot_bind_controller_epoch():
    client = ClientHandshake(KEY, 'laptop', lambda _: b'l' * 16)
    client.start()
    payload = b'\x01' + b'c' * 16 + b'n' * 16 + b'l' * 16
    for kind, epoch, sequence, challenge, message in (
        (Kind.STOP, bytes(16), 0, payload, 'unexpected'),
        (Kind.HELLO_CHALLENGE, EPOCH, 0, payload, 'unexpected'),
        (Kind.HELLO_CHALLENGE, bytes(16), 1, payload, 'unexpected'),
        (Kind.HELLO_CHALLENGE, bytes(16), 0, payload[:-1], 'unexpected'),
        (Kind.HELLO_CHALLENGE, bytes(16), 0, b'\x02' + payload[1:], 'does not match'),
        (Kind.HELLO_CHALLENGE, bytes(16), 0, payload[:1] + bytes(16) + payload[17:], 'does not match'),
    ):
        with pytest.raises(ProtocolError, match=message):
            client.accept_challenge(encode(kind, epoch, sequence, challenge, KEY))
