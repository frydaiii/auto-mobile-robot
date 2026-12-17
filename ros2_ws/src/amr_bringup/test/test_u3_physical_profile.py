from dataclasses import replace
import importlib.util
import json
import os
from pathlib import Path
import select
import socket
from time import monotonic_ns

import pytest
import yaml

from amr_bringup import physical_mapping_node as profile
from amr_bringup.laptop_mapping_node import main as generic_main
from amr_bringup.physical_link import HEALTH, Kind
from amr_bringup.physical_mapping_node import (
    ConnectedUdp,
    PhysicalSettings,
    StartupError,
    compose,
    read_key,
    validate_addresses,
    wait_for_link,
)
from amr_bringup.physical_robot_adapter import PhysicalRobotAdapter
from test_u3_physical_adapter import CONTROLLER, Peer, start


def test_physical_composition_refuses_missing_adapter(tmp_path):
    with pytest.raises(StartupError, match='missing-adapter'):
        compose(None, tmp_path, tmp_path)


def test_default_generic_physical_mode_cannot_start_dummy_service(tmp_path):
    with pytest.raises(SystemExit) as error:
        generic_main(
            ['--runtime-dir', str(tmp_path), '--map-root', str(tmp_path), '--profile-id', 'physical', '--once']
        )
    assert error.value.code == 2


def test_key_permissions_require_private_file(tmp_path):
    path = tmp_path / 'robot.psk'
    path.write_bytes(bytes(range(32)))
    path.chmod(0o644)
    with pytest.raises(StartupError, match='permissions'):
        read_key(tmp_path)
    path.chmod(0o600)
    assert read_key(tmp_path) == bytes(range(32))


def test_key_does_not_follow_symbolic_links(tmp_path):
    file = tmp_path / 'actual.psk'
    file.write_bytes(bytes(range(32)))
    file.chmod(0o600)
    (tmp_path / 'robot.psk').symlink_to(file)
    with pytest.raises(StartupError):
        read_key(tmp_path)


def test_only_private_on_link_addresses_are_accepted():
    validated = validate_addresses('192.168.8.1', '192.168.8.2', 24)
    assert str(validated[1]) == '192.168.8.2'
    for local, peer in (
        ('192.168.8.1', '192.168.9.3'),
        ('8.8.8.8', '8.8.8.9'),
        ('127.0.0.1', '127.0.0.2'),
        ('192.168.8.1', '192.168.8.255'),
    ):
        with pytest.raises(StartupError):
            validate_addresses(local, peer, 24)


def test_authenticated_profile_starts_stopped_and_closes_transport(tmp_path):
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    runtime = tmp_path / 'runtime'
    maps = tmp_path / 'maps'
    runtime.mkdir(mode=0o700)
    maps.mkdir(mode=0o700)
    with compose(adapter, runtime, maps, clock=lambda: now[0]) as service:
        assert service.profile_id == 'physical'
        assert service.gate.observations is adapter
        assert service.gate.output() == (0.0, 0.0)
        assert not service.coordinator._charging_return_supported
    assert not peer.respond


@pytest.fixture
def physical_operator(tmp_path):
    now, peer, adapter = start()
    peer.streams(now[0])
    adapter.poll()
    runtime = tmp_path / 'run'
    runtime.mkdir(mode=0o700)
    with compose(adapter, runtime, tmp_path / 'maps', clock=lambda: now[0]) as service:

        def command(request_id, action, **options):
            request = {'requestId': request_id, 'command': action, **options}
            with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as operator:
                operator.settimeout(1.0)
                operator.connect(str(runtime / 'laptop_operator.sock'))
                operator.sendall(json.dumps(request).encode('utf-8'))
                service.poll_operator()
                return json.loads(operator.recv(16384))

        assert command('create', 'create-map', mapSelector='Lab')['disposition'] == 'accepted'
        yield service, command, now, peer, adapter


def test_physical_operator_resume_rejects_active_controller_output_fault(physical_operator):
    service, command, now, peer, adapter = physical_operator
    peer.post(Kind.HEALTH, peer.last_health + 1, HEALTH.pack(now[0], CONTROLLER, 1, 1, 1, 2, 4))
    adapter.poll()
    assert adapter.required_fresh()

    reply = command('resume-output-fault', 'resume')

    assert reply['disposition'] == 'rejected'
    assert Kind.DRIVE_PERMISSION not in peer.outbound
    assert service.gate.snapshot().fault is not None
    assert service.gate.output() == (0.0, 0.0)


def test_physical_operator_resume_cannot_arm_with_invalid_pose(physical_operator):
    service, command, _, peer, _ = physical_operator
    service.coordinator.invalidate_pose()

    reply = command('resume-invalid-pose', 'resume')

    assert reply['disposition'] == 'accepted' and reply['reason'] == 'recovering'
    assert service.status_snapshot()['phase'] == 'recovering'
    assert Kind.DRIVE_PERMISSION not in peer.outbound
    assert service.gate.output() == (0.0, 0.0)


def test_physical_operator_resume_rejects_unresolved_map_save(physical_operator):
    service, command, _, peer, _ = physical_operator
    assert command('stop', 'stop')['disposition'] == 'accepted'
    assert service.coordinator.flush_pending_save(fail_at='flush').phase == 'faulted'

    reply = command('resume-save-fault', 'resume')

    assert reply['disposition'] == 'rejected' and reply['reason'] == 'pending save unresolved'
    assert Kind.DRIVE_PERMISSION not in peer.outbound
    assert service.gate.output() == (0.0, 0.0)


def test_startup_wait_is_bounded(tmp_path):
    now = [0]
    peer = Peer()
    peer.respond = False
    adapter = PhysicalRobotAdapter(bytes(range(32)), 'laptop', peer, clock=lambda: now[0])

    def sleep(seconds):
        now[0] += round(seconds * 1e9)

    with pytest.raises(StartupError, match='adapter-unavailable'):
        wait_for_link(adapter, clock=lambda: now[0], sleep=sleep)
    assert now[0] == 5_000_000_000


NETWORK = {
    'interface': 'wlan-0.test',
    'local_address': '192.168.4.20',
    'controller_address': '192.168.4.21',
    'prefix_length': 24,
    'local_port': 31415,
    'controller_port': 31414,
    'identity': 'laptop',
}


@pytest.mark.parametrize(
    ('field', 'value', 'message'),
    [
        ('interface', 17, 'Wi-Fi interface'),
        ('interface', 'ŵlan0', 'Wi-Fi interface'),
        ('interface', '', 'Wi-Fi interface'),
        ('interface', '../lan', 'Wi-Fi interface'),
        ('local_port', '31415', 'C3 ports'),
        ('controller_port', 65536, 'C3 ports'),
        ('identity', 42, 'C3 peer identity'),
        ('identity', 'robot\x00test', 'C3 peer identity'),
        ('identity', '', 'C3 peer identity'),
        ('prefix_length', True, 'private IPv4'),
        ('local_address', 'invalid', 'private IPv4'),
        ('controller_address', '192.168.4.20', 'same private Wi-Fi subnet'),
    ],
)
def test_settings_reject_wrong_wire_endpoint(field, value, message):
    with pytest.raises(StartupError, match=message):
        replace(PhysicalSettings(**NETWORK), **{field: value}).validate()


@pytest.mark.parametrize('content', ['physical_mapping: [', 'another_section: {}', 'physical_mapping: []'])
def test_settings_report_unusable_yaml(tmp_path, content):
    filename = tmp_path / 'physical.yaml'
    filename.write_text(content, encoding='utf-8')
    with pytest.raises(StartupError, match='malformed physical'):
        PhysicalSettings.load(filename)


@pytest.mark.parametrize('contents', [bytes(31), bytes(32), b'1' * 33])
def test_rejects_wrong_size_or_zero_psk(tmp_path, contents):
    path = tmp_path / 'robot.psk'
    path.write_bytes(contents)
    path.chmod(0o600)
    with pytest.raises(StartupError, match='key must be 32 bytes'):
        read_key(tmp_path)


def test_rejects_key_in_group_accessible_directory(tmp_path):
    tmp_path.chmod(0o750)
    with pytest.raises(StartupError, match='directory permissions'):
        read_key(tmp_path)


def test_configured_udp_sends_and_only_accepts_selected_loopback_peer():
    with (
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other,
    ):
        peer.bind(('127.0.0.1', 0))
        peer.settimeout(1)
        transport = ConnectedUdp(('127.0.0.1', 0), peer.getsockname())
        try:
            assert transport.recv() is None
            transport.send(b'probe')
            wire, sender = peer.recvfrom(32)
            assert wire == b'probe'
            other.sendto(b'wrong source', sender)
            peer.sendto(b'bound source', sender)
            assert select.select([transport._socket], [], [], 1)[0]
            assert transport.recv() == b'bound source'
            assert transport.recv() is None
        finally:
            transport.close()


def test_profile_rejects_an_actual_non_wireless_interface():
    with pytest.raises(StartupError, match='not Wi-Fi'):
        ConnectedUdp(('127.0.0.1', 0), ('127.0.0.1', 12345), interface='lo', prefix_length=8)


@pytest.mark.parametrize('mask', ['255.255.255.0', '255.255.0.0'])
def test_validates_os_reported_wifi_subnet_before_binding(monkeypatch, mask):
    class SocketBoundary:
        options = ()
        bound = None
        destination = None
        closed = False

        def setsockopt(self, *options):
            self.options = options

        def setblocking(self, blocking):
            assert not blocking

        def bind(self, endpoint):
            self.bound = endpoint

        def connect(self, endpoint):
            self.destination = endpoint

        def close(self):
            self.closed = True

        def send(self, payload):
            return len(payload) - 1

    device = SocketBoundary()
    retained_is_dir = Path.is_dir

    def is_wireless(path):
        if path == Path('/sys/class/net/wlan-test/wireless'):
            return True
        return retained_is_dir(path)

    def interface_query(handle, operation, request):
        assert handle is device
        assert request.startswith(b'wlan-test\0')
        if operation == 0x8915:
            address = '192.168.4.20'
        else:
            assert operation == 0x891B
            address = mask
        return bytes(20) + socket.inet_aton(address)

    monkeypatch.setattr(profile.socket, 'socket', lambda *_: device)
    monkeypatch.setattr(Path, 'is_dir', is_wireless)
    monkeypatch.setattr(profile.fcntl, 'ioctl', interface_query)
    local, peer = ('192.168.4.20', 31415), ('192.168.4.21', 31414)
    if mask != '255.255.255.0':
        with pytest.raises(StartupError, match='subnet changed'):
            ConnectedUdp(local, peer, interface='wlan-test', prefix_length=24)
        assert device.closed and device.bound is None
    else:
        connection = ConnectedUdp(local, peer, interface='wlan-test', prefix_length=24)
        assert (device.bound, device.destination) == (local, peer)
        assert device.options == (socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b'wlan-test\0')
        with pytest.raises(OSError, match='incomplete UDP'):
            connection.send(b'one indivisible packet')


def test_unauthenticated_adapter_cannot_compose(tmp_path):
    adapter = PhysicalRobotAdapter(bytes(range(32)), 'laptop', Peer())
    try:
        with pytest.raises(StartupError, match='controller is not authenticated'):
            compose(adapter, tmp_path, tmp_path)
    finally:
        adapter.close()


def test_physical_launch_calls_injected_profile_and_isolates_discovery():
    path = Path(__file__).resolve().parents[1] / 'launch' / 'physical_mapping.launch.py'
    spec = importlib.util.spec_from_file_location('physical_mapping_launch', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    description = module.generate_launch_description()
    assert [item.name for item in description.entities[:3]] == [
        'runtime_dir',
        'map_root',
        'physical_config',
    ]
    assert 'physical_mapping' in str(description.entities[-1].cmd)


@pytest.fixture
def cli_paths(tmp_path):
    runtime = tmp_path / 'runtime'
    maps = tmp_path / 'maps'
    runtime.mkdir(mode=0o700)
    maps.mkdir(mode=0o700)
    key = runtime / 'robot.psk'
    key.write_bytes(bytes(range(32)))
    key.chmod(0o600)
    config = tmp_path / 'physical.yaml'
    config.write_text(yaml.safe_dump({'physical_mapping': NETWORK}), encoding='utf-8')
    argv = ['--runtime-dir', str(runtime), '--map-root', str(maps), '--physical-config', str(config)]
    mask = os.umask(0o077)
    try:
        yield runtime, config, argv
    finally:
        os.umask(mask)


@pytest.mark.parametrize('interrupted', [False, True])
def test_profile_cli_runs_local_node_and_releases_resources(cli_paths, monkeypatch, interrupted):
    runtime, _, args = cli_paths
    peer = Peer()
    monkeypatch.setattr(profile, 'ConnectedUdp', lambda *a, **kw: peer)
    monkeypatch.setenv('ROS_AUTOMATIC_DISCOVERY_RANGE', 'SUBNET')
    monkeypatch.setenv('ROS_STATIC_PEERS', '192.168.4.2')
    monkeypatch.setenv('FASTDDS_BUILTIN_TRANSPORTS', 'UDPv4')

    def exercise_timer(timer, poll, running):
        assert running() and timer.timer_period_ns == 2_000_000
        assert (runtime / 'laptop_operator.sock').is_socket()
        assert (runtime / 'laptop_status.sock').is_socket()
        assert os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] == 'LOCALHOST'
        assert 'ROS_STATIC_PEERS' not in os.environ
        peer.streams(monotonic_ns())
        poll()
        poll()
        if interrupted:
            raise KeyboardInterrupt

    monkeypatch.setattr(profile, 'run_poll_timer', exercise_timer)
    assert profile.main([*args, '--ros-args', '-r', '__node:=physical_mapping']) == 0
    assert not peer.respond
    assert not (runtime / 'laptop_operator.sock').exists()


def test_profile_cli_reports_bad_config_before_opening_transport(cli_paths, monkeypatch, capsys):
    _, config, args = cli_paths
    config.write_text('physical_mapping: {}', encoding='utf-8')
    monkeypatch.setattr(profile, 'ConnectedUdp', lambda *a, **kw: pytest.fail('unexpected socket open'))
    assert profile.main(args) == 1
    assert 'physical profile stopped: invalid-config' in capsys.readouterr().err


def test_profile_cli_closes_transport_when_adapter_cannot_initialize(cli_paths, monkeypatch, capsys):
    runtime, _, args = cli_paths
    peer = Peer()
    monkeypatch.setattr(profile, 'ConnectedUdp', lambda *a, **kw: peer)
    # A directory at the log path makes log initialization fail after opening UDP.
    (runtime / 'physical.log').mkdir()
    assert profile.main(args) == 1
    assert not peer.respond
    assert 'physical profile stopped:' in capsys.readouterr().err


def test_poll_timer_checks_readiness_before_polling(monkeypatch):
    class Timer:
        waits = iter([2_000_000, 0, None])
        readiness = iter([False, True])
        resets = 0

        def time_until_next_call(self):
            return next(self.waits)

        def is_ready(self):
            return next(self.readiness)

        def reset(self):
            self.resets += 1

    timer = Timer()
    sleeps = []
    polls = []
    monkeypatch.setattr(profile, 'wall_sleep', sleeps.append)
    profile.run_poll_timer(timer, lambda: polls.append(timer.resets), lambda: True)
    assert sleeps == [0.002]
    assert polls == [1]
