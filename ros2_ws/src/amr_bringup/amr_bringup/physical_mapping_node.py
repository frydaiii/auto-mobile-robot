"""Physical C2 entry point for the dedicated offline Wi-Fi network."""

import argparse
import fcntl
import ipaddress
import os
import socket
import stat
import struct
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from time import monotonic_ns, sleep as wall_sleep

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.utilities import remove_ros_args
import yaml

from .laptop_mapping_backend import OdometryPoseTracker
from .laptop_mapping_node import (
    DEFAULT_CONFIG_PATH,
    LaptopMappingService,
    RosSlamBridge,
    load_laptop_mapping_config,
)
from .physical_link import MAX_PACKET, ProtocolError
from .physical_robot_adapter import PhysicalMotionGate, PhysicalRobotAdapter, STARTUP_NS
from .simulation_mode_gate import STATIONARY_RAD_S
from .simulation_profile_node import OperatorRequests

PRIVATE_NETWORKS = tuple(ipaddress.IPv4Network(cidr) for cidr in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))


class StartupError(RuntimeError):
    """The physical profile cannot start stopped with the given configuration."""


@dataclass(frozen=True)
class PhysicalSettings:
    interface: str
    local_address: str
    controller_address: str
    prefix_length: int
    local_port: int
    controller_port: int
    identity: str

    @classmethod
    def load(cls, path):
        try:
            raw = yaml.safe_load(Path(path).read_text(encoding='utf-8'))
            settings = cls(**raw['physical_mapping'])
            settings.validate()
            return settings
        except (TypeError, ValueError, KeyError, UnicodeError, OSError, yaml.YAMLError) as exc:
            raise StartupError('invalid-config: malformed physical profile settings') from exc

    def validate(self):
        validate_addresses(self.local_address, self.controller_address, self.prefix_length)
        if (
            not isinstance(self.interface, str)
            or not self.interface.isascii()
            or not 1 <= len(self.interface) <= 15
            or any(not (char.isalnum() or char in '_.-') for char in self.interface)
        ):
            raise StartupError('invalid-config: supply the dedicated Wi-Fi interface')
        if any(type(port) is not int or not 1024 <= port <= 65535 for port in (self.local_port, self.controller_port)):
            raise StartupError('invalid-config: C3 ports must be between 1024 and 65535')
        if (
            not isinstance(self.identity, str)
            or '\0' in self.identity
            or not 1 <= len(self.identity.encode('utf-8')) <= 16
        ):
            raise StartupError('invalid-config: supply a 1–16 byte C3 peer identity')


def validate_addresses(local, peer, prefix):
    try:
        if type(prefix) is not int or not 8 <= prefix <= 30:
            raise ValueError('invalid prefix')
        subnet = ipaddress.IPv4Interface(f'{local}/{prefix}')
        other = ipaddress.IPv4Address(peer)
    except ValueError as exc:
        raise StartupError('invalid-config: use two distinct private IPv4 addresses') from exc
    network = subnet.network
    if (
        not any(network.subnet_of(private) for private in PRIVATE_NETWORKS)
        or other not in network
        or subnet.ip == other
        or {subnet.ip, other} & {network.network_address, network.broadcast_address}
    ):
        raise StartupError('invalid-config: endpoints must be on the same private Wi-Fi subnet')
    return subnet, other


def read_key(folder):
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    try:
        directory = os.open(folder, flags | os.O_DIRECTORY)
        try:
            owner = os.fstat(directory)
            if owner.st_uid != os.getuid() or owner.st_mode & 0o077:
                raise StartupError('invalid-config: unsafe credential directory permissions')
            fd = os.open('robot.psk', flags | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(fd, 'rb') as stream:
                metadata = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_uid != os.getuid()
                    or stat.S_IMODE(metadata.st_mode) != 0o600
                ):
                    raise StartupError('invalid-config: unsafe C3 key permissions')
                key = stream.read(33)
        finally:
            os.close(directory)
    except OSError as exc:
        raise StartupError('invalid-config: unable to open private C3 key') from exc
    if len(key) != 32 or not any(key):
        raise StartupError('invalid-config: C3 key must be 32 bytes and cannot be all zero')
    return key


class ConnectedUdp:
    """A non-blocking datagram socket restricted to one peer and local address."""

    def __init__(self, local, peer, *, interface=None, prefix_length=None):
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if interface is not None:
                self._validate_interface(interface, local[0], prefix_length)
                self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, interface.encode('ascii') + b'\0')
            self._socket.setblocking(False)
            self._socket.bind(local)
            self._socket.connect(peer)
        except (OSError, StartupError):
            self._socket.close()
            raise

    def _validate_interface(self, interface, address, prefix):
        device = Path('/sys/class/net') / interface
        if not ((device / 'wireless').is_dir() or (device / 'phy80211').is_dir()):
            raise StartupError('invalid-config: the configured interface is not Wi-Fi')
        request = struct.pack('16s24x', interface.encode('ascii'))
        local = socket.inet_ntoa(fcntl.ioctl(self._socket, 0x8915, request)[20:24])
        mask = socket.inet_ntoa(fcntl.ioctl(self._socket, 0x891B, request)[20:24])
        if local != address or ipaddress.IPv4Interface(f'{local}/{mask}').network.prefixlen != prefix:
            raise StartupError('invalid-config: the Wi-Fi address or subnet changed')

    def recv(self):
        try:
            return self._socket.recv(MAX_PACKET + 1)
        except BlockingIOError:
            return None

    def send(self, payload):
        if self._socket.send(payload) != len(payload):
            raise OSError('incomplete UDP datagram')

    def close(self):
        self._socket.close()


def wait_for_link(adapter, *, clock=monotonic_ns, sleep=wall_sleep):
    deadline = clock() + STARTUP_NS
    while clock() < deadline:
        adapter.poll()
        if adapter.connected:
            return
        sleep(min(0.002, max(0, deadline - clock()) / 1e9))
    raise StartupError('adapter-unavailable: authenticated controller startup timed out')


def compose(
    adapter,
    runtime_dir,
    map_root,
    *,
    mapping_config=DEFAULT_CONFIG_PATH,
    clock=monotonic_ns,
    slam_bridge=None,
):
    if not isinstance(adapter, PhysicalRobotAdapter):
        raise StartupError('missing-adapter: physical C1 adapter required')
    if not adapter.connected:
        raise StartupError('adapter-unavailable: controller is not authenticated')
    config = load_laptop_mapping_config(mapping_config)
    service = LaptopMappingService(
        profile_id='physical',
        robot_interface_version=config['profile']['robot_interface_version'],
        adapter=adapter,
        gate=PhysicalMotionGate(adapter, clock=clock),
        runtime_dir=runtime_dir,
        map_root=map_root,
        clock=clock,
        profile_config=config,
        slam_bridge=slam_bridge,
    )
    service._odometry = OdometryPoseTracker(wheel_separation=0.160)
    return service


class PhysicalRuntime(Node):
    def __init__(
        self,
        adapter,
        service,
        *,
        runtime_dir: str | Path | None = None,
        clock=monotonic_ns,
        wheel_radius: float = 0.0325,
        wheel_separation: float = 0.220,
    ):
        super().__init__('physical_mapping', enable_rosout=False, start_parameter_services=False)
        self._adapter = adapter
        self._service = service
        self._clock = clock
        self._wheel_radius = float(wheel_radius)
        self._wheel_separation = float(wheel_separation)
        self._next_service_ns = 0
        self._last_passive_epoch = None
        self._last_passive_lidar_seq = -1
        self._last_passive_wheel_seq = -1
        resolved_dir = Path(runtime_dir) if runtime_dir is not None else service._runtime_dir
        self._operator_requests = OperatorRequests(resolved_dir / 'physical_operator.sock', os.getuid())
        self._poll_timer = self.create_timer(0.002, None, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def run(self):
        run_poll_timer(self._poll_timer, self.poll, lambda: rclpy.ok(context=self.context))

    def gate_state(self) -> dict:
        now = self._clock()
        gate = self._service.gate
        snap = gate.snapshot()
        health = self._adapter.health(now)
        wheel_h = health['wheel_feedback']
        if wheel_h.status == 'fresh' and wheel_h.sample is not None:
            wl = wheel_h.sample.payload.left_velocity
            wr = wheel_h.sample.payload.right_velocity
            linear_v = 0.5 * self._wheel_radius * (wl + wr)
            angular_v = self._wheel_radius * (wr - wl) / self._wheel_separation
            stationary = max(abs(wl), abs(wr)) <= STATIONARY_RAD_S
        else:
            linear_v = None
            angular_v = None
            stationary = False
        unfresh = [k for k, v in health.items() if v.status != 'fresh']
        ctrl_fault = gate._blocking_controller_fault(now) if not self._adapter.waiting_for_permission else ''
        active_fault = snap.fault if (snap.fault is not None and not gate._is_benign_startup_fault()) else None
        hardware_inhibited = (
            (not self._adapter.connected) or (active_fault is not None) or bool(unfresh) or bool(ctrl_fault)
        )
        if active_fault is not None:
            fault_reason = active_fault.cause
        elif ctrl_fault:
            fault_reason = ctrl_fault
        elif not self._adapter.connected:
            fault_reason = 'controller disconnected'
        elif unfresh:
            fault_reason = f'required input unavailable: {", ".join(unfresh)}'
        else:
            fault_reason = None
        t_state = gate.transition_state
        return {
            **asdict(snap),
            'ok': True,
            'profile': 'physical',
            'gateEpoch': snap.gate_epoch,
            'modeGeneration': snap.generation,
            'transitionState': t_state,
            'transition_state': t_state,
            'stationary': stationary,
            'linearVelocityMps': linear_v,
            'angularVelocityRadps': angular_v,
            'linear_velocity_mps': linear_v,
            'angular_velocity_radps': angular_v,
            'hardwareInhibited': hardware_inhibited,
            'hardware_inhibited': hardware_inhibited,
            'faultReason': fault_reason,
            'fault_reason': fault_reason,
            'health': {key: value.status for key, value in health.items()},
            'health_causes': {key: value.reason for key, value in health.items()},
        }

    def _handle_operator_request(self, request: dict) -> dict:
        op = request.get('op')
        gate = self._service.gate
        if op == 'state':
            return self.gate_state()
        if op == 'init_autonomous':
            ok = gate.init_autonomous()
            return {'ok': ok, 'mode': gate.mode, 'reason': None if ok else 'cannot initialize autonomous mode'}
        if op == 'mode':
            accepted = gate.request_mode(request.get('mode'))
            return {
                'ok': True,
                'accepted': accepted,
                'transitionState': gate.transition_state,
                'reason': None if accepted else 'mode switch rejected',
            }
        if op == 'drive':
            sess = self._service.coordinator.status()
            return gate.admit_manual_drive(
                seq=request.get('seq'),
                linear_mps=request.get('linearMps'),
                angular_radps=request.get('angularRadps'),
                lease_duration_ms=request.get('leaseDurationMs', 180),
                session_id=sess.sessionId,
                gate_epoch=request.get('gateEpoch'),
                mode_generation=request.get('modeGeneration'),
            )
        if op == 'stop':
            gate.stop()
            return {'ok': True, 'accepted': True, 'stopped': True, 'reason': None}
        if op == 'clear_inhibit':
            recovered = gate.clear_inhibit()
            return {'ok': True, 'recovered': recovered, 'reason': None if recovered else 'cannot clear inhibit'}
        return {'ok': False, 'error': 'operator action unavailable on this endpoint'}

    def _publish_passive_slam(self, now: int) -> None:
        bridge = self._service._slam_bridge
        if bridge is None:
            return
        sess = self._service.coordinator.status()
        if sess.phase in ('running', 'recovering'):
            return
        epoch = self._adapter.epoch
        if epoch != self._last_passive_epoch:
            self._last_passive_epoch = epoch
            self._last_passive_lidar_seq = -1
            self._last_passive_wheel_seq = -1
            self._service._odometry._last_wheels = None
        health = self._adapter.health(now)
        wheel_h = health.get('wheel_feedback')
        imu_h = health.get('imu')
        lidar_h = health.get('lidar')
        if wheel_h is not None and wheel_h.status == 'fresh' and wheel_h.sample is not None:
            if wheel_h.sample.sequence > self._last_passive_wheel_seq:
                imu_payload = imu_h.sample.payload if (imu_h is not None and imu_h.sample is not None) else None
                self._service._odometry.update(wheel_h.sample.payload, imu_payload, now)
                self._last_passive_wheel_seq = wheel_h.sample.sequence
        if lidar_h is None or lidar_h.status != 'fresh' or lidar_h.sample is None:
            return
        if lidar_h.sample.sequence <= self._last_passive_lidar_seq:
            return
        self._last_passive_lidar_seq = lidar_h.sample.sequence
        pose = self._service._odometry.current_pose(valid=True)
        bridge.publish_observations(lidar_h.sample, pose, now)
        bridge.poll()
        if sess.mapId == 'none':
            return
        snap = bridge.latest_snapshot(sess.mapId, now)
        if snap is not None:
            ros_grid, ros_pose = snap
            if ros_pose is not None:
                pose = ros_pose
                self._service._odometry.set_pose(ros_pose)
            self._service._backend.ingest_ros_map(map_id=sess.mapId, grid=ros_grid, pose=pose, observed_at_ns=now)
            self._service._passive_pose = pose
            self._service._pose_monotonic_ns = now

    def poll(self):
        self._adapter.poll()
        now = self._clock()
        wheel_h = self._adapter.health(now)['wheel_feedback']
        if wheel_h.status == 'fresh' and wheel_h.sample is not None:
            self._service.gate.confirm_stationary(wheel_h.sample)
        self._service.gate.advance(now)
        self._operator_requests.poll(self._handle_operator_request)
        if now >= self._next_service_ns:
            self._next_service_ns = now + 20_000_000
            self._service.step_once()
            self._publish_passive_slam(now)

    def destroy_node(self):
        self._operator_requests.close()
        return super().destroy_node()


def run_poll_timer(timer, poll, running):
    # This profile's public I/O is the local operator socket and C3 UDP.
    # Its lone steady timer needs no general-purpose executor wait-set rebuild.
    while running():
        remaining = timer.time_until_next_call()
        if remaining is None:
            break
        if remaining > 0:
            wall_sleep(remaining / 1e9)
        if timer.is_ready():
            timer.reset()
            poll()


def configure_local_ros():
    # Keep ROS discovery isolated from the physical C3 network.
    os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
    os.environ.pop('ROS_STATIC_PEERS', None)
    os.environ.setdefault('FASTDDS_BUILTIN_TRANSPORTS', 'UDPv4')


def _run_ros(adapter, service, *, already_initialized=False, bridge_node=None):
    if not already_initialized:
        configure_local_ros()
        rclpy.init(args=[])
    node = None
    try:
        node = PhysicalRuntime(adapter, service, wheel_separation=0.160)
        node.run()
    finally:
        if node is not None:
            node.destroy_node()
        if bridge_node is not None:
            bridge_node.destroy_node()
        rclpy.try_shutdown()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-dir', type=Path, required=True)
    parser.add_argument('--map-root', type=Path, required=True)
    parser.add_argument('--physical-config', type=Path, required=True)
    parser.add_argument('--mapping-config', type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument('--use-ros', action='store_true', default=False)
    raw_argv = sys.argv[1:] if argv is None else list(argv)
    args = parser.parse_args(remove_ros_args(['physical_mapping', *raw_argv])[1:])
    os.umask(0o077)
    adapter = transport = bridge_node = None
    ros_started = False
    try:
        settings = PhysicalSettings.load(args.physical_config)
        key = read_key(args.runtime_dir)
        transport = ConnectedUdp(
            (settings.local_address, settings.local_port),
            (settings.controller_address, settings.controller_port),
            interface=settings.interface,
            prefix_length=settings.prefix_length,
        )
        adapter = PhysicalRobotAdapter(key, settings.identity, transport, log_path=args.runtime_dir / 'physical.log')
        wait_for_link(adapter)
        slam_bridge = None
        if args.use_ros:
            configure_local_ros()
            rclpy.init(args=[])
            ros_started = True
            bridge_node = rclpy.create_node('physical_slam_bridge')
            slam_bridge = RosSlamBridge(bridge_node, publish_inputs=True)
        with compose(
            adapter,
            args.runtime_dir,
            args.map_root,
            mapping_config=args.mapping_config,
            slam_bridge=slam_bridge,
        ) as service:
            _run_ros(adapter, service, already_initialized=ros_started, bridge_node=bridge_node)
        return 0
    except KeyboardInterrupt:
        return 0
    except (StartupError, ProtocolError, ValueError, OSError) as exc:
        print(f'physical profile stopped: {exc}', file=sys.stderr)
        return 1
    finally:
        if ros_started and rclpy.ok():
            if bridge_node is not None:
                bridge_node.destroy_node()
            rclpy.try_shutdown()
        if adapter is not None:
            adapter.close()
        elif transport is not None:
            transport.close()
