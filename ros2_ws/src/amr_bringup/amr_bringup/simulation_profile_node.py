"""Local simulation profile boundary. The simulator receives only expiring leases."""
from dataclasses import asdict
from fcntl import LOCK_EX, LOCK_NB, flock
import json
import os
from pathlib import Path
import socket
import stat
import struct
from time import monotonic_ns

from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy, qos_profile_sensor_data
import rclpy
from std_msgs.msg import Bool, String

from .command_gate import CommandGate
from .simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
from .simulation_mode_gate import (ModeDriveAdmission, MotionAuthorization, ResumeRequest,
                                   SimulationModeGate, ZERO)


LEASE_NS = 50_000_000
PACKET_MAX = 16384
BUMPER_NAMES = ('left', 'center', 'right')


def parse_observation(packet):
    kind, epoch, stream, sequence, sampled, capture, frame, *values = packet.split()
    if kind != 'sample':
        raise ValueError('not a sensor sample')
    if stream == 'lidar' and len(values) >= 5:
        limits = tuple(map(float, values[:4]))
        ranges = tuple(None if value == 'unknown' else float(value) for value in values[4:])
        payload = Lidar(*limits, ranges)
    elif stream == 'wheel_feedback' and len(values) == 4:
        payload = WheelFeedback(*map(float, values))
    elif stream == 'imu' and len(values) == 6:
        payload = Imu(tuple(map(float, values[:3])), tuple(map(float, values[3:])))
    else:
        raise ValueError('invalid sensor fields')
    if not payload.valid():
        raise ValueError('invalid sensor values')
    return Observation(epoch, stream, int(sequence), int(sampled), frame, payload, int(capture))


def private_path(path):
    directory = path.parent
    info = directory.stat()
    if directory.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('runtime directory must be private and owned by the current account')


def send_result(peer, result):
    try:
        peer.send(json.dumps(result, allow_nan=False).encode())
    except (BlockingIOError, BrokenPipeError, ConnectionResetError):
        return


def read_request(peer, dispatch):
    try:
        data = peer.recv(PACKET_MAX + 1)
    except BlockingIOError:
        return True
    except ConnectionResetError:
        return False
    if not data:
        return False
    try:
        if len(data) > PACKET_MAX:
            raise ValueError('request too large')
        request = json.loads(data)
        if not isinstance(request, dict):
            raise ValueError('invalid request')
        result = dispatch(request)
    except (TypeError, ValueError, KeyError, OverflowError):
        result = {'error': 'invalid request'}
    send_result(peer, result)
    return False


class OperatorRequests:
    """Small bounded listener with Linux peer-identity validation."""

    def __init__(self, path, operator_uid):
        private_path(path)
        self.path = path
        self.uid = operator_uid
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self._lock = None
        self.listener.setblocking(False)
        bound = False
        try:
            self._lock = os.open(path.with_suffix('.lock'),
                                 os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            flock(self._lock, LOCK_EX | LOCK_NB)
            self._remove_stale_socket()
            self.listener.bind(str(path))
            bound = True
            self.listener.listen(4)
        except OSError:
            self.listener.close()
            if bound:
                self.path.unlink(missing_ok=True)
            if self._lock is not None:
                os.close(self._lock)
            raise
        self.peers = {}

    def _remove_stale_socket(self):
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
            raise FileExistsError(f'operator path is not an owned socket: {self.path}')
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_NONBLOCK) as probe:
            try:
                probe.connect(str(self.path))
            except ConnectionRefusedError:
                self.path.unlink()
                return
        raise FileExistsError(f'operator socket already has a listener: {self.path}')

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self._lock is None:
            return
        for peer in self.peers:
            peer.close()
        self.peers.clear()
        self.listener.close()
        try:
            self.path.unlink(missing_ok=True)
        finally:
            os.close(self._lock)
            self._lock = None

    def poll(self, dispatch):
        if len(self.peers) < 4:
            self._accept()
        now = monotonic_ns()
        for peer, deadline in tuple(self.peers.items()):
            if now >= deadline or not read_request(peer, dispatch):
                peer.close()
                del self.peers[peer]

    def _accept(self):
        try:
            peer, _ = self.listener.accept()
        except BlockingIOError:
            return
        _, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        peer.setblocking(False)
        if uid != self.uid:
            try:
                peer.recv(PACKET_MAX)
            except BlockingIOError:
                pass
            send_result(peer, {'error': 'unauthorized peer'})
            peer.close()
            return
        self.peers[peer] = monotonic_ns() + 1_000_000_000


class SimulationProfile(Node):
    """Publish inhibition events on ~/fault; private state and ack support resync."""

    def __init__(self, coordinator=None):
        super().__init__('simulation_profile')
        directory = Path(self.declare_parameter('runtime_dir', '').value)
        self._native_path = directory / 'actuator.sock'
        self.observations = RobotObservations('unbound')
        self.gate = SimulationModeGate(self.observations)
        self._coordinator = coordinator
        if coordinator is not None:
            coordinator.setblocking(False)
            self._coordinator_requests = None
        else:
            self._coordinator_requests = OperatorRequests(directory / 'coordinator.sock', os.getuid())
        self._native = None
        self._native_started = False
        self._receiver_bound = False
        self._sequence = 0
        self._limiter = CommandGate(**self._limits())
        self._requests = OperatorRequests(directory / 'operator.sock', os.getuid())
        self._status = self.create_publisher(String, '~/status', 1)
        self._fault_events = self.create_publisher(String, '~/fault', 16)
        self._last_fault_event_id = -1
        obs_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=32,
        )
        self._observation = self.create_publisher(String, '~/observation', obs_qos)
        for side in BUMPER_NAMES:
            self.create_subscription(
                Bool, f'/bumper/{side}',
                lambda msg, side=side: self._limiter.receive_bumper(
                    side, msg.data, monotonic_ns() / 1e9),
                qos_profile_sensor_data)
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.01, self.tick, clock=steady)
        self.create_timer(0.2, self.publish_status, clock=steady)

    def _limits(self):
        defaults = {'linear_limit': 0.15, 'angular_limit': 0.6, 'timeout': 0.5,
                    'wheel_radius': 0.0325, 'wheel_separation': 0.220,
                    'max_wheel_rpm': 60.0, 'require_bumpers': True, 'bumper_timeout': 0.5}
        return {name: self.declare_parameter(name, default).value
                for name, default in defaults.items()}

    def _connect(self):
        if self._native_started:
            return
        peer = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_NONBLOCK)
        try:
            peer.connect(str(self._native_path))
        except (FileNotFoundError, ConnectionRefusedError, BlockingIOError):
            peer.close()
            return
        self._native = peer
        self._native_started = True
        self._send_native(f'bind {self.gate.epoch}')

    def _send_native(self, packet):
        if self._native is None:
            return
        try:
            self._native.send(packet.encode())
        except BlockingIOError:
            return  # The old lease still expires if the receiver cannot keep up.
        except (BrokenPipeError, ConnectionResetError):
            self._disconnect()

    def _disconnect(self):
        self._receiver_bound = False
        self.gate.revoke()
        if self._native is not None:
            self._native.close()
            self._native = None

    def _read_native(self):
        for _ in range(24):
            try:
                packet = self._native.recv(PACKET_MAX)
            except BlockingIOError:
                return
            except ConnectionResetError:
                self._disconnect()
                return
            if not packet:
                self._disconnect()
                return
            self._native_message(packet.decode())

    def _native_message(self, packet):
        fields = packet.split()
        if fields == ['bound', self.gate.epoch]:
            self._receiver_bound = True
        elif len(fields) == 2 and fields[0] == 'epoch':
            if fields[1] != self.observations.epoch:
                self.observations.reset(fields[1])
                self.gate.advance()
        elif fields and fields[0] == 'sample':
            self._consume_sample(packet)

    def _consume_sample(self, packet):
        try:
            sample = parse_observation(packet)
        except ValueError as error:
            self.get_logger().warning(str(error), throttle_duration_sec=2)
            fields = packet.split()
            if len(fields) >= 4 and fields[3].isascii() and fields[3].isdecimal():
                self.observations.reject(fields[1], fields[2], int(fields[3]), str(error))
            self.gate.advance()
            return
        if self.observations.accept(sample):
            if sample.stream == 'wheel_feedback':
                self.gate.confirm_stationary(sample)
            message = String(data=json.dumps(asdict(sample), allow_nan=False))
            self._observation.publish(message)
        self.gate.advance()

    def tick(self):
        if self._native is None:
            self._connect()
        if self._native is not None:
            self._read_native()
        if self._receiver_bound:
            self._publish_drive_lease()
        self._publish_fault_event()
        self._requests.poll(self._operator_request)
        if self._coordinator_requests is not None:
            self._coordinator_requests.poll(self._coordinator_request)
        if self._coordinator is not None:
            read_request(self._coordinator, self._coordinator_request)

    def _publish_drive_lease(self):
        self.gate.advance()
        now = monotonic_ns()
        deadline = self.gate.own_deadline(now)
        limited = self._limiter.output(now / 1e9) if deadline else ZERO
        expiry = min(deadline, now + LEASE_NS) if deadline and limited != ZERO else now + LEASE_NS
        self._sequence += 1
        self._send_native(f'lease {self.gate.epoch} {self._sequence} {expiry} '
                          f'{limited[0]} {limited[1]}')

    def _drive_request(self, request, issuer):
        command = ModeDriveAdmission(**request['command'])
        if not self._receiver_bound or not self.gate.admit(command, issuer):
            return {'accepted': False}
        self._limiter.receive(command.linear, command.angular, monotonic_ns() / 1e9)
        return {'accepted': True}

    def state(self):
        health = self.observations.health()
        return {**asdict(self.gate.snapshot()), 'receiver_bound': self._receiver_bound,
                'health': {key: value.status for key, value in health.items()},
                'health_causes': {key: value.reason for key, value in health.items()}}

    def publish_status(self):
        self._status.publish(String(data=json.dumps(self.state())))

    def _publish_fault_event(self):
        # Pending retains the episode's first event until explicit acknowledgement.
        event = self.gate.snapshot().pending
        if event is not None and event.fault_id > self._last_fault_event_id:
            self._fault_events.publish(String(data=json.dumps(asdict(event))))
            self._last_fault_event_id = event.fault_id

    def _operator_request(self, request):
        op = request.get('op')
        if op == 'state':
            return self.state()
        if op == 'mode':
            return {'accepted': self.gate.request_mode(request['mode'])}
        if op == 'drive':
            return self._drive_request(request, 'manual')
        if op == 'stop':
            self.gate.revoke()
            return {'accepted': True}
        return {'error': 'operator action unavailable on this endpoint'}

    def _coordinator_request(self, request):
        op = request.get('op')
        if op == 'state':
            return self.state()
        if op == 'ack':
            return {'accepted': self.gate.acknowledge(request['epoch'], request['fault_id'])}
        if op == 'resume':
            if not self._receiver_bound:
                return {'disposition': 'ineligible'}
            return {'disposition': self.gate.resume(ResumeRequest(**request['request']))}
        if op == 'authorize':
            authorization = MotionAuthorization(**request['authorization'])
            return {'accepted': self._receiver_bound and self.gate.authorize(authorization)}
        if op == 'drive':
            return self._drive_request(request, 'autonomous')
        if op == 'stop':
            self.gate.revoke()
            return {'accepted': True}
        return {'error': 'invalid coordinator operation'}

    def destroy_node(self):
        self._requests.close()
        if self._coordinator_requests is not None:
            self._coordinator_requests.close()
        self._disconnect()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    profile = None
    try:
        profile = SimulationProfile()
        rclpy.spin(profile)
    except (KeyboardInterrupt, ExternalShutdownException):
        return
    finally:
        if profile is not None:
            profile.destroy_node()
        rclpy.try_shutdown()
