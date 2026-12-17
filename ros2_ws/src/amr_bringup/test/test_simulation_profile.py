from importlib.util import spec_from_file_location, module_from_spec
import json
import os
from pathlib import Path
from signal import SIGINT
import socket
from subprocess import Popen, TimeoutExpired, run
import sys
from time import monotonic, monotonic_ns, sleep

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchContext
import pytest
import rclpy
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Bool, String


def profile_launch():
    path = Path(__file__).parents[1] / 'launch/simulation_profiles.launch.py'
    spec = spec_from_file_location('simulation_profiles', path)
    assert path.is_file()
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_simulation_profile_launch_installs_opt_in_receiver(tmp_path):
    module = profile_launch()
    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    context = LaunchContext()
    context.launch_configurations.update(
        {
            'gui': 'false',
            'runtime_dir': str(directory),
            'hardware_config': str(Path(get_package_share_directory('amr_bringup')) / 'config/hardware.yaml'),
        }
    )
    descriptions = module.launch_setup(context)
    assert len(descriptions) >= 4
    executable = Path(get_package_prefix('amr_bringup')) / 'lib/amr_bringup/simulation_profile'
    assert executable.is_file()
    receiver = Path(get_package_prefix('amr_simulation')) / 'lib/libamr_mode_profile.so'
    assert receiver.is_file()


def test_simulation_profile_checks_peer_on_real_control_socket(tmp_path):
    from amr_bringup.simulation_profile_node import OperatorRequests

    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    path = directory / 'operator.sock'
    with OperatorRequests(path, os.getuid() + 1) as server:
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
            peer.settimeout(1)
            peer.connect(str(path))
            peer.send(b'{"op":"mode","mode":"autonomous"}')
            observed = []
            server.poll(observed.append)
            assert json.loads(peer.recv(1000))['error'] == 'unauthorized peer'
    assert observed == []


def test_simulation_profile_cannot_replace_a_live_operator_endpoint(tmp_path):
    from amr_bringup.simulation_profile_node import OperatorRequests

    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    path = directory / 'operator.sock'
    with OperatorRequests(path, os.getuid()) as first:
        inode = path.stat().st_ino
        with pytest.raises(OSError):
            OperatorRequests(path, os.getuid())
        assert path.stat().st_ino == inode
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
            peer.settimeout(1)
            peer.connect(str(path))
            peer.send(b'{"op":"state"}')
            first.poll(lambda request: request)
            assert json.loads(peer.recv(4096)) == {'op': 'state'}


def test_simulation_profile_reclaims_only_an_owned_inactive_socket(tmp_path):
    from amr_bringup.simulation_profile_node import OperatorRequests

    path = tmp_path / 'operator.sock'
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as legacy:
        legacy.bind(str(path))
        legacy.listen()
        with pytest.raises(FileExistsError, match='already has a listener'):
            OperatorRequests(path, os.getuid())
    assert path.is_socket()
    with OperatorRequests(path, os.getuid()):
        assert path.is_socket()
    assert not path.exists()
    path.write_text('preserve this file')
    with pytest.raises(FileExistsError, match='not an owned socket'):
        OperatorRequests(path, os.getuid())
    assert path.read_text() == 'preserve this file'


def test_simulation_profile_rejects_untrusted_capture_shape():
    from amr_bringup.simulation_profile_node import parse_observation

    invalid = (
        'sample epoch imu 1 100 90 imu_link 0 0 inf 0 0 9.81',
        'sample epoch lidar 1 100 90 lidar_link 0 0.1 0.15 3',
        'sample epoch wheel_feedback 1 100 90 base_link 0 0 0',
        'sample epoch imu 1 100 x imu_link 0 0 0 0 0 9.81',
    )
    for packet in invalid:
        with pytest.raises(ValueError):
            parse_observation(packet)


@pytest.fixture
def endpoints(tmp_path):
    from amr_bringup.simulation_profile_node import SimulationProfile

    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    native_server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    native_server.bind(str(directory / 'actuator.sock'))
    native_server.listen()
    coordinator, coordinator_node = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    coordinator.settimeout(1)
    rclpy.init(args=['--ros-args', '-p', f'runtime_dir:={directory}', '-p', 'require_bumpers:=false'])
    profile = None
    try:
        profile = SimulationProfile(coordinator_node)
        profile.tick()
        with native_server.accept()[0] as receiver:
            receiver.settimeout(1)
            assert receiver.recv(4096).decode() == f'bind {profile.gate.epoch}'
            yield profile, receiver, coordinator, directory / 'operator.sock'
    finally:
        if profile is not None:
            profile.destroy_node()
        rclpy.try_shutdown()
        coordinator.close()
        coordinator_node.close()
        native_server.close()


def dispatch(profile, peer, request):
    peer.send(json.dumps(request).encode())
    profile.tick()
    return json.loads(peer.recv(4096))


def operator_call(endpoints, request):
    profile, _, _, path = endpoints
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(1)
        peer.connect(str(path))
        return dispatch(profile, peer, request)


def sample_packets():
    now = monotonic_ns()
    return [
        f'sample native lidar {now} {now} {now} lidar_link 0 0.1 0.15 3 1 unknown',
        f'sample native imu {now} {now} {now} imu_link 0 0 0 0 0 9.81',
        f'sample native wheel_feedback {now} {now} {now} base_link 0 0 0 0',
    ]


def open_receiver(profile, receiver):
    receiver.send(f'bound {profile.gate.epoch}'.encode())
    receiver.send(b'epoch native')
    for packet in sample_packets():
        receiver.send(packet.encode())
    profile.tick()


def drive_request(state, mode, sequence, **authorization):
    return {
        'op': 'drive',
        'command': {
            'gate_epoch': state['gate_epoch'],
            'mode_generation': state['generation'],
            'source_mode': mode,
            'sequence': sequence,
            'valid_until_ns': monotonic_ns() + 300_000_000,
            'linear': 0.1,
            'angular': 0.0,
            **authorization,
        },
    }


def test_simulation_profile_operator_and_coordinator_keep_distinct_authority(endpoints):
    profile, receiver, coordinator, _ = endpoints
    open_receiver(profile, receiver)
    manual = operator_call(endpoints, {'op': 'state'})
    assert manual['health'] == {'lidar': 'fresh', 'wheel_feedback': 'fresh', 'imu': 'fresh'}
    assert operator_call(endpoints, drive_request(manual, 'manual', 1)) == {'accepted': True}
    profile.tick()
    receive_until(receiver, lambda packet: packet[0] == 'lease' and float(packet[4]) == 0.1)
    assert operator_call(endpoints, {'op': 'resume'})['error']
    assert dispatch(profile, coordinator, {'op': 'mode', 'mode': 'manual'})['error']
    assert operator_call(endpoints, {'op': 'mode', 'mode': 'autonomous'}) == {'accepted': True}
    for packet in sample_packets():
        receiver.send(packet.encode())
    profile.tick()
    mode = dispatch(profile, coordinator, {'op': 'state'})
    assert mode['mode'] == 'autonomous'
    assert mode['generation'] == 1
    fault = mode['fault']
    assert dispatch(profile, coordinator, {'op': 'ack', 'epoch': mode['gate_epoch'], 'fault_id': fault['fault_id']})[
        'accepted'
    ]
    request = {
        'request_id': 'operator-approved',
        'session_id': 'session',
        'gate_epoch': mode['gate_epoch'],
        'mode_generation': mode['generation'],
        'fault_id': fault['fault_id'],
        'fault_revision': fault['revision'],
        'authorization_id': 'permit',
        'localization_valid': True,
        'valid_until_ns': monotonic_ns() + 1_000_000_000,
    }
    assert dispatch(profile, coordinator, {'op': 'resume', 'request': request}) == {'disposition': 'accepted'}
    command = drive_request(mode, 'autonomous', 1, session_id='session', authorization_id='permit')
    assert not operator_call(endpoints, command)['accepted']
    assert dispatch(profile, coordinator, command)['accepted']
    assert dispatch(profile, coordinator, {'op': 'stop'})['accepted']
    assert operator_call(endpoints, {'op': 'stop'})['accepted']
    assert dispatch(profile, coordinator, {'op': 'state'})['state'] == 'stopped'
    receiver.close()
    assert not operator_call(endpoints, {'op': 'state'})['receiver_bound']
    assert dispatch(profile, coordinator, {'op': 'resume', 'request': request}) == {'disposition': 'ineligible'}


def test_simulation_profile_publishes_observations_and_honors_bumper(endpoints):
    profile, receiver, _, _ = endpoints
    peer = rclpy.create_node('simulation_profile_test')
    observations = []
    status = []
    output = peer.create_subscription(
        String,
        '/simulation_profile/observation',
        lambda msg: observations.append(json.loads(msg.data)),
        qos_profile_sensor_data,
    )
    health = peer.create_subscription(
        String, '/simulation_profile/status', lambda msg: status.append(json.loads(msg.data)), 1
    )
    bumper = peer.create_publisher(Bool, '/bumper/center', qos_profile_sensor_data)
    try:
        limit = monotonic() + 2
        while monotonic() < limit:
            if bumper.get_subscription_count() and output.get_publisher_count() and health.get_publisher_count():
                break
            rclpy.spin_once(peer, timeout_sec=0.01)
        assert bumper.get_subscription_count() == 1
        open_receiver(profile, receiver)
        commands = operator_call(endpoints, {'op': 'state'})
        profile._limiter.require_bumpers = True
        for side in ('left', 'center', 'right'):
            profile._limiter.receive_bumper(side, False, monotonic())
        assert operator_call(endpoints, drive_request(commands, 'manual', 1))['accepted']
        profile.tick()
        receive_until(receiver, lambda packet: packet[0] == 'lease' and float(packet[4]) == 0.1)
        bumper.publish(Bool(data=True))
        for _ in range(4):
            rclpy.spin_once(profile, timeout_sec=0.01)
        profile.tick()
        receive_until(receiver, lambda packet: packet[0] == 'lease' and float(packet[4]) == 0.0)
        profile.publish_status()
        limit = monotonic() + 2
        while (len(observations) < 3 or not status) and monotonic() < limit:
            rclpy.spin_once(peer, timeout_sec=0.01)
        assert {data['stream'] for data in observations} == {'lidar', 'wheel_feedback', 'imu'}
        assert status[-1]['receiver_bound']
    finally:
        peer.destroy_node()


def test_simulation_profile_cli_drives_the_bound_generation(endpoints, monkeypatch, capsys):
    from amr_bringup import simulation_operator

    profile, receiver, _, path = endpoints
    open_receiver(profile, receiver)
    real_operate = simulation_operator.operate

    def operate(path, request):
        from threading import Thread

        # Let the actual API talk over the socket while the test runs the node.
        outcomes = []
        worker = Thread(target=lambda: outcomes.append(real_operate(path, request)))
        worker.start()
        while worker.is_alive():
            profile.tick()
            sleep(0.001)
        worker.join()
        return outcomes[0]

    monkeypatch.setattr(simulation_operator, 'operate', operate)
    assert simulation_operator.main([str(path), 'drive', '0.1', '0.0']) == 0
    assert json.loads(capsys.readouterr().out)['accepted']
    assert simulation_operator.main([str(path), 'stop']) == 0
    assert simulation_operator.main([str(path), 'state']) == 0


def test_simulation_profile_invalid_sample_marks_current_stream_invalid(endpoints):
    profile, receiver, _, _ = endpoints
    open_receiver(profile, receiver)
    now = monotonic_ns()
    receiver.send(f'sample native imu {now} {now} {now} imu_link 0 0 0'.encode())
    state = operator_call(endpoints, {'op': 'state'})
    assert state['health']['imu'] == 'invalid'
    assert profile.observations.health()['imu'].sample is not None


def test_simulation_profile_pushes_inhibition_and_retains_it_for_resync(endpoints):
    profile, receiver, coordinator, _ = endpoints
    peer = rclpy.create_node('simulation_fault_test')
    events = []
    subscription = peer.create_subscription(
        String, '/simulation_profile/fault', lambda msg: events.append(json.loads(msg.data)), 16
    )
    try:
        limit = monotonic() + 2
        while subscription.get_publisher_count() == 0 and monotonic() < limit:
            rclpy.spin_once(peer, timeout_sec=0.01)
        assert subscription.get_publisher_count() == 1
        open_receiver(profile, receiver)
        assert operator_call(endpoints, {'op': 'mode', 'mode': 'autonomous'})['accepted']
        for packet in sample_packets():
            receiver.send(packet.encode())
        profile.tick()
        state = dispatch(profile, coordinator, {'op': 'state'})
        boot = state['fault']
        assert dispatch(
            profile, coordinator, {'op': 'ack', 'epoch': state['gate_epoch'], 'fault_id': boot['fault_id']}
        )['accepted']
        request = {
            'request_id': 'approved-resume',
            'session_id': 'session',
            'gate_epoch': state['gate_epoch'],
            'mode_generation': state['generation'],
            'fault_id': boot['fault_id'],
            'fault_revision': boot['revision'],
            'authorization_id': 'auth',
            'localization_valid': True,
            'valid_until_ns': monotonic_ns() + 1_000_000_000,
        }
        assert dispatch(profile, coordinator, {'op': 'resume', 'request': request}) == {'disposition': 'accepted'}
        now = monotonic_ns()
        receiver.send(f'sample native imu {now} {now} {now} imu_link 0 0 0'.encode())
        profile.tick()
        limit = monotonic() + 0.2
        while not any(event['fault_id'] > boot['fault_id'] for event in events) and monotonic() < limit:
            rclpy.spin_once(peer, timeout_sec=0.01)
        pushed = [event for event in events if event['fault_id'] > boot['fault_id']]
        assert len(pushed) == 1
        peer.destroy_subscription(subscription)
        profile.tick()
        resync = dispatch(profile, coordinator, {'op': 'state'})
        assert resync['pending'] == pushed[0]
        assert 'imu' in resync['pending']['cause']
        assert dispatch(
            profile, coordinator, {'op': 'ack', 'epoch': state['gate_epoch'], 'fault_id': pushed[0]['fault_id']}
        )['accepted']
        assert dispatch(profile, coordinator, {'op': 'state'})['pending'] is None
        for packet in sample_packets():
            receiver.send(packet.encode())
        latest = dispatch(profile, coordinator, {'op': 'state'})
        request.update(
            request_id='another-approved-resume',
            mode_generation=latest['generation'],
            fault_id=latest['fault']['fault_id'],
            fault_revision=latest['fault']['revision'],
        )
        assert dispatch(profile, coordinator, {'op': 'resume', 'request': request}) == {'disposition': 'accepted'}
        now = monotonic_ns()
        receiver.send(f'sample native imu {now} {now} {now} imu_link 0 0 0'.encode())
        profile.tick()
        missed = dispatch(profile, coordinator, {'op': 'state'})['pending']
        assert missed['fault_id'] > pushed[0]['fault_id']
        assert missed not in events
    finally:
        peer.destroy_node()


def test_simulation_profile_refuses_public_runtime_dir(tmp_path):
    from amr_bringup.simulation_profile_node import OperatorRequests

    tmp_path.chmod(0o755)
    with pytest.raises(ValueError, match='private'):
        OperatorRequests(tmp_path / 'operator.sock', os.getuid())


def test_simulation_profile_rejects_invalid_request_without_state_change(endpoints):
    profile, _, _, path = endpoints
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(1)
        peer.connect(str(path))
        peer.send(b'["not a request"]')
        profile.tick()
        assert json.loads(peer.recv(4096)) == {'error': 'invalid request'}
    assert operator_call(endpoints, {'op': 'mode'}) == {'error': 'invalid request'}
    assert operator_call(endpoints, {'op': 'state'})['mode'] == 'manual'


def test_simulation_profile_cli_surfaces_unavailable_endpoint(tmp_path):
    from amr_bringup import simulation_operator

    with pytest.raises(SystemExit) as error:
        simulation_operator.main([str(tmp_path / 'missing.sock'), 'state'])
    assert error.value.code == 1


@pytest.mark.skipif(os.environ.get('AMR_U1_LIVE') != '1', reason='set AMR_U1_LIVE=1 for headless Gazebo integration')
def test_simulation_profile_launches_and_switches_with_live_feedback(tmp_path):
    from amr_bringup.simulation_operator import operate

    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    control = str(directory / 'operator.sock')
    env = {**os.environ, 'GZ_PARTITION': f'u1-launch-test-{os.getpid()}', 'GZ_HOMEDIR': str(directory)}
    with (directory / 'launch.log').open('w') as log:
        with Popen(
            ['ros2', 'launch', 'amr_bringup', 'simulation_profiles.launch.py', f'runtime_dir:={directory}'],
            env=env,
            stdout=log,
            stderr=log,
        ) as launch:
            try:
                state = wait_for_profile(launch, control, operate)
                assert state['mode'] == 'manual'
                assert operate(control, {'op': 'mode', 'mode': 'autonomous'}) == {'accepted': True}
                deadline = monotonic() + 2
                while monotonic() < deadline:
                    state = operate(control, {'op': 'state'})
                    if state['mode'] == 'autonomous':
                        break
                    sleep(0.02)
                assert state['mode'] == 'autonomous' and state['generation'] == 1
                assert state['state'] == 'stopped' and state['fault'] is not None
            finally:
                launch.send_signal(SIGINT)
                try:
                    launch.wait(timeout=8)
                except TimeoutExpired:
                    launch.kill()
                    launch.wait(timeout=5)


def wait_for_profile(launch, control, operate):
    deadline = monotonic() + 14
    last = None
    while monotonic() < deadline and launch.poll() is None:
        try:
            last = operate(control, {'op': 'state'})
            if last['receiver_bound'] and set(last['health'].values()) == {'fresh'}:
                return last
        except (FileNotFoundError, ConnectionRefusedError, ConnectionResetError):
            pass
        sleep(0.05)
    pytest.fail(f'live mode profile never reported ready: {last}')


@pytest.mark.skipif(
    os.environ.get('AMR_U1_LIVE') != '1', reason='set AMR_U1_LIVE=1 for isolated target-laptop Gazebo evidence'
)
def test_simulation_profile_applies_receiver_stop_after_gate_loss(tmp_path):
    """Exercise the actual Gazebo receiver using an isolated gate fixture."""
    directory = tmp_path / 'profile'
    directory.mkdir(mode=0o700)
    path = directory / 'actuator.sock'
    env = {**os.environ, 'GZ_PARTITION': f'u1-test-{os.getpid()}', 'GZ_HOMEDIR': str(directory)}
    module = profile_launch()
    world = Path(get_package_share_directory('amr_simulation')) / 'worlds/indoor.sdf'
    robot = directory / 'robot.urdf'
    robot.write_text(module.robot_description(module.load_hardware(), directory))
    with (directory / 'gazebo.log').open('w') as log:
        sim = Popen(['gz', 'sim', '-s', '-r', '--headless-rendering', str(world)], env=env, stdout=log, stderr=log)
        try:
            run(
                [
                    'ros2',
                    'run',
                    'ros_gz_sim',
                    'create',
                    '-world',
                    'indoor',
                    '-name',
                    'amr',
                    '-file',
                    str(robot),
                    '-x',
                    '-2',
                    '-y',
                    '-2',
                    '-z',
                    '0.01',
                ],
                env=env,
                check=True,
                timeout=25,
                stdout=log,
                stderr=log,
            )
            # Rendering setup can stall the world before the first scan.
            run(
                ['gz', 'topic', '-e', '-t', '/scan', '-n', '1'], env=env, check=True, timeout=25, stdout=log, stderr=log
            )
            exercise_receiver(path)
            exercise_receiver_after_kill(path)
            exercise_profile_replacement(directory, env)
        finally:
            sim.terminate()
            try:
                sim.wait(timeout=10)
            except TimeoutExpired:
                sim.kill()
                sim.wait(timeout=5)


def connect_receiver(path):
    limit = monotonic() + 8
    peer = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    peer.settimeout(1)
    while True:
        try:
            peer.connect(str(path))
            return peer
        except (ConnectionRefusedError, FileNotFoundError):
            if monotonic() >= limit:
                peer.close()
                raise
            sleep(0.02)


def receive_until(peer, predicate):
    limit = monotonic() + 4
    while monotonic() < limit:
        fields = peer.recv(16384).decode().split()
        if not fields:
            break
        if predicate(fields):
            return fields
    pytest.fail('receiver did not report the expected state')


def exercise_receiver(path):
    with connect_receiver(path) as peer:
        peer.send(b'bind first')
        receive_until(peer, lambda packet: packet == ['bound', 'first'])
        streams = set()
        limit = monotonic() + 5
        sequence = 0
        peer.settimeout(0.05)
        while len(streams) < 3 and monotonic() < limit:
            sequence += 1
            peer.send(f'lease first {sequence} {monotonic_ns() + 60_000_000} 0 0'.encode())
            try:
                packet = peer.recv(16384).decode().split()
            except TimeoutError:
                continue
            if packet and packet[0] == 'sample':
                assert 0 < int(packet[5]) <= monotonic_ns()
                streams.add(packet[2])
        assert streams == {'lidar', 'imu', 'wheel_feedback'}
        peer.settimeout(1)
        peer.send(f'lease first {sequence + 1} {monotonic_ns() + 60_000_000} 0.1 0'.encode())
        receive_until(peer, lambda packet: packet[:2] == ['applied', 'motion'])
        gate_loss_ns = monotonic_ns()
        stop = receive_until(peer, lambda packet: packet[:2] == ['applied', 'zero'])
        elapsed_ns = int(stop[2]) - gate_loss_ns
        print(f'stall: injected={gate_loss_ns}, applied_zero={stop[2]}, elapsed_ns={elapsed_ns}')
        assert 0 <= elapsed_ns <= 100_000_000
    with connect_receiver(path) as replacement:
        replacement.send(b'bind replacement')
        receive_until(replacement, lambda packet: packet == ['bound', 'replacement'])
        replacement.send(f'lease first 2 {monotonic_ns() + 60_000_000} 0.1 0'.encode())
        receive_until(replacement, lambda packet: packet[:2] == ['rejected', 'lease'])
    with connect_receiver(path) as old_peer:
        old_peer.send(b'bind first')
        receive_until(old_peer, lambda packet: packet[:2] == ['rejected', 'binding'])


def exercise_receiver_after_kill(path):
    # The child holds the only gate socket and refreshes while the observer
    # waits for real receiver output. SIGKILL closes its descriptor directly.
    child_code = """
import socket
import sys
import time
with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as receiver:
    receiver.connect(sys.argv[1])
    receiver.send(b'bind killed-gate')
    receiver.settimeout(0.02)
    sequence = 0
    while True:
        sequence += 1
        deadline = time.monotonic_ns() + 45_000_000
        receiver.send(f'lease killed-gate {sequence} {deadline} 0.1 0'.encode())
        try:
            packet = receiver.recv(16384)
        except TimeoutError:
            continue
        if packet.startswith(b'applied motion'):
            print('motion', flush=True)
        time.sleep(0.002)
"""
    from subprocess import PIPE
    from select import select

    with Popen([sys.executable, '-c', child_code, str(path)], stdout=PIPE, text=True) as child:
        try:
            ready, _, _ = select([child.stdout], [], [], 5)
            assert ready and child.stdout.readline().strip() == 'motion'
            gate_loss_ns = monotonic_ns()
        finally:
            child.kill()
            child.wait(timeout=2)
    # A new observer can connect after the actuator has stopped.
    sleep(0.1)
    with connect_receiver(path) as replacement:
        replacement.send(b'bind after-kill')
        receive_until(replacement, lambda packet: packet == ['bound', 'after-kill'])
        stop = receive_until(replacement, lambda packet: packet[:2] == ['applied', 'zero'])
        elapsed_ns = int(stop[2]) - gate_loss_ns
        print(f'kill: injected={gate_loss_ns}, applied_zero={stop[2]}, elapsed_ns={elapsed_ns}')
        assert 0 <= elapsed_ns <= 100_000_000


def exercise_profile_replacement(directory, env):
    from amr_bringup.simulation_operator import operate

    executable = Path(get_package_prefix('amr_bringup')) / 'lib/amr_bringup/simulation_profile'
    command = [str(executable), '--ros-args', '-p', f'runtime_dir:={directory}']
    control = str(directory / 'operator.sock')
    log_path = directory / 'replacement.log'
    with log_path.open('w') as log:
        with Popen(command, env=env, stdout=log, stderr=log) as original:
            prior = wait_for_profile(original, control, operate)
            original.kill()
            original.wait(timeout=3)
        assert Path(control).is_socket()
        with Popen(command, env=env, stdout=log, stderr=log) as replacement:
            try:
                current = wait_for_profile(replacement, control, operate)
                assert current['gate_epoch'] != prior['gate_epoch']
                assert current['state'] == 'stopped'
                assert current['fault']['cause'] == 'gate restart'
                assert current['pending'] == current['fault']
            finally:
                replacement.terminate()
                replacement.wait(timeout=5)
