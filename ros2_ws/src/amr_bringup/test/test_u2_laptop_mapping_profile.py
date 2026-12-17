"""TDD tests for U2 operator boundary, C2 profile composition, and C7 1.1 compatibility (Step 14)."""

import os
from pathlib import Path

import pytest


def test_c2_profile_composition_fails_closed_and_starts_stopped_without_return_provider(tmp_path):
    from amr_bringup.laptop_mapping_node import LaptopMappingService, ProfileConfigError
    from amr_bringup.simulation_fixture import SimulationFixture

    runtime_dir = tmp_path / 'rt'
    runtime_dir.mkdir(mode=0o700)
    map_root = tmp_path / 'maps'

    with pytest.raises(ProfileConfigError):
        LaptopMappingService(
            profile_id='physical',
            robot_interface_version='1.0.0',
            adapter=None,
            runtime_dir=runtime_dir,
            map_root=map_root,
        )

    fixture = SimulationFixture()
    fixture.refresh()
    with pytest.raises(ProfileConfigError):
        LaptopMappingService(
            profile_id='physical',
            robot_interface_version='2.0.0',
            adapter=fixture.adapter,
            runtime_dir=runtime_dir,
            map_root=map_root,
        )

    # Insecure runtime_dir permissions fail closed inside LaptopMappingService.
    insecure = tmp_path / 'bad_rt'
    insecure.mkdir(mode=0o755)
    os.chmod(insecure, 0o755)
    with pytest.raises(ProfileConfigError):
        LaptopMappingService(
            profile_id='simulation',
            robot_interface_version='1.0.0',
            adapter=fixture.adapter,
            runtime_dir=insecure,
            map_root=map_root,
        )

    with LaptopMappingService(
        profile_id='physical',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=map_root,
        return_provider=None,
        clock=lambda: fixture.now_ns,
    ) as service:
        snap = service.status_snapshot()
        assert snap['phase'] == 'stopped'
        assert snap['chargingReturnSupported'] is False
        assert snap['chargingReady'] is False


def test_c7_legacy_requests_unsupported_charging_intent_and_ready_distinction(tmp_path):
    from amr_bringup.laptop_mapping_node import DeterministicReturnProvider, LaptopMappingService
    from amr_bringup.simulation_fixture import SimulationFixture

    runtime_dir = tmp_path / 'rt_c7'
    runtime_dir.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_no_provider',
        return_provider=None,
        clock=lambda: fixture.now_ns,
    ) as svc:
        assert (
            svc.handle_operator_payload({'requestId': 'l1', 'command': 'create-map', 'mapSelector': 'M1'})[
                'disposition'
            ]
            == 'accepted'
        )
        pause_ack = svc.handle_operator_payload({'requestId': 'l2', 'command': 'pause'})
        assert pause_ack['disposition'] == 'accepted'
        svc.step_once()
        assert svc.status_snapshot()['chargingReady'] is False
        bad = svc.handle_operator_payload({'requestId': 'l3', 'command': 'pause', 'chargingIntent': True})
        assert bad['disposition'] == 'rejected'
        assert svc.status_snapshot()['chargingReady'] is False

    provider = DeterministicReturnProvider(supported=False, stationary=False)
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_provider',
        return_provider=provider,
        clock=lambda: fixture.now_ns,
    ) as svc:
        svc.handle_operator_payload({'requestId': 'p1', 'command': 'create-map', 'mapSelector': 'M2'})
        ack = svc.handle_operator_payload({'requestId': 'p2', 'command': 'pause', 'chargingIntent': True})
        assert ack['disposition'] == 'accepted'
        svc.step_once()
        snap = svc.status_snapshot()
        assert snap['chargingIntentAccepted'] is True
        assert snap['chargingReady'] is False

        provider.set_state(supported=True, stationary=True, sampled_at_ns=fixture.now_ns)
        svc.poll_return_provider()
        ack2 = svc.handle_operator_payload({'requestId': 'p3', 'command': 'stop', 'chargingIntent': True})
        assert ack2['disposition'] == 'accepted'
        svc.step_once()
        snap2 = svc.status_snapshot()
        assert snap2['chargingReady'] is True


def test_operator_and_readonly_ipc_cli_and_service_main(tmp_path):
    from amr_bringup.laptop_mapping_node import LaptopMappingService, main as service_main
    from amr_bringup.laptop_mapping_operator import main as operator_main
    from amr_bringup.simulation_fixture import SimulationFixture

    runtime_dir = tmp_path / 'rt_ipc'
    runtime_dir.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_ipc',
        clock=lambda: fixture.now_ns,
    ) as svc:
        denied = svc.handle_operator_payload({'requestId': 'u1', 'command': 'authorize', 'authorization': {}})
        assert denied['disposition'] == 'rejected'

        # Read-only status endpoint rejects mutating commands.
        ro_denied = svc.handle_readonly_payload({'requestId': 'ro1', 'command': 'stop'})
        assert ro_denied['disposition'] == 'rejected'
        assert svc.handle_readonly_payload({'requestId': 'ro2', 'command': 'status'})['disposition'] == 'accepted'

        svc.handle_operator_payload({'requestId': 'u2', 'command': 'create-map', 'mapSelector': 'Lab'})
        viz = svc.visualization_snapshot()
        assert viz['mapId'] == svc.status_snapshot()['mapId']
        assert viz['frameId'] == 'map'
        assert 'groundTruthPose' not in viz

        sock_path = runtime_dir / 'laptop_operator.sock'
        assert sock_path.exists()
        assert (runtime_dir / 'laptop_status.sock').exists()

        import threading
        import time

        rc_holder = []

        def _run_cli():
            rc_holder.append(operator_main([str(sock_path), 'status', '--request-id', 'cli-1']))

        thread = threading.Thread(target=_run_cli)
        thread.start()
        for _ in range(50):
            svc.poll_operator()
            if not thread.is_alive():
                break
            time.sleep(0.01)
        thread.join(timeout=2.0)
        assert rc_holder == [0]

        with pytest.raises(SystemExit) as exc_info:
            operator_main([str(runtime_dir / 'missing.sock'), 'pause', '--charging-intent'])
        assert exc_info.value.code == 1

    # Verify runnable service entry point starts stopped and exits cleanly with --once.
    rt_main = tmp_path / 'rt_m'
    rt_main.mkdir(mode=0o700)
    assert (
        service_main(
            [
                '--runtime-dir',
                str(rt_main),
                '--map-root',
                str(tmp_path / 'maps_m'),
                '--profile-id',
                'simulation',
                '--once',
            ]
        )
        == 0
    )


def test_laptop_mapping_launch_description_validates_private_runtime_dir(tmp_path):
    import importlib.util
    from launch import LaunchContext

    launch_path = Path(__file__).resolve().parents[1] / 'launch' / 'laptop_mapping.launch.py'
    assert launch_path.exists()
    spec = importlib.util.spec_from_file_location('laptop_mapping_launch', launch_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    ld = mod.generate_launch_description()
    assert ld is not None

    insecure = tmp_path / 'insecure'
    insecure.mkdir(mode=0o755)
    os.chmod(insecure, 0o755)
    with pytest.raises(ValueError):
        mod.validate_runtime_dir(insecure)

    secure = tmp_path / 'secure'
    secure.mkdir(mode=0o700)
    assert mod.validate_runtime_dir(secure) == secure

    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'runtime_dir': str(secure),
            'map_root': str(tmp_path / 'maps'),
            'profile_id': 'simulation',
            'config_file': str(Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml'),
        }
    )
    nodes = mod.launch_setup(ctx)
    assert len(nodes) == 1


def test_step_once_live_pipeline_consumes_observations_drives_gate_and_checkpoints(tmp_path):
    from math import pi
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import LaptopMappingService
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt_live'
    runtime_dir.mkdir(mode=0o700)
    now = [1_000_000_000]
    adapter = RobotObservations('sim-live-0', clock=lambda: now[0])
    gate = SimulationModeGate(adapter, clock=lambda: now[0], epoch='gate-live')
    seq = [0]

    def push(ranges, left_pos=0.0, right_pos=0.0, vel=0.0):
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

    push((1.5,) * 8)
    assert gate.request_mode('autonomous')
    now[0] += 10_000_000
    push((1.5,) * 8)
    assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample)

    backend = SlamToolboxBackendAdapter(width=40, height=40, resolution=0.10)
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_live',
        clock=lambda: now[0],
        gate=gate,
        backend=backend,
    ) as svc:
        assert (
            svc.handle_operator_payload({'requestId': 'r1', 'command': 'create-map', 'mapSelector': 'LiveRoom'})[
                'disposition'
            ]
            == 'accepted'
        )
        svc.backend.select_new_map(svc.status_snapshot()['mapId'], origin=(-2.0, -2.0))
        assert svc.handle_operator_payload({'requestId': 'r2', 'command': 'start'})['disposition'] == 'accepted'

        now[0] += 100_000_000
        push((1.5,) * 8)
        svc.step_once()
        # Live LiDAR observation updated occupancy AND planner emitted gated autonomous drive.
        map_id = svc.status_snapshot()['mapId']
        assert svc.backend.live_map(map_id).occupancy.cells.count(0) > 0
        assert svc.last_proposal is not None and svc.last_proposal.status == 'exploring'
        assert gate.output() != (0.0, 0.0)

        # Advance 21s in 0.25s steps -> periodic checkpoint commits durably during step_once().
        for step in range(84):
            now[0] += 250_000_000
            push((1.5,) * 8, left_pos=0.05 * step, right_pos=0.05 * step, vel=0.1)
            svc.step_once()
        assert svc.status_snapshot()['phase'] == 'running'
        assert svc.status_snapshot()['lastCommittedVersionId'] is not None


def test_step_once_live_charging_return_relocalizes_automatically_without_ground_truth(tmp_path):
    from math import hypot, radians
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import DeterministicReturnProvider, LaptopMappingService
    from amr_bringup.laptop_mapping_recovery import FROZEN_TRANSLATION_TOL_M, wrapped_heading_error_rad
    from amr_bringup.simulation_adapter import Imu, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import SimulationModeGate
    from test_u2_laptop_mapping_session import _build_room_grid, _simulate_room_scan

    runtime_dir = tmp_path / 'rt_rec'
    runtime_dir.mkdir(mode=0o700)
    now = [1_000_000_000]
    adapter = RobotObservations('sim-rec-0', clock=lambda: now[0])
    gate = SimulationModeGate(adapter, clock=lambda: now[0], epoch='gate-rec')
    provider = DeterministicReturnProvider(supported=True, stationary=True)
    room = _build_room_grid('placeholder', asymmetric=True)
    true_x, true_y, true_yaw = 0.75, 0.75, 0.35
    seq = [0]

    def push_stationary_scan():
        seq[0] += 1
        s = seq[0]
        adapter.accept(
            Observation(
                adapter.epoch, 'wheel_feedback', s, now[0], 'base_link', WheelFeedback(0.0, 0.0, 0.0, 0.0), now[0]
            )
        )
        adapter.accept(
            Observation(adapter.epoch, 'imu', s, now[0], 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now[0])
        )
        scan = _simulate_room_scan(room, true_x, true_y, true_yaw)
        adapter.accept(Observation(adapter.epoch, 'lidar', s, now[0], 'lidar_link', scan, now[0]))

    push_stationary_scan()
    assert gate.request_mode('autonomous')
    now[0] += 10_000_000
    push_stationary_scan()
    assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample)

    backend = SlamToolboxBackendAdapter(width=room.width, height=room.height, resolution=room.resolution)
    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps_rec',
        return_provider=provider,
        clock=lambda: now[0],
        gate=gate,
        backend=backend,
    ) as svc:
        svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'AsymRoom'})
        map_id = svc.status_snapshot()['mapId']
        room_for_map = _build_room_grid(map_id, asymmetric=True)
        # Leave an unexplored alcove in the top-right so exploration continues after relocalization.
        cells = list(room_for_map.cells)
        for y in range(15, 19):
            for x in range(17, 23):
                cells[y * room_for_map.width + x] = -1
        from dataclasses import replace as dc_replace

        room_for_map = dc_replace(room_for_map, cells=tuple(cells))
        svc.backend.ingest_ros_map(map_id=map_id, grid=room_for_map, pose=None, observed_at_ns=now[0])
        svc.handle_operator_payload({'requestId': 'c2', 'command': 'start'})
        provider.set_state(supported=True, stationary=True, sampled_at_ns=now[0])
        svc.poll_return_provider()
        svc.handle_operator_payload({'requestId': 'c3', 'command': 'pause', 'chargingIntent': True})
        svc.step_once()
        assert svc.status_snapshot()['chargingReady'] is True

        # Simulate physical lift then stationary floor return via return provider ONLY.
        now[0] += 50_000_000
        push_stationary_scan()
        provider.set_state(supported=False, stationary=False, sampled_at_ns=now[0])
        svc.step_once()

        now[0] += 50_000_000
        push_stationary_scan()
        provider.set_state(supported=True, stationary=True, sampled_at_ns=now[0])
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'recovering'

        # Three stationary live LiDAR observations through step_once() recover pose automatically.
        for _ in range(3):
            now[0] += 80_000_000
            push_stationary_scan()
            provider.set_state(supported=True, stationary=True, sampled_at_ns=now[0])
            svc.step_once()
        assert svc.status_snapshot()['phase'] == 'running'
        est = svc.backend.live_map(map_id).poseEstimate
        assert est is not None and est.valid
        assert hypot(est.x - true_x, est.y - true_y) <= FROZEN_TRANSLATION_TOL_M
        assert wrapped_heading_error_rad(est.yaw, true_yaw) <= radians(5.0)


def test_ros_occupancy_grid_conversion_and_launch_with_slam(tmp_path):
    import importlib.util
    from types import SimpleNamespace
    from launch import LaunchContext
    from amr_bringup.laptop_mapping_node import ros_occupancy_grid_to_model

    fake_msg = SimpleNamespace(
        header=SimpleNamespace(frame_id='map'),
        info=SimpleNamespace(
            width=3,
            height=2,
            resolution=0.05,
            origin=SimpleNamespace(position=SimpleNamespace(x=-1.0, y=-0.5)),
        ),
        data=[-1, 0, 20, 50, 100, 0],
    )
    grid = ros_occupancy_grid_to_model('map-ros-1', fake_msg)
    assert grid.width == 3 and grid.height == 2
    assert grid.origin == (-1.0, -0.5)
    assert grid.cells == (-1, 0, 0, 100, 100, 0)

    launch_path = Path(__file__).resolve().parents[1] / 'launch' / 'laptop_mapping.launch.py'
    spec = importlib.util.spec_from_file_location('laptop_mapping_launch_slam', launch_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    secure = tmp_path / 'secure_slam'
    secure.mkdir(mode=0o700)
    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'runtime_dir': str(secure),
            'map_root': str(tmp_path / 'maps_slam'),
            'profile_id': 'simulation',
            'config_file': str(Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml'),
            'with_slam': 'true',
        }
    )
    nodes = mod.launch_setup(ctx)
    assert len(nodes) == 2

    ctx_all = LaunchContext()
    ctx_all.launch_configurations.update(
        {
            'runtime_dir': str(secure),
            'map_root': str(tmp_path / 'maps_all'),
            'profile_id': 'simulation',
            'config_file': str(Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml'),
            'with_sim': 'true',
            'with_slam': 'true',
            'rviz': 'true',
            'gui': 'false',
        }
    )
    assert len(mod.launch_setup(ctx_all)) == 4


def test_observation_deserialization_and_remote_simulation_gate(tmp_path):
    from dataclasses import asdict
    from math import pi
    import threading
    import time
    from amr_bringup.laptop_mapping_node import RemoteSimulationGate, observation_from_dict, run_service_loop
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import (
        ModeDriveAdmission,
        MotionAuthorization,
        ResumeRequest,
        SimulationModeGate,
    )
    from amr_bringup.simulation_profile_node import OperatorRequests

    now = time.monotonic_ns()
    lidar_obs = Observation('ep1', 'lidar', 1, now, 'lidar_link', Lidar(-pi, 0.5, 0.15, 3.0, (1.2, None)), now)
    wheel_obs = Observation('ep1', 'wheel_feedback', 1, now, 'base_link', WheelFeedback(0.0, 0.0, 0.0, 0.0), now)
    imu_obs = Observation('ep1', 'imu', 1, now, 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now)
    assert observation_from_dict(asdict(lidar_obs)) == lidar_obs
    assert observation_from_dict(asdict(wheel_obs)) == wheel_obs
    assert observation_from_dict(asdict(imu_obs)) == imu_obs
    with pytest.raises(ValueError):
        observation_from_dict({'stream': 'bogus', 'payload': {}})

    rt = tmp_path / 'rt_remote'
    rt.mkdir(mode=0o700)
    obs_local = RobotObservations('ep1')
    # Unavailable socket fails closed.
    missing_gate = RemoteSimulationGate(rt / 'missing.sock', obs_local, timeout=0.1)
    assert missing_gate.snapshot().fault.cause == 'coordinator unavailable'
    assert missing_gate.acknowledge('ep1', 0) is False
    assert missing_gate.resume(ResumeRequest('r', 's', 'ep1', 0, 0, 0, 'a', True, now + 1000)) == 'ineligible'

    # Live coordinator socket round-trip against a real SimulationModeGate.
    obs_srv = RobotObservations('ep1')
    for sample in (lidar_obs, wheel_obs, imu_obs):
        obs_srv.accept(sample)
        obs_local.accept(sample)
    srv_gate = SimulationModeGate(obs_srv, epoch='ep-gate')
    assert srv_gate.request_mode('autonomous')
    now2 = time.monotonic_ns()
    wheel_obs2 = Observation('ep1', 'wheel_feedback', 2, now2, 'base_link', WheelFeedback(0.0, 0.0, 0.0, 0.0), now2)
    obs_srv.accept(wheel_obs2)
    assert srv_gate.confirm_stationary(wheel_obs2)

    def handle(req):
        op = req.get('op')
        if op == 'state':
            return asdict(srv_gate.snapshot())
        if op == 'ack':
            return {'accepted': srv_gate.acknowledge(req['epoch'], req['fault_id'])}
        if op == 'resume':
            return {'disposition': srv_gate.resume(ResumeRequest(**req['request']))}
        if op == 'authorize':
            return {'accepted': srv_gate.authorize(MotionAuthorization(**req['authorization']))}
        if op == 'drive':
            return {'accepted': srv_gate.admit(ModeDriveAdmission(**req['command']), 'autonomous')}
        if op == 'stop':
            srv_gate.revoke()
            return {'accepted': True}
        return {'error': 'bad'}

    stop_srv = [False]
    with OperatorRequests(rt / 'coordinator.sock', os.getuid()) as server:

        def pump():
            while not stop_srv[0]:
                server.poll(handle)
                time.sleep(0.002)

        worker = threading.Thread(target=pump, daemon=True)
        worker.start()
        try:
            proxy = RemoteSimulationGate(rt / 'coordinator.sock', obs_local, timeout=0.5)
            proxy.advance()
            snap = proxy.snapshot()
            assert snap.gate_epoch == 'ep-gate'
            assert snap.mode == 'autonomous'
            assert proxy.acknowledge(snap.gate_epoch, snap.fault.fault_id) is True
            resume_req = ResumeRequest(
                request_id='res-1',
                session_id='sess-1',
                gate_epoch=snap.gate_epoch,
                mode_generation=snap.generation,
                fault_id=snap.fault.fault_id,
                fault_revision=snap.fault.revision,
                authorization_id='auth-1',
                localization_valid=True,
                valid_until_ns=time.monotonic_ns() + 2_000_000_000,
            )
            assert proxy.resume(resume_req) == 'accepted'
            auth = MotionAuthorization(
                session_id='sess-1',
                authorization_id='auth-1',
                gate_epoch=snap.gate_epoch,
                mode_generation=snap.generation,
                localization_valid=True,
                valid_until_ns=time.monotonic_ns() + 2_000_000_000,
            )
            assert proxy.authorize(auth) is True
            cmd = ModeDriveAdmission(
                gate_epoch=snap.gate_epoch,
                mode_generation=snap.generation,
                source_mode='autonomous',
                sequence=1,
                valid_until_ns=time.monotonic_ns() + 400_000_000,
                linear=0.1,
                angular=0.0,
                session_id='sess-1',
                authorization_id='auth-1',
            )
            assert proxy.admit(cmd, 'autonomous') is True
            proxy.stop()
            proxy.revoke()
            assert proxy.snapshot().state == 'stopped'
        finally:
            stop_srv[0] = True
            worker.join(timeout=2.0)

    # Verify run_service_loop stop_flag and max_ticks termination.
    class _StubSvc:
        def __init__(self):
            self.calls = 0

        def step_once(self):
            self.calls += 1
            return {}

    stub = _StubSvc()
    assert run_service_loop(stub, tick_hz=200.0, stop_flag=lambda: stub.calls >= 2) == 0
    assert stub.calls == 2


def test_ros_bridge_subscription_mode_and_main_with_ros_args(tmp_path):
    from dataclasses import asdict
    import json
    from math import pi
    from time import monotonic_ns
    import rclpy
    from geometry_msgs.msg import TransformStamped
    from nav_msgs.msg import OccupancyGrid as RosOccupancyGrid, Odometry
    from rclpy.qos import qos_profile_sensor_data
    from std_msgs.msg import String
    from tf2_msgs.msg import TFMessage
    from amr_bringup.laptop_mapping_node import RosSlamBridge, main as service_main
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback

    rclpy.init()
    node = rclpy.create_node('test_u2_ros_sub_bridge')
    pub_node = rclpy.create_node('test_u2_ros_sub_pub')
    try:
        adapter = RobotObservations('initial')
        bridge = RosSlamBridge(node, publish_inputs=False, adapter=adapter, subscribe_observations=True)
        obs_pub = pub_node.create_publisher(String, '/simulation_profile/observation', qos_profile_sensor_data)
        odom_pub = pub_node.create_publisher(Odometry, '/odom', 10)
        map_pub = pub_node.create_publisher(RosOccupancyGrid, '/map', 10)
        tf_pub = pub_node.create_publisher(TFMessage, '/tf', 20)

        for _ in range(50):
            if (
                obs_pub.get_subscription_count() >= 1
                and odom_pub.get_subscription_count() >= 1
                and map_pub.get_subscription_count() >= 1
                and tf_pub.get_subscription_count() >= 1
            ):
                break
            rclpy.spin_once(pub_node, timeout_sec=0.01)
            bridge.poll(timeout_sec=0.01)

        odom_msg = Odometry()
        odom_msg.pose.pose.position.x = 0.5
        odom_msg.pose.pose.orientation.w = 1.0
        tf_msg = TransformStamped()
        tf_msg.header.frame_id = 'map'
        tf_msg.child_frame_id = 'odom'
        tf_msg.transform.rotation.w = 1.0
        map_msg = RosOccupancyGrid()
        map_msg.header.frame_id = 'map'
        map_msg.info.width = 2
        map_msg.info.height = 2
        map_msg.info.resolution = 0.1
        map_msg.data = [0, 0, 100, -1]

        obs_list = []
        obs_pub.publish(String(data='not-json'))
        for seq in range(1, 20):
            now = monotonic_ns()
            obs_list = [
                Observation('live-ep', 'lidar', seq, now, 'lidar_link', Lidar(-pi, 0.5, 0.15, 3.0, (1.0, 1.0)), now),
                Observation('live-ep', 'wheel_feedback', seq, now, 'base_link', WheelFeedback(0.0, 0.0, 0.0, 0.0), now),
                Observation('live-ep', 'imu', seq, now, 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now),
            ]
            for sample in obs_list:
                obs_pub.publish(String(data=json.dumps(asdict(sample))))
            odom_pub.publish(odom_msg)
            tf_pub.publish(TFMessage(transforms=[tf_msg]))
            map_pub.publish(map_msg)
            for _ in range(4):
                bridge.poll(timeout_sec=0.01)
            if adapter.required_fresh():
                break

        assert adapter.epoch == 'live-ep'
        assert adapter.required_fresh()
        bridge.publish_observations(obs_list[0], None, now)  # no-op when publish_inputs=False
        snap = bridge.latest_snapshot('m1', now)
        assert snap is not None and snap[1] is not None
        assert snap[1].x == pytest.approx(0.5)
    finally:
        pub_node.destroy_node()
        node.destroy_node()
        rclpy.try_shutdown()

    rt_ros = tmp_path / 'rt_ros_main'
    rt_ros.mkdir(mode=0o700)
    assert (
        service_main(
            [
                '--runtime-dir',
                str(rt_ros),
                '--map-root',
                str(tmp_path / 'maps_ros_main'),
                '--profile-id',
                'simulation',
                '--use-ros',
                '--once',
                '--ros-args',
                '-r',
                '__node:=laptop_mapping',
            ]
        )
        == 0
    )
