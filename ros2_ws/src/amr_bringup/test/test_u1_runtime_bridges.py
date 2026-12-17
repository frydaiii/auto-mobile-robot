"""TDD unit & integration tests for U1 robot runtime bridges (C-IPC-01, C-IPC-02)."""

import base64
import errno
import json
from math import cos, pi, sin
import os
import socket
import struct
from types import SimpleNamespace
import zlib

import pytest


def _seqpacket_call(path, payload, timeout=1.0):
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(timeout)
        peer.connect(str(path))
        peer.sendall(json.dumps(payload, allow_nan=False).encode('utf-8'))
        return json.loads(peer.recv(16384))


def _stream_call(path, payload, poll_fn, timeout=1.0):
    encoded = json.dumps(payload, allow_nan=False).encode('utf-8')
    frame = struct.pack('!I', len(encoded)) + encoded
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
        peer.settimeout(timeout)
        peer.connect(str(path))
        peer.sendall(frame)
        peer.setblocking(False)
        buf = bytearray()
        expected = None
        for _ in range(200):
            poll_fn()
            try:
                chunk = peer.recv(65536)
                if not chunk:
                    break
                buf.extend(chunk)
            except BlockingIOError:
                pass
            if expected is None and len(buf) >= 4:
                expected = struct.unpack('!I', buf[:4])[0]
            if expected is not None and len(buf) >= 4 + expected:
                return json.loads(bytes(buf[4 : 4 + expected]).decode('utf-8'))
        raise AssertionError('incomplete response from laptop_map.sock')


def test_occupancy_grid_origin_yaw_and_ros_extraction():
    from amr_bringup.laptop_mapping_models import OccupancyGrid
    from amr_bringup.laptop_mapping_node import ros_occupancy_grid_to_model

    default_grid = OccupancyGrid(
        map_id='m1',
        frame_id='map',
        width=2,
        height=2,
        resolution=0.05,
        origin=(-1.0, -2.0),
        cells=(-1, 0, 100, 0),
    )
    assert default_grid.origin_yaw == 0.0

    with pytest.raises(ValueError, match='origin_yaw'):
        OccupancyGrid(
            map_id='m1',
            frame_id='map',
            width=2,
            height=2,
            resolution=0.05,
            origin=(0.0, 0.0),
            cells=(0, 0, 0, 0),
            origin_yaw=float('nan'),
        )

    yaw = 0.5
    fake_msg = SimpleNamespace(
        header=SimpleNamespace(frame_id='map'),
        info=SimpleNamespace(
            width=2,
            height=1,
            resolution=0.05,
            origin=SimpleNamespace(
                position=SimpleNamespace(x=1.5, y=-0.5),
                orientation=SimpleNamespace(x=0.0, y=0.0, z=sin(0.5 * yaw), w=cos(0.5 * yaw)),
            ),
        ),
        data=[0, 100],
    )
    converted = ros_occupancy_grid_to_model('m2', fake_msg)
    assert converted.origin == (1.5, -0.5)
    assert converted.origin_yaw == pytest.approx(yaw, abs=1e-6)


def test_session_origin_immutable_across_checkpoints_and_can_resume_and_all_phase_pause(tmp_path):
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import LaptopMappingService
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt'
    runtime_dir.mkdir(mode=0o700)
    now = [1_000_000_000]
    adapter = RobotObservations('sim-u1', clock=lambda: now[0])
    gate = SimulationModeGate(adapter, clock=lambda: now[0], epoch='gate-u1')
    seq = [0]

    def push(left_pos=0.0, right_pos=0.0, vel=0.0):
        seq[0] += 1
        s = seq[0]
        adapter.accept(
            Observation(
                adapter.epoch,
                'wheel_feedback',
                s,
                now[0],
                'base_link',
                WheelFeedback(left_pos, right_pos, vel, vel),
                now[0],
            )
        )
        adapter.accept(
            Observation(adapter.epoch, 'imu', s, now[0], 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now[0])
        )
        adapter.accept(
            Observation(
                adapter.epoch, 'lidar', s, now[0], 'lidar_link', Lidar(-pi, pi / 4.0, 0.15, 3.0, (1.5,) * 8), now[0]
            )
        )

    push()
    assert gate.request_mode('autonomous')
    now[0] += 10_000_000
    push()
    assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample)

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps',
        clock=lambda: now[0],
        gate=gate,
        backend=SlamToolboxBackendAdapter(width=40, height=40, resolution=0.1),
    ) as svc:
        # BR1.1 & BR1.4: deterministic No Map Loaded startup + safe visualization_snapshot()
        snap0 = svc.status_snapshot()
        assert snap0['sessionId'] == 'none'
        assert snap0['mapId'] == 'none'
        assert snap0['sessionOrigin'] == 'none'
        assert snap0['canResume'] is False
        assert snap0['mapRevision'] == 0
        assert snap0['pose'] is None
        assert snap0['poseValid'] is False
        viz0 = svc.visualization_snapshot()
        assert viz0['hasMap'] is False
        assert viz0['mapId'] == 'none'
        assert viz0['occupancy'] == []
        assert viz0['pose'] is None
        assert viz0['poseValidity'] is False

        # BR1.3: create-map sets sessionOrigin='created' and stays 'created' after 20s checkpoint
        assert (
            svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'Floor1'})[
                'disposition'
            ]
            == 'accepted'
        )
        svc.backend.select_new_map(svc.status_snapshot()['mapId'], origin=(-2.0, -2.0))
        assert svc.status_snapshot()['sessionOrigin'] == 'created'
        assert svc.status_snapshot()['mapRevision'] >= 1
        assert svc.status_snapshot()['canResume'] is False

        assert svc.handle_operator_payload({'requestId': 'c2', 'command': 'start'})['disposition'] == 'accepted'
        for step in range(84):
            now[0] += 250_000_000
            push(left_pos=0.02 * step, right_pos=0.02 * step, vel=0.0)
            svc.step_once()
        snap_ckpt = svc.status_snapshot()
        assert snap_ckpt['lastCommittedVersionId'] is not None
        assert snap_ckpt['sessionOrigin'] == 'created'

        # BR1.7: C-IPC-01 pause -> saving -> paused -> idempotent pause -> canResume=True
        pause_resp = svc.handle_operator_payload({'op': 'pause'})
        assert pause_resp['ok'] is True
        assert pause_resp['phase'] == 'saving'
        # Idempotent pause during saving does not corrupt pending save.
        pause_again = svc.handle_operator_payload({'op': 'pause'})
        assert pause_again['ok'] is True
        assert pause_again['phase'] == 'saving'
        svc.step_once()
        snap_paused = svc.status_snapshot()
        assert snap_paused['phase'] == 'paused'
        assert snap_paused['canResume'] is True
        # Idempotent pause while already paused.
        pause_paused = svc.handle_operator_payload({'op': 'pause'})
        assert pause_paused['ok'] is True
        assert pause_paused['phase'] == 'paused'

        # C-IPC-01 status on laptop_status.sock returns top-level ok + additive fields (< 1 KiB)
        status_ipc = svc.handle_readonly_payload({'op': 'status'})
        assert status_ipc['ok'] is True
        assert status_ipc['sessionOrigin'] == 'created'
        assert status_ipc['canResume'] is True
        assert status_ipc['mapMonotonicNs'] > 0
        assert len(json.dumps(status_ipc).encode('utf-8')) < 1024

        # C-IPC-01 resume resumes cleanly back to running
        resume_resp = svc.handle_operator_payload({'op': 'resume'})
        assert resume_resp['ok'] is True
        assert resume_resp['phase'] == 'running'

        # Stop -> select-map sets sessionOrigin='selected' and poseValid=False until localized
        assert svc.handle_operator_payload({'requestId': 's1', 'command': 'stop'})['disposition'] == 'accepted'
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'stopped'
        assert svc.status_snapshot()['canResume'] is False
        # Pause on stopped is an accepted no-op keeping phase='stopped'
        assert svc.handle_operator_payload({'op': 'pause'}) == {
            'ok': True,
            'phase': 'stopped',
            'reason': None,
        }
        map_id = svc.status_snapshot()['mapId']
        assert (
            svc.handle_operator_payload({'requestId': 'sel1', 'command': 'select-map', 'mapSelector': map_id})[
                'disposition'
            ]
            == 'accepted'
        )
        snap_sel = svc.status_snapshot()
        assert snap_sel['sessionOrigin'] == 'selected'
        assert snap_sel['mapMonotonicNs'] > 0
        assert snap_sel['pose'] is None
        assert snap_sel['poseValid'] is False


def test_passive_pose_updates_during_paused_manual_without_mutating_map_and_respects_ttl(tmp_path):
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import LaptopMappingService
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt_pose'
    runtime_dir.mkdir(mode=0o700)
    now = [2_000_000_000]
    adapter = RobotObservations('sim-pose', clock=lambda: now[0])
    gate = SimulationModeGate(adapter, clock=lambda: now[0], epoch='gate-pose')
    seq = [0]

    def push(left_pos=0.0, right_pos=0.0, vel=0.0, ranges=(1.5,) * 8):
        seq[0] += 1
        s = seq[0]
        adapter.accept(
            Observation(
                adapter.epoch,
                'wheel_feedback',
                s,
                now[0],
                'base_link',
                WheelFeedback(left_pos, right_pos, vel, vel),
                now[0],
            )
        )
        adapter.accept(
            Observation(adapter.epoch, 'imu', s, now[0], 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now[0])
        )
        adapter.accept(
            Observation(
                adapter.epoch, 'lidar', s, now[0], 'lidar_link', Lidar(-pi, pi / 4.0, 0.15, 3.0, ranges), now[0]
            )
        )

    push()
    assert gate.request_mode('autonomous')
    now[0] += 10_000_000
    push()
    assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample)

    backend = SlamToolboxBackendAdapter(width=20, height=20, resolution=0.1)
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_pose',
        clock=lambda: now[0],
        gate=gate,
        backend=backend,
    ) as svc:
        svc.handle_operator_payload({'requestId': 'm1', 'command': 'create-map', 'mapSelector': 'Hall'})
        map_id = svc.status_snapshot()['mapId']
        backend.apply_observation(
            map_id=map_id,
            pose=PoseEstimate('map', 0.2, 0.1, 0.0, True, now[0]),
            free_cells=[(2, 1)],
            occupied_cells=[(5, 5)],
            observed_at_ns=now[0],
        )
        svc.handle_operator_payload({'requestId': 'p1', 'command': 'pause'})
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'paused'

        cells_before = backend.live_map(map_id).occupancy.cells
        rev_before = svc.status_snapshot()['mapRevision']

        # Move robot via wheel_feedback while paused (manual driving): pose MUST update, map MUST NOT mutate!
        now[0] += 50_000_000
        push(left_pos=0.0, right_pos=0.0, vel=0.0, ranges=(0.4,) * 8)
        svc.step_once()
        t_first = svc.status_snapshot()['poseMonotonicNs']
        assert t_first == now[0]

        now[0] += 100_000_000
        push(left_pos=2.0, right_pos=2.0, vel=1.0, ranges=(0.4,) * 8)
        svc.step_once()
        snap_moved = svc.status_snapshot()
        assert snap_moved['poseValid'] is True
        assert snap_moved['pose']['x'] > 0.25
        assert snap_moved['poseMonotonicNs'] == now[0]
        assert backend.live_map(map_id).occupancy.cells == cells_before
        assert snap_moved['mapRevision'] == rev_before

        # Tick without any new sensor sample: poseMonotonicNs MUST NOT advance to fake 0 ms staleness!
        t_moved = snap_moved['poseMonotonicNs']
        now[0] += 50_000_000
        svc.step_once()
        assert svc.status_snapshot()['poseMonotonicNs'] == t_moved

        # visualization_snapshot() carries origin {x, y, yaw} and passive live pose
        viz = svc.visualization_snapshot()
        assert viz['origin'] == {'x': 0.0, 'y': 0.0, 'yaw': 0.0}
        assert viz['poseValidity'] is True
        assert viz['pose']['x'] == pytest.approx(snap_moved['pose']['x'])


def test_streamed_map_socket_and_emsgsize_safety(tmp_path):
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import LaptopMappingService, StreamedMapServer
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.simulation_profile_node import send_result

    # EMSGSIZE must never crash send_result()
    class OversizedPeer:
        def send(self, _data):
            raise OSError(errno.EMSGSIZE, 'Message too long')

    send_result(OversizedPeer(), {'ok': True})

    runtime_dir = tmp_path / 'rt_map'
    runtime_dir.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()

    backend = SlamToolboxBackendAdapter(width=40, height=40, resolution=0.05)
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_stream',
        clock=lambda: fixture.now_ns,
        backend=backend,
    ) as svc:
        map_sock = runtime_dir / 'laptop_map.sock'
        assert map_sock.is_socket()

        # No Map Loaded returns hasMap=False cleanly
        resp0 = _stream_call(map_sock, {'op': 'map_snapshot', 'knownRevision': 0}, svc.poll_operator)
        assert resp0 == {'ok': True, 'hasMap': False, 'mapRevision': 0}

        # Create map and populate cells
        svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'Lab'})
        map_id = svc.status_snapshot()['mapId']
        backend.apply_observation(
            map_id=map_id,
            pose=PoseEstimate('map', 0.2, 0.2, 0.0, True, fixture.now_ns),
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(3, 3)],
            observed_at_ns=fixture.now_ns,
        )
        svc.step_once()

        resp1 = _stream_call(map_sock, {'op': 'map_snapshot', 'knownRevision': 0}, svc.poll_operator)
        assert resp1['ok'] is True
        assert resp1['hasMap'] is True
        assert resp1['width'] == 40 and resp1['height'] == 40
        assert resp1['origin'] == {'x': 0.0, 'y': 0.0, 'yaw': 0.0}
        assert resp1['encoding'] == 'zlib-i8-base64'
        raw = zlib.decompress(base64.b64decode(resp1['occupancyZlibBase64']))
        assert len(raw) == 40 * 40
        cells = struct.unpack(f'{len(raw)}b', raw)
        assert cells[1 * 40 + 1] == 0
        assert cells[3 * 40 + 3] == 100
        assert cells[0] == -1

        # Matching knownRevision short-circuits with unchanged=True
        resp2 = _stream_call(
            map_sock,
            {'op': 'map_snapshot', 'knownRevision': resp1['mapRevision']},
            svc.poll_operator,
        )
        assert resp2 == {
            'ok': True,
            'hasMap': True,
            'unchanged': True,
            'mapRevision': resp1['mapRevision'],
        }

        # Oversized request header (> 4 KiB) is rejected immediately without crashing
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as bad:
            bad.settimeout(1.0)
            bad.connect(str(map_sock))
            bad.sendall(struct.pack('!I', 8192))
            for _ in range(20):
                svc.poll_operator()
            # Server remains healthy for subsequent valid requests
        resp3 = _stream_call(map_sock, {'op': 'unknown'}, svc.poll_operator)
        assert resp3['ok'] is False

    # Socket unlinked cleanly after close()
    assert not map_sock.exists()

    # Unauthorized UID rejected on StreamedMapServer
    unauth_path = runtime_dir / 'unauth_map.sock'
    with StreamedMapServer(unauth_path, os.getuid() + 1) as srv:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
            peer.settimeout(1.0)
            peer.connect(str(unauth_path))
            srv.poll(lambda _req: {'ok': True})
            assert peer.recv(1024) == b''


def test_simulation_mode_gate_startup_grace_and_init_autonomous():
    from amr_bringup.simulation_adapter import RobotObservations
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    now = [1_000_000_000]
    obs = RobotObservations('unbound', clock=lambda: now[0])
    gate = SimulationModeGate(obs, clock=lambda: now[0], epoch='gate-start', defer_startup_inhibit=True)
    # Pre-sensor startup in autonomous mode must not spuriously inhibit while Gazebo starts.
    assert gate.init_autonomous() is True
    assert gate.mode == 'autonomous'
    assert gate.snapshot().state == 'stopped'
    assert gate.snapshot().fault is None
    assert gate.output() == (0.0, 0.0)
    assert gate.transition_state == 'idle'

    # Once fresh samples arrive and then go stale, real fault MUST latch and init_autonomous MUST NOT clear it.
    fixture = SimulationFixture()
    fixture.refresh()
    gate2 = SimulationModeGate(
        fixture.adapter,
        clock=lambda: fixture.now_ns,
        epoch='gate-real',
        defer_startup_inhibit=True,
    )
    assert gate2.init_autonomous() is True
    gate2.advance(fixture.now_ns)
    fixture.advance(0.6)
    gate2.advance(fixture.now_ns)
    assert gate2.snapshot().state == 'inhibited'
    assert gate2.snapshot().fault is not None
    fixture.refresh()
    assert gate2.init_autonomous() is False
    assert gate2.snapshot().state == 'inhibited'


def test_simulation_profile_c_ipc_02_state_mode_drive_stop_and_inhibit_truth_table(tmp_path):
    from time import monotonic_ns
    import rclpy
    from amr_bringup.simulation_profile_node import SimulationProfile

    directory = tmp_path / 'sim_rt'
    directory.mkdir(mode=0o700)
    native_server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    native_server.bind(str(directory / 'actuator.sock'))
    native_server.listen()
    coordinator, coordinator_node = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    coordinator.settimeout(1.0)
    rclpy.init(
        args=[
            '--ros-args',
            '-p',
            f'runtime_dir:={directory}',
            '-p',
            'require_bumpers:=false',
            '-p',
            'startup_mode:=autonomous',
        ]
    )
    profile = None
    try:
        profile = SimulationProfile(coordinator_node)
        profile.tick()
        with native_server.accept()[0] as receiver:
            receiver.settimeout(1.0)
            assert receiver.recv(4096).decode() == f'bind {profile.gate.epoch}'

            def op_call(req):
                with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
                    peer.settimeout(1.0)
                    peer.connect(str(directory / 'operator.sock'))
                    peer.send(json.dumps(req).encode('utf-8'))
                    profile.tick()
                    return json.loads(peer.recv(16384))

            # Before receiver bound: hardwareInhibited is True with clear faultReason
            st0 = op_call({'op': 'state'})
            assert st0['ok'] is True
            assert st0['profile'] == 'simulation'
            assert st0['mode'] == 'autonomous'
            assert st0['gateEpoch'] == profile.gate.epoch
            assert st0['hardwareInhibited'] is True
            assert st0['hardware_inhibited'] is True
            assert st0['linearVelocityMps'] is None
            assert st0['stationary'] is False

            # Bind receiver + send stationary samples
            receiver.send(f'bound {profile.gate.epoch}'.encode())
            receiver.send(b'epoch native')
            t = monotonic_ns()
            receiver.send(f'sample native lidar {t} {t} {t} lidar_link 0 0.1 0.15 3 1 unknown'.encode())
            receiver.send(f'sample native imu {t} {t} {t} imu_link 0 0 0 0 0 9.81'.encode())
            receiver.send(f'sample native wheel_feedback {t} {t} {t} base_link 0 0 0 0'.encode())
            profile.tick()

            st1 = op_call({'op': 'state'})
            assert st1['hardwareInhibited'] is False
            assert st1['faultReason'] is None
            assert st1['stationary'] is True
            assert st1['linearVelocityMps'] == pytest.approx(0.0)
            assert st1['angularVelocityRadps'] == pytest.approx(0.0)
            assert st1['transitionState'] == 'idle'

            # C-IPC-02 mode switch to manual returns ok, accepted, transitionState
            m_resp = op_call({'op': 'mode', 'mode': 'manual', 'protocol': 'c-ipc-02'})
            assert m_resp['ok'] is True
            assert m_resp['accepted'] is True
            assert m_resp['transitionState'] == 'transitioning'

            # Confirm stationary wheel_feedback finishes transition to manual
            t2 = monotonic_ns()
            receiver.send(f'sample native lidar {t2} {t2} {t2} lidar_link 0 0.1 0.15 3 1 unknown'.encode())
            receiver.send(f'sample native imu {t2} {t2} {t2} imu_link 0 0 0 0 0 9.81'.encode())
            receiver.send(f'sample native wheel_feedback {t2} {t2} {t2} base_link 0 0 0 0'.encode())
            profile.tick()
            st2 = op_call({'op': 'state'})
            assert st2['mode'] == 'manual'
            assert st2['transitionState'] == 'idle'

            # Flat C-IPC-02 drive clamps excess linear/angular via CommandGate
            d_resp = op_call(
                {
                    'op': 'drive',
                    'seq': 1,
                    'linearMps': 0.5,
                    'angularRadps': 0.0,
                    'leaseDurationMs': 200,
                    'gateEpoch': st2['gateEpoch'],
                    'modeGeneration': st2['modeGeneration'],
                }
            )
            assert d_resp['ok'] is True
            assert d_resp['accepted'] is True
            assert d_resp['clampedLinearMps'] == pytest.approx(0.15)
            assert d_resp['clampedAngularRadps'] == pytest.approx(0.0)

            # Wrong gateEpoch and stale/duplicate seq rejected without zeroing active velocity
            bad_epoch = op_call(
                {
                    'op': 'drive',
                    'seq': 2,
                    'linearMps': 0.1,
                    'angularRadps': 0.0,
                    'leaseDurationMs': 200,
                    'gateEpoch': 'wrong-epoch',
                    'modeGeneration': st2['modeGeneration'],
                }
            )
            assert bad_epoch['accepted'] is False
            stale_seq = op_call(
                {
                    'op': 'drive',
                    'seq': 1,
                    'linearMps': 0.05,
                    'angularRadps': 0.0,
                    'leaseDurationMs': 200,
                    'gateEpoch': st2['gateEpoch'],
                    'modeGeneration': st2['modeGeneration'],
                }
            )
            assert stale_seq['accepted'] is False
            assert profile.gate.output() == pytest.approx((0.15, 0.0))
            assert profile._limiter.output(monotonic_ns() / 1e9) == pytest.approx((0.15, 0.0))

            # C-IPC-02 stop returns ok, accepted, stopped
            stop_resp = op_call({'op': 'stop', 'reason': 'release'})
            assert stop_resp == {'ok': True, 'accepted': True, 'stopped': True, 'reason': None}
            assert profile.gate.output() == (0.0, 0.0)

            # init_autonomous switches cleanly back when stationary
            init_resp = op_call({'op': 'init_autonomous'})
            assert init_resp['ok'] is True
            assert init_resp['mode'] == 'autonomous'
    finally:
        if profile is not None:
            profile.destroy_node()
        rclpy.try_shutdown()
        coordinator.close()
        coordinator_node.close()
        native_server.close()


def test_physical_motion_gate_supervised_manual_c3_timing_zero_stop_and_clear_inhibit(tmp_path):
    from struct import Struct
    from amr_bringup.physical_link import HEALTH, Kind
    from amr_bringup.physical_robot_adapter import (
        DRIVE_NS,
        MANUAL_LOCAL_LEASE_NS,
        PhysicalMotionGate,
    )
    from test_u3_physical_adapter import CONTROLLER, KEY, start

    log_path = tmp_path / 'physical_manual.log'
    now, peer, adapter = start(log_path=log_path)
    try:

        def push_stationary(seq_num, wl=0.0, wr=0.0):
            peer.health(now[0])
            for sector in range(2):
                peer.post(
                    Kind.OBSERVATION,
                    seq_num,
                    Struct('!BQIBB180H').pack(1, now[0], seq_num, sector, 2, *([1000] * 180)),
                )
            peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ4f').pack(2, now[0], 0.0, 0.0, wl, wr))
            peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ6f').pack(3, now[0], 0.0, 0.0, 0.0, 0.0, 0.0, 9.81))
            adapter.poll()

        push_stationary(1)
        gate = PhysicalMotionGate(adapter, clock=lambda: now[0])
        assert gate.mode == 'autonomous'
        assert gate.output() == (0.0, 0.0)
        assert MANUAL_LOCAL_LEASE_NS == 180_000_000

        # Request stationary switch to manual
        assert gate.request_mode('manual') is True
        assert gate.transition_state == 'transitioning'
        now[0] += 10_000_000
        push_stationary(2, wl=0.0, wr=0.0)
        assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample) is True
        assert gate.mode == 'manual'
        assert gate.snapshot().fault is None

        # First manual drive mints fresh auth_id -> DRIVE_PERMISSION (waiting_for_permission RTT)
        peer.respond = False
        r1 = gate.admit_manual_drive(seq=1, linear_mps=0.5, angular_radps=0.0, lease_duration_ms=200)
        assert r1['accepted'] is True
        assert r1['clampedLinearMps'] == pytest.approx(0.15)
        assert r1['reason'] == 'waiting_for_permission'
        assert peer.outbound[-1] == Kind.DRIVE_PERMISSION

        # If client drops during ManualWaitingPermission, <= 180 ms local expiry fires explicit C3 STOP!
        now[0] += 181_000_000
        push_stationary(3)
        gate.advance(now[0])
        assert Kind.STOP in peer.outbound
        assert gate.snapshot().state == 'stopped'

        # Re-enable peer ACKs: next manual press mints a FRESH authorization_id and drives with full 250ms valid_until
        peer.respond = True
        r2 = gate.admit_manual_drive(seq=2, linear_mps=0.2, angular_radps=0.0, lease_duration_ms=120)
        assert r2['accepted'] is True
        adapter.poll()  # Receive DRIVE_PERMISSION ACK
        r3 = gate.admit_manual_drive(seq=3, linear_mps=0.2, angular_radps=0.0, lease_duration_ms=120)
        assert r3['accepted'] is True
        assert r3['clampedLinearMps'] == pytest.approx(0.15)
        assert peer.outbound[-1] == Kind.DRIVE
        # On-wire DRIVE valid_until MUST stay at full 250 ms margin (now + DRIVE_NS), NOT 120 ms!
        assert peer.last_drive[-1] == now[0] + DRIVE_NS - adapter._offset

        # Local lease expiry from ManualForwarding emits 'manual drive lease expired' and C3 STOP
        stops_before_exp = peer.outbound.count(Kind.STOP)
        now[0] += 130_000_000
        gate.advance(now[0])
        assert peer.outbound.count(Kind.STOP) == stops_before_exp + 1
        assert 'manual drive lease expired' in log_path.read_text(encoding='utf-8')

        # Re-establish healthy sample after expiry, then verify zero-velocity drive(0, 0) sends STOP
        push_stationary(3)
        r3b = gate.admit_manual_drive(seq=4, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=180)
        assert r3b['accepted'] is True
        adapter.poll()
        stops_before = peer.outbound.count(Kind.STOP)
        drives_before = peer.outbound.count(Kind.DRIVE)
        r_zero = gate.admit_manual_drive(seq=5, linear_mps=0.0, angular_radps=0.0, lease_duration_ms=180)
        assert r_zero['accepted'] is True
        assert peer.outbound.count(Kind.STOP) == stops_before + 1
        assert peer.outbound.count(Kind.DRIVE) == drives_before

        # Continuous _check_inputs() in manual mode inhibits on stale sensors -> explicit clear_inhibit recovers
        now[0] += 300_000_000
        gate.advance(now[0])
        assert gate.snapshot().state == 'inhibited'
        # Refresh healthy stationary inputs: must NOT auto-clear silently
        push_stationary(4)
        gate.advance(now[0])
        assert gate.snapshot().state == 'inhibited'
        assert gate.clear_inhibit() is True
        assert gate.snapshot().state == 'stopped'
        assert gate.snapshot().fault is None

        # CONTROLLER_OUTPUT_FAULT cannot be cleared by clear_inhibit
        peer.post(Kind.HEALTH, peer.last_health + 1, HEALTH.pack(now[0], CONTROLLER, 1, 1, 1, 2, 4))
        adapter.poll()
        gate.advance(now[0])
        assert gate.snapshot().state == 'inhibited'
        assert gate.clear_inhibit() is False

        # Logs contain transition events and ZERO robot.psk secret bytes/hex
        log_text = log_path.read_text(encoding='utf-8')
        assert KEY.hex() not in log_text
    finally:
        adapter.close()


def test_physical_runtime_operator_socket_secret_isolation_and_cleanup(tmp_path):
    from struct import Struct
    import rclpy
    from amr_bringup.physical_link import Kind
    from amr_bringup.physical_mapping_node import PhysicalRuntime, compose
    from test_u3_physical_adapter import KEY, start

    now, peer, adapter = start()
    runtime_dir = tmp_path / 'phys_rt'
    runtime_dir.mkdir(mode=0o700)
    map_root = tmp_path / 'phys_maps'
    map_root.mkdir(mode=0o700)

    def push_stationary(seq_num):
        peer.health(now[0])
        for sector in range(2):
            peer.post(
                Kind.OBSERVATION,
                seq_num,
                Struct('!BQIBB180H').pack(1, now[0], seq_num, sector, 2, *([1000] * 180)),
            )
        peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ4f').pack(2, now[0], 0.0, 0.0, 0.0, 0.0))
        peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ6f').pack(3, now[0], 0.0, 0.0, 0.0, 0.0, 0.0, 9.81))
        adapter.poll()

    push_stationary(1)
    rclpy.init(args=[])
    node = None
    try:
        with compose(adapter, runtime_dir, map_root, clock=lambda: now[0]) as service:
            node = PhysicalRuntime(adapter, service, runtime_dir=runtime_dir, clock=lambda: now[0])
            sock_path = runtime_dir / 'physical_operator.sock'
            assert sock_path.is_socket()

            def call_phys(req):
                with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
                    client.settimeout(1.0)
                    client.connect(str(sock_path))
                    client.send(json.dumps(req).encode('utf-8'))
                    node.poll()
                    return json.loads(client.recv(16384))

            st = call_phys({'op': 'state'})
            assert st['ok'] is True
            assert st['profile'] == 'physical'
            assert st['mode'] == 'autonomous'
            assert st['stationary'] is True
            assert KEY.hex() not in json.dumps(st)

            # Switch to manual via physical_operator.sock; poll() calls confirm_stationary()!
            m_resp = call_phys({'op': 'mode', 'mode': 'manual'})
            assert m_resp['ok'] is True
            assert m_resp['accepted'] is True
            assert m_resp['transitionState'] == 'transitioning'

            now[0] += 10_000_000
            push_stationary(2)
            node.poll()
            st_manual = call_phys({'op': 'state'})
            assert st_manual['mode'] == 'manual'
            assert st_manual['transitionState'] == 'idle'

            # Drive & explicit stop over physical_operator.sock
            d_resp = call_phys({'op': 'drive', 'seq': 1, 'linearMps': 0.1, 'angularRadps': 0.0, 'leaseDurationMs': 180})
            assert d_resp['ok'] is True and d_resp['accepted'] is True
            stop_resp = call_phys({'op': 'stop', 'reason': 'release'})
            assert stop_resp == {'ok': True, 'accepted': True, 'stopped': True, 'reason': None}

            node.destroy_node()
            node = None
            assert not sock_path.exists()
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()


def test_physical_manual_lease_with_real_cpp_controller_fixture():
    """End-to-end loopback test against native C++ RobotController (controller.hpp): zero watchdog/window faults."""
    from pathlib import Path
    import select
    import subprocess
    from time import monotonic, monotonic_ns, sleep
    from amr_bringup.physical_mapping_node import wait_for_link
    from amr_bringup.physical_robot_adapter import PhysicalMotionGate, PhysicalRobotAdapter
    from test_u3_physical_integration import KEY, LoopbackTransport

    peer_bin = Path(__file__).resolve().parents[4] / 'firmware/esp32_robot_controller/build/host/u3_robot_fixture'
    assert peer_bin.is_file(), 'Build firmware host CMake targets first'
    udp = LoopbackTransport()
    with subprocess.Popen([peer_bin, str(udp.socket.getsockname()[1])], stdout=subprocess.PIPE) as proc:
        try:
            assert select.select([proc.stdout], [], [], 3)[0]
            ready, port, _ = proc.stdout.readline().split()
            assert ready == b'READY'
            udp.socket.connect(('127.0.0.1', int(port)))
            adapter = PhysicalRobotAdapter(KEY, 'laptop', udp)
            try:
                wait_for_link(adapter)
                end = monotonic() + 1.0
                while monotonic() < end and not adapter.required_fresh():
                    adapter.poll()
                    sleep(0.002)
                assert adapter.required_fresh()

                gate = PhysicalMotionGate(adapter)
                assert gate.request_mode('manual') is True
                end = monotonic() + 1.0
                while monotonic() < end and gate.mode != 'manual':
                    adapter.poll()
                    wh = adapter.health()['wheel_feedback']
                    if wh.status == 'fresh' and wh.sample is not None:
                        gate.confirm_stationary(wh.sample)
                    sleep(0.002)
                assert gate.mode == 'manual'

                # Press 1: mint fresh authorization_id -> wait for C3 ACK -> send DRIVE -> let <=180ms lease expire!
                res1 = gate.admit_manual_drive(seq=1, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=150)
                assert res1['accepted'] is True
                end = monotonic() + 0.5
                while monotonic() < end and adapter.waiting_for_permission:
                    adapter.poll()
                    sleep(0.002)
                assert not adapter.waiting_for_permission
                res2 = gate.admit_manual_drive(seq=2, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=150)
                assert res2['accepted'] is True

                # Wait 220 ms polling adapter & gate.advance() -> local 150ms lease sends C3 STOP BEFORE 250ms watchdog!
                stop_end = monotonic() + 0.25
                while monotonic() < stop_end:
                    adapter.poll()
                    gate.advance(monotonic_ns())
                    sleep(0.005)
                assert adapter.controller_fault == ''
                assert gate.snapshot().fault is None

                # Press 2 after clean stop: mints fresh authorization_id and succeeds cleanly with zero Fault!
                res3 = gate.admit_manual_drive(seq=3, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=150)
                assert res3['accepted'] is True
                end = monotonic() + 0.5
                while monotonic() < end and adapter.waiting_for_permission:
                    adapter.poll()
                    sleep(0.002)
                assert not adapter.waiting_for_permission
                res4 = gate.admit_manual_drive(seq=4, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=150)
                assert res4['accepted'] is True
                gate.stop()
                sleep(0.05)
                adapter.poll()
                assert adapter.controller_fault == ''
            finally:
                adapter.close()
        finally:
            proc.terminate()
            proc.wait(timeout=3)


def test_u1_edge_cases_streamed_map_server_ros_live_pose_and_ipc_rejections(tmp_path):
    from amr_bringup.laptop_mapping_node import (
        LaptopMappingService,
        RosSlamBridge,
        StreamedMapServer,
    )
    from amr_bringup.simulation_fixture import SimulationFixture

    rt = tmp_path / 'rt_edge'
    rt.mkdir(mode=0o700)

    # StreamedMapServer: stale socket reclaim, non-socket refusal, live-listener refusal, bad JSON, peer timeout
    sock_path = rt / 'stale_map.sock'
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as legacy:
        legacy.bind(str(sock_path))
        legacy.listen(1)
        with pytest.raises(FileExistsError, match='already has a listener'):
            StreamedMapServer(sock_path, os.getuid())
    # Closed legacy socket is reclaimed cleanly
    now = [10_000_000_000]
    with StreamedMapServer(sock_path, os.getuid(), clock=lambda: now[0]) as srv:
        # Malformed JSON & non-dict JSON return structured error without crashing
        for raw_body in (b'{not-json', b'[1,2,3]'):
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as peer:
                peer.settimeout(1.0)
                peer.connect(str(sock_path))
                peer.sendall(struct.pack('!I', len(raw_body)) + raw_body)
                for _ in range(10):
                    srv.poll(lambda _req: {'ok': True})
                hdr = peer.recv(4)
                assert len(hdr) == 4
                resp = json.loads(peer.recv(struct.unpack('!I', hdr)[0]).decode('utf-8'))
                assert resp['ok'] is False

        # Idle peer evicted cleanly after 1.0 s deadline
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sleeper:
            sleeper.settimeout(1.0)
            sleeper.connect(str(sock_path))
            srv.poll(lambda _req: {'ok': True})
            assert len(srv.peers) == 1
            now[0] += 1_500_000_000
            srv.poll(lambda _req: {'ok': True})
            assert len(srv.peers) == 0

    # Non-socket file at path raises FileExistsError
    sock_path.write_text('keep', encoding='utf-8')
    with pytest.raises(FileExistsError, match='not an owned socket'):
        StreamedMapServer(sock_path, os.getuid())

    # Oversized response frame hits response-too-large guard cleanly
    too_big = StreamedMapServer._encode_frame(b'x' * (8 * 1024 * 1024 + 10))
    assert b'response too large' in too_big

    # RosSlamBridge.latest_live_pose() respects 500 ms TTL without needing /map
    bridge = object.__new__(RosSlamBridge)
    bridge._has_map_tf = False
    bridge._last_odom_ns = 0
    bridge._last_map_tf_ns = 0
    bridge._map_to_odom = (1.0, 2.0, 0.0)
    bridge._last_odom = (0.5, -0.5, 0.2)
    assert bridge.latest_live_pose('map', 1_000_000_000) is None
    bridge._has_map_tf = True
    bridge._last_odom_ns = 900_000_000
    bridge._last_map_tf_ns = 950_000_000
    fresh_pose = bridge.latest_live_pose('map', 1_000_000_000)
    assert fresh_pose is not None and fresh_pose.valid is True
    assert fresh_pose.x == pytest.approx(1.5)
    assert fresh_pose.y == pytest.approx(1.5)
    assert fresh_pose.observed_at_ns == 950_000_000
    assert bridge.latest_live_pose('map', 2_000_000_000) is None

    # C-IPC-01 unsupported ops on laptop_status.sock and laptop_operator.sock
    rt2 = tmp_path / 'rt_ops'
    rt2.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=rt2,
        map_root=tmp_path / 'maps_ops',
        clock=lambda: fixture.now_ns,
    ) as svc:
        assert svc.handle_readonly_payload({'op': 'pause'})['ok'] is False
        assert svc.handle_operator_payload({'op': 'status'})['ok'] is True
        assert svc.handle_operator_payload({'op': 'bogus'})['ok'] is False
        # Calling handle_map_snapshot twice on same revision exercises cache hit branch
        svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'CacheTest'})
        f1 = svc.handle_map_snapshot({'op': 'map_snapshot', 'knownRevision': 0})
        f2 = svc.handle_map_snapshot({'op': 'map_snapshot', 'knownRevision': 0})
        assert isinstance(f1, bytes) and f1 == f2


def test_u1_edge_cases_physical_gate_and_runtime_rejections(tmp_path):
    from struct import Struct
    import rclpy
    from amr_bringup.physical_link import Kind
    from amr_bringup.physical_mapping_node import PhysicalRuntime, compose
    from amr_bringup.physical_robot_adapter import PhysicalMotionGate
    from test_u3_physical_adapter import start

    now, peer, adapter = start()
    rt = tmp_path / 'phys_edge'
    rt.mkdir(mode=0o700)
    maps = tmp_path / 'phys_edge_maps'
    maps.mkdir(mode=0o700)

    def push(seq_num, wl=0.0, wr=0.0):
        peer.health(now[0])
        for sector in range(2):
            peer.post(
                Kind.OBSERVATION,
                seq_num,
                Struct('!BQIBB180H').pack(1, now[0], seq_num, sector, 2, *([1000] * 180)),
            )
        peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ4f').pack(2, now[0], 0.0, 0.0, wl, wr))
        peer.post(Kind.OBSERVATION, seq_num, Struct('!BQ6f').pack(3, now[0], 0.0, 0.0, 0.0, 0.0, 0.0, 9.81))
        adapter.poll()

    push(1, wl=0.5, wr=0.5)
    rclpy.init(args=[])
    node = None
    try:
        with compose(adapter, rt, maps, clock=lambda: now[0]) as service:
            gate = service.gate
            assert isinstance(gate, PhysicalMotionGate)
            # Invalid mode rejected
            assert gate.request_mode('invalid') is False
            # Drive in autonomous mode rejected
            assert gate.admit_manual_drive(seq=1, linear_mps=0.1, angular_radps=0.0)['accepted'] is False
            # Moving robot cannot clear_inhibit
            assert gate.clear_inhibit() is False
            # Switch to manual, confirm with stationary sample
            assert gate.request_mode('manual') is True
            now[0] += 10_000_000
            push(2, wl=0.0, wr=0.0)
            assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample) is True
            # Invalid fencing / NaN / bad leaseDurationMs rejected cleanly
            assert gate.admit_manual_drive(seq=1, linear_mps=float('nan'), angular_radps=0.0)['accepted'] is False
            bad_lease = gate.admit_manual_drive(seq=1, linear_mps=0.1, angular_radps=0.0, lease_duration_ms=999)
            assert bad_lease['accepted'] is False
            bad_epoch = gate.admit_manual_drive(seq=1, linear_mps=0.1, angular_radps=0.0, gate_epoch='wrong')
            assert bad_epoch['accepted'] is False
            # Second drive while waiting_for_permission refreshes local deadline cleanly
            peer.respond = False
            w1 = gate.admit_manual_drive(seq=1, linear_mps=0.1, angular_radps=0.0)
            w2 = gate.admit_manual_drive(seq=2, linear_mps=0.1, angular_radps=0.0)
            assert w1['reason'] == 'waiting_for_permission'
            assert w2['reason'] == 'waiting_for_permission'
            gate.stop()
            peer.respond = True

            # Exercise PhysicalRuntime IPC handlers: init_autonomous, clear_inhibit,
            # unknown op, and stale/disconnected state
            node = PhysicalRuntime(adapter, service, runtime_dir=rt, clock=lambda: now[0])
            assert node._handle_operator_request({'op': 'init_autonomous'})['ok'] is True
            assert node._handle_operator_request({'op': 'clear_inhibit'})['recovered'] is True
            assert node._handle_operator_request({'op': 'unknown'})['ok'] is False

            # Stale sensors report hardwareInhibited=True and linearVelocityMps=None
            now[0] += 400_000_000
            st_stale = node.gate_state()
            assert st_stale['hardwareInhibited'] is True
            assert st_stale['linearVelocityMps'] is None
            assert gate.admit_manual_drive(seq=3, linear_mps=0.1, angular_radps=0.0)['accepted'] is False
            node.destroy_node()
            node = None
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
