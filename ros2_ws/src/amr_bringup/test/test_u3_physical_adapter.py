import hmac
import json
from collections import deque
from dataclasses import replace
from math import pi
from struct import Struct

from amr_bringup.physical_link import (
    ACK,
    DRIVE,
    DRIVE_PERMISSION,
    HEALTH,
    HELLO_CHALLENGE,
    HELLO_CONFIRM,
    HELLO_INIT,
    Kind,
    ZERO_ID,
    decode,
    encode,
)
from amr_bringup.physical_robot_adapter import PhysicalMotionGate, PhysicalRobotAdapter
from amr_bringup.simulation_mode_gate import ModeDriveAdmission, MotionAuthorization, ResumeRequest

KEY = bytes(range(32))
CONTROLLER = b'c' * 16


class Peer:
    def __init__(self):
        self.incoming = deque()
        self.outbound = []
        self.epoch = self.key = None
        self.last_health = 0
        self.respond = True

    def recv(self):
        return self.incoming.popleft() if self.incoming else None

    def send(self, packet):
        kind = Kind(packet[1])
        self.outbound.append(kind)
        if not self.respond:
            return
        if kind == Kind.HELLO_INIT:
            _, _, nonce = HELLO_INIT.unpack(decode(packet, KEY).payload)
            self.nonce = nonce
            self.incoming.append(
                encode(Kind.HELLO_CHALLENGE, ZERO_ID, 0, HELLO_CHALLENGE.pack(1, CONTROLLER, b'z' * 16, nonce), KEY)
            )
        elif kind == Kind.HELLO_CONFIRM:
            self.epoch = packet[4:20]
            self.key = hmac.digest(KEY, b'c3-sess-v1' + self.epoch + CONTROLLER + self.nonce + b'z' * 16, 'sha256')
            epoch, _ = HELLO_CONFIRM.unpack(decode(packet, self.key).payload)
            assert epoch == self.epoch
            self.health(1_000_000_000)
        elif kind == Kind.DRIVE_PERMISSION:
            frame = decode(packet, self.key)
            assert len(frame.payload) == DRIVE_PERMISSION.size
            self.post(Kind.ACK, frame.sequence, ACK.pack(frame.sequence, b'w' * 16, 3_050_000_000))
        elif kind == Kind.DRIVE:
            self.last_drive = DRIVE.unpack(decode(packet, self.key).payload)

    def close(self):
        self.respond = False

    def post(self, kind, sequence, payload):
        self.incoming.append(encode(kind, self.epoch, sequence, payload, self.key))

    def health(self, time):
        self.last_health += 1
        self.post(Kind.HEALTH, self.last_health, HEALTH.pack(time, CONTROLLER, 1, 1, 1, 0, 0))

    def streams(self, time, sequence=1):
        for sector in range(2):
            spec = Struct('!BQI BB 180H')
            self.post(Kind.OBSERVATION, sequence, spec.pack(1, time, sequence, sector, 2, *([1000] * 180)))
        self.post(Kind.OBSERVATION, sequence, Struct('!BQ4f').pack(2, time, 0.25, -0.25, 0.1, 0.2))
        self.post(Kind.OBSERVATION, sequence, Struct('!BQ6f').pack(3, time, 0, 0, 0.1, 0, 0, 9.8))


def start(log_path=None):
    now = [1_000_000_000]
    peer = Peer()
    nonces = iter(bytes([i]) * 16 for i in range(1, 9))
    adapter = PhysicalRobotAdapter(
        KEY, 'laptop', peer, clock=lambda: now[0], random_bytes=lambda count: next(nonces), log_path=log_path
    )
    for _ in range(3):
        adapter.poll()
    assert adapter.connected
    return now, peer, adapter


def test_epoch_binding_and_observation_units():
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    health = adapter.health()
    assert adapter.epoch == peer.epoch.hex()
    assert health['lidar'].sample.payload.angle_increment == pi / 180
    assert health['lidar'].sample.payload.ranges[359] == 1
    assert health['wheel_feedback'].sample.payload.right_position == -0.25
    assert adapter.required_fresh()


def test_incomplete_and_old_scan_not_published():
    now, peer, adapter = start()
    sector = Struct('!BQI BB 180H')
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 1, 1, 2, *([1000] * 180)))
    adapter.poll()
    assert adapter.health()['lidar'].status == 'missing'
    peer.streams(now[0], 2)
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 1, 0, 2, *([2000] * 180)))
    adapter.poll()
    assert adapter.health()['lidar'].sample.sequence == 2


def test_expired_wheel_feedback_detected_at_200_ms():
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    now[0] += 199_999_999
    assert adapter.health()['wheel_feedback'].status == 'fresh'
    now[0] += 1
    assert adapter.health()['wheel_feedback'].status == 'stale'


def test_fresh_receive_time_does_not_extend_delayed_capture():
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    now[0] += 220_000_000
    peer.health(now[0])
    peer.streams(now[0] - 210_000_000, sequence=2)
    adapter.poll()
    assert adapter.health()['imu'].status == 'invalid'


def test_out_of_order_telemetry_does_not_replace_latest_sample():
    now, peer, adapter = start()
    peer.streams(now[0], 3)
    peer.streams(now[0] - 10, 2)
    adapter.poll()
    assert adapter.health()['lidar'].sample.sequence == 3
    assert adapter.health()['imu'].sample.sequence == 3


def test_gate_reconnect_keeps_fault_and_requires_new_authorization():
    now, peer, adapter = start()
    gate = PhysicalMotionGate(adapter, clock=lambda: now[0])
    peer.streams(now[0])
    adapter.poll()
    initial = gate.snapshot()
    assert gate.acknowledge(initial.gate_epoch, initial.fault.fault_id)
    req = ResumeRequest(
        'r1',
        'session',
        initial.gate_epoch,
        initial.generation,
        initial.fault.fault_id,
        initial.fault.revision,
        'authorization',
        True,
        now[0] + 1_000_000_000,
    )
    assert gate.resume(req) == 'accepted'
    adapter.poll()
    command = ModeDriveAdmission(
        initial.gate_epoch,
        initial.generation,
        'autonomous',
        1,
        now[0] + 100_000_000,
        0.2,
        0.0,
        'session',
        'authorization',
    )
    assert gate.admit(command, 'autonomous')
    assert peer.outbound[-1] == Kind.DRIVE
    assert peer.last_drive[-1] == now[0] + 100_000_000

    now[0] += 300_000_000
    adapter.poll()
    faulted = gate.snapshot()
    assert faulted.state == 'inhibited' and faulted.pending is not None
    old_epoch = adapter.epoch
    now[0] += 250_000_000
    for _ in range(3):
        adapter.poll()
    assert adapter.connected and adapter.epoch != old_epoch
    assert not gate.acknowledge('other-epoch', faulted.fault.fault_id)
    assert not gate.admit(command, 'autonomous')
    assert gate.snapshot().state == 'inhibited'


def test_startup_retries_and_times_out_without_motion_output():
    now = [1_000_000_000]
    peer = Peer()
    peer.respond = False
    adapter = PhysicalRobotAdapter(KEY, 'laptop', peer, clock=lambda: now[0])
    adapter.poll()
    now[0] += 250_000_000
    adapter.poll()
    assert peer.outbound == [Kind.HELLO_INIT, Kind.HELLO_INIT]
    now[0] += 4_750_000_000
    adapter.poll()
    assert not adapter.connected and adapter.last_error == 'adapter-unavailable'
    assert Kind.DRIVE not in peer.outbound


def test_renewal_uses_the_controller_expiry_even_after_loss():
    now, peer, adapter = start()
    gate = PhysicalMotionGate(adapter, clock=lambda: now[0])
    peer.streams(now[0])
    adapter.poll()
    initial = gate.snapshot()
    assert gate.acknowledge(initial.gate_epoch, initial.fault.fault_id)
    request = ResumeRequest(
        'r1',
        'session',
        initial.gate_epoch,
        initial.generation,
        initial.fault.fault_id,
        initial.fault.revision,
        'authorization',
        True,
        now[0] + 10_000_000_000,
    )
    assert gate.resume(request) == 'accepted'
    adapter.poll()
    adapter.maintain_authority(2_500_000_000)
    assert peer.outbound.count(Kind.DRIVE_PERMISSION) == 1
    adapter.maintain_authority(2_550_000_000)
    assert peer.outbound.count(Kind.DRIVE_PERMISSION) == 2


def _grant(adapter, clock, peer, *, ack=True):
    peer.streams(clock[0])
    adapter.poll()
    gate = PhysicalMotionGate(adapter, clock=lambda: clock[0])
    initial = gate.snapshot()
    assert gate.acknowledge(initial.gate_epoch, initial.fault.fault_id)
    authorization = ResumeRequest(
        'r',
        'session',
        initial.gate_epoch,
        initial.generation,
        initial.fault.fault_id,
        initial.fault.revision,
        'auth',
        True,
        clock[0] + 10_000_000_000,
    )
    peer.respond = ack
    assert gate.resume(authorization) == 'accepted'
    adapter.poll()
    command = ModeDriveAdmission(
        initial.gate_epoch,
        initial.generation,
        'autonomous',
        1,
        clock[0] + 150_000_000,
        0.1,
        0.0,
        'session',
        'auth',
    )
    return gate, authorization, command


def test_permission_retries_until_fault_and_never_sends_a_drive():
    now, peer, adapter = start()
    gate, _, command = _grant(adapter, now, peer, ack=False)
    assert adapter.waiting_for_permission
    assert not gate.admit(command, 'autonomous')
    for step in range(1, 7):
        now[0] += 50_000_000
        peer.health(now[0])
        peer.streams(now[0], sequence=step + 1)
        adapter.poll()
    assert peer.outbound.count(Kind.DRIVE_PERMISSION) == 6
    assert Kind.DRIVE not in peer.outbound
    assert gate.snapshot().fault.cause == 'controller permission not acknowledged'


def test_stop_retries_then_accepts_only_its_matching_ack():
    now, peer, adapter = start()
    gate, _, command = _grant(adapter, now, peer)
    assert gate.admit(command, 'autonomous')
    gate.stop()
    assert gate.output() == (0.0, 0.0)
    stop_seq = adapter._stop.sequence
    peer.post(Kind.ACK, 10, ACK.pack(stop_seq - 1, ZERO_ID, 0))
    now[0] += 20_000_000
    adapter.poll()
    assert peer.outbound.count(Kind.STOP) == 2
    peer.post(Kind.ACK, 11, ACK.pack(stop_seq, ZERO_ID, 0))
    now[0] += 20_000_000
    adapter.poll()
    assert peer.outbound.count(Kind.STOP) == 2
    assert not gate.admit(replace(command, sequence=2), 'autonomous')


def test_discarded_packets_are_rate_limited_in_local_log(tmp_path):
    path = tmp_path / 'diagnostics.log'
    now, peer, adapter = start(log_path=path)
    try:
        peer.incoming.extend([b'bad', b'bad'])
        adapter.poll()
        now[0] += 1_000_000_000
        peer.health(now[0])
        peer.incoming.append(encode(Kind.ACK, peer.epoch, 99, b'invalid shape', peer.key))
        adapter.poll()
        records = [json.loads(line) for line in path.read_text().splitlines()]
        assert [record['cause'] for record in records] == [
            'discarded malformed C3 datagram',
            'discarded invalid C3 frame',
        ]
        assert records[-1]['controllerEpoch'] == CONTROLLER.hex()
        assert records[-1]['connectionEpoch'] == peer.epoch.hex()
        assert KEY.hex() not in path.read_text()
    finally:
        adapter.close()


def test_control_flood_has_bounded_drain_and_cannot_change_peer_epoch():
    now, peer, adapter = start()
    before = adapter.epoch
    peer.incoming.append(encode(Kind.HELLO_INIT, ZERO_ID, 0, bytes(34), KEY))
    wrong_epoch = b'w' * 16
    for sequence in range(80):
        peer.incoming.append(encode(Kind.HEALTH, wrong_epoch, sequence, bytes(29), peer.key))
    adapter.poll()
    assert len(peer.incoming) == 1
    assert adapter.epoch == before
    assert adapter.deadline() is None
    assert adapter.connected


def test_health_report_can_invalidate_recent_locally_accepted_samples():
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    assert adapter.deadline(now[0]) == now[0] + 200_000_000
    peer.post(Kind.HEALTH, 1, HEALTH.pack(now[0], CONTROLLER, 1, 1, 3, 2, 1))
    # Reusing an already received health sequence has no effect.
    adapter.poll()
    assert adapter.health()['imu'].status == 'fresh'
    peer.post(Kind.HEALTH, 2, HEALTH.pack(now[0], b'x' * 16, 1, 1, 3, 2, 1))
    adapter.poll()
    assert adapter.health()['imu'].status == 'fresh'
    peer.post(Kind.HEALTH, 3, HEALTH.pack(now[0], CONTROLLER, 1, 1, 3, 2, 1))
    adapter.poll()
    assert adapter.health()['imu'].status == 'invalid'
    assert adapter.deadline(now[0]) is None
    assert 'required input unavailable' in adapter.controller_fault


def test_future_and_backward_captures_invalidate_required_input():
    now, peer, adapter = start()
    peer.streams(now[0], sequence=1)
    adapter.poll()
    wheel = Struct('!BQ4f')
    peer.post(Kind.OBSERVATION, 2, wheel.pack(2, now[0] - 1, 1, 1, 0, 0))
    adapter.poll()
    assert adapter.health()['wheel_feedback'].reason == 'controller timestamp moved backward'
    peer.post(Kind.OBSERVATION, 3, wheel.pack(2, now[0] + 30_000_000, 1, 1, 0, 0))
    adapter.poll()
    assert adapter.health()['wheel_feedback'].reason == 'controller sample time is in the future'


def test_bad_sectors_and_unknown_stream_cannot_publish_feedback():
    now, peer, adapter = start()
    sector = Struct('!BQIBB180H')
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 1, 2, 2, *([1000] * 180)))
    peer.post(Kind.OBSERVATION, 1, Struct('!BQ').pack(15, now[0]))
    peer.post(Kind.OBSERVATION, 1, Struct('!BQ').pack(3, now[0]) + b'x')
    adapter.poll()
    assert adapter.health()['lidar'].status == adapter.health()['imu'].status == 'invalid'
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 3, 0, 2, *([0] * 180)))
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 2, 1, 2, *([1000] * 180)))
    adapter.poll()
    assert adapter.health()['lidar'].sample is None
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0] + 1, 3, 1, 2, *([1000] * 180)))
    adapter.poll()
    assert adapter.health()['lidar'].status == 'invalid'
    peer.post(Kind.OBSERVATION, 1, sector.pack(1, now[0], 3, 1, 2, *([1000] * 180)))
    adapter.poll()
    assert adapter.health()['lidar'].sample.payload.ranges[0] is None


def test_socket_error_during_active_link_revokes_connection(monkeypatch):
    now, peer, adapter = start()
    gate, _, command = _grant(adapter, now, peer)
    assert gate.admit(command, 'autonomous')

    def failing_socket(*args):
        raise OSError('loopback emulator disconnected')

    monkeypatch.setattr(peer, 'recv', failing_socket)
    monkeypatch.setattr(peer, 'send', failing_socket)
    adapter.poll()
    assert not adapter.connected
    assert adapter.last_error == 'local UDP receive error'
    assert adapter.health()['lidar'].status == 'missing'
    assert not gate.admit(replace(command, sequence=2), 'autonomous')


def test_expired_ack_does_not_grant_driving_and_idle_gate_rejects_manual_mode():
    now, peer, adapter = start()
    gate, _, command = _grant(adapter, now, peer, ack=False)
    assert not gate.request_mode('manual')
    assert gate.request_mode('autonomous')
    request_seq = adapter._permission.sequence
    peer.post(Kind.ACK, 2, ACK.pack(request_seq, b'x' * 16, now[0]))
    adapter.poll()
    assert adapter.waiting_for_permission
    assert not gate.admit(command, 'autonomous')


def test_new_authorization_after_stop_still_requires_eligible_pose_and_epoch():
    now, peer, adapter = start()
    gate, authorization, _ = _grant(adapter, now, peer)
    gate.revoke()
    current = gate.snapshot()
    proposed = MotionAuthorization(
        'session',
        'auth-2',
        current.gate_epoch,
        current.generation,
        True,
        now[0] + 1_000_000_000,
    )
    assert not gate.authorize(replace(proposed, localization_valid=False))
    assert gate.authorize(proposed)
    assert gate.authorize(proposed)
    assert peer.outbound.count(Kind.DRIVE_PERMISSION) == 2
    assert gate.resume(authorization) == 'stale'
