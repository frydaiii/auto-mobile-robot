"""Tests for ROS 2 nav2_navfn_planner integration, configuration, launch, and action client."""

import importlib.util
from pathlib import Path
import threading

import pytest
import yaml


def _make_obstacle_grid():
    from amr_bringup.laptop_mapping_models import OccupancyGrid

    w, h = 20, 20
    cells = [0] * (w * h)
    for y in range(h):
        for x in range(w):
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                cells[y * w + x] = 100
            elif 8 <= x <= 11 and 7 <= y <= 12:
                cells[y * w + x] = 100
            elif x >= 17 and 2 <= y <= 17:
                cells[y * w + x] = -1
    return OccupancyGrid('map-nav2', 'map', w, h, 0.1, (0.0, 0.0), tuple(cells))


def test_nav2_planner_yaml_matches_robot_geometry_and_astar_navfn():
    cfg_path = Path(__file__).resolve().parents[1] / 'config' / 'nav2_planner.yaml'
    assert cfg_path.is_file()
    cfg = yaml.safe_load(cfg_path.read_text(encoding='utf-8'))

    planner = cfg['planner_server']['ros__parameters']
    assert planner['planner_plugins'] == ['GridBased']
    grid_based = planner['GridBased']
    assert grid_based['plugin'] == 'nav2_navfn_planner::NavfnPlanner'
    assert grid_based['use_astar'] is True
    assert grid_based['allow_unknown'] is True
    assert grid_based['tolerance'] > 0.0

    costmap = cfg['global_costmap']['global_costmap']['ros__parameters']
    assert costmap['global_frame'] == 'map'
    assert costmap['robot_base_frame'] == 'base_link'
    assert costmap['robot_radius'] == pytest.approx(0.22)
    assert costmap['resolution'] == pytest.approx(0.05)
    assert costmap['track_unknown_space'] is True
    assert costmap['plugins'] == ['static_layer', 'obstacle_layer', 'inflation_layer']
    assert costmap['static_layer']['plugin'] == 'nav2_costmap_2d::StaticLayer'
    assert costmap['obstacle_layer']['scan']['topic'] == '/scan'
    assert costmap['inflation_layer']['inflation_radius'] > costmap['robot_radius']

    lifecycle = cfg['lifecycle_manager_planner']['ros__parameters']
    assert lifecycle['autostart'] is True
    assert lifecycle['node_names'] == ['planner_server']


def test_nav2_planner_launch_and_laptop_mapping_opt_in(tmp_path):
    from launch import LaunchContext
    from launch.actions import IncludeLaunchDescription
    from launch_ros.actions import Node

    launch_dir = Path(__file__).resolve().parents[1] / 'launch'
    nav2_launch = launch_dir / 'nav2_planner.launch.py'
    spec = importlib.util.spec_from_file_location('nav2_planner_launch', nav2_launch)
    nav2_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nav2_mod)

    ld = nav2_mod.generate_launch_description()
    assert ld is not None
    ctx = LaunchContext()
    ctx.launch_configurations.update(
        {
            'use_sim_time': 'true',
            'nav2_params_file': str(Path(__file__).resolve().parents[1] / 'config' / 'nav2_planner.yaml'),
            'autostart': 'true',
        }
    )
    nodes = nav2_mod.launch_setup(ctx)
    assert len(nodes) == 2
    assert all(isinstance(n, Node) for n in nodes)

    laptop_launch = launch_dir / 'laptop_mapping.launch.py'
    spec2 = importlib.util.spec_from_file_location('laptop_mapping_nav2_launch', laptop_launch)
    laptop_mod = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(laptop_mod)
    secure = tmp_path / 'rt_nav2'
    secure.mkdir(mode=0o700)
    ctx_laptop = LaunchContext()
    ctx_laptop.launch_configurations.update(
        {
            'runtime_dir': str(secure),
            'map_root': str(tmp_path / 'maps'),
            'profile_id': 'simulation',
            'config_file': str(Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml'),
            'with_nav2_planner': 'true',
        }
    )
    actions = laptop_mod.launch_setup(ctx_laptop)
    assert len(actions) == 2
    assert isinstance(actions[1], IncludeLaunchDescription)


def test_exploration_planner_uses_nav2_path_caches_and_invalidates_on_live_obstacle():
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    grid = _make_obstacle_grid()
    pose = PoseEstimate('map', 0.45, 1.05, 0.0, True, 1_000)
    now = [10.0]
    calls = []

    class FakeNav2Planner:
        def __init__(self, path):
            self.path = path

        def plan_path(self, start, goal_xy, frame_id):
            calls.append((start.x, start.y, goal_xy, frame_id))
            return list(self.path) if self.path is not None else None

    # Smooth path routing south (decreasing y) around the central obstacle.
    smooth_south_path = [
        (0.45, 1.05),
        (0.45, 0.85),
        (0.55, 0.65),
        (0.75, 0.55),
        (1.25, 0.55),
        (1.65, 0.75),
    ]
    fake = FakeNav2Planner(smooth_south_path)
    planner = ExplorationPlanner(
        global_planner=fake,
        replan_interval_sec=0.5,
        waypoint_lookahead_m=0.35,
        fallback_to_bfs=False,
        clock=lambda: now[0],
    )

    p1 = planner.propose(grid, pose, live_obstacles=set())
    assert p1.status == 'exploring'
    assert planner.last_path_source == 'nav2_navfn'
    assert p1.angular_radps < -0.1  # turns south along NavFn detour
    assert len(calls) == 1

    # Within replan_interval_sec, cached Nav2 path is reused without re-querying action server.
    now[0] = 10.2
    p2 = planner.propose(grid, pose, live_obstacles=set())
    assert p2.status == 'exploring'
    assert planner.last_path_source == 'nav2_navfn'
    assert len(calls) == 1

    # After replan_interval_sec elapses, planner queries Nav2 again.
    now[0] = 10.6
    p3 = planner.propose(grid, pose, live_obstacles=set())
    assert p3.status == 'exploring'
    assert len(calls) == 2

    # If a live obstacle lands on the cached Nav2 path, cache invalidates immediately.
    fake.path = None
    p4 = planner.propose(grid, pose, live_obstacles={(5, 6)})
    assert len(calls) == 3
    assert p4.status == 'waiting'  # fallback_to_bfs=False stops cleanly
    assert planner.last_path_source == 'none'

    # With fallback_to_bfs=True, unavailable Nav2 gracefully falls back to BFS.
    bfs_fallback = ExplorationPlanner(
        global_planner=FakeNav2Planner(None),
        fallback_to_bfs=True,
        clock=lambda: now[0],
    )
    p5 = bfs_fallback.propose(grid, pose, live_obstacles=set())
    assert p5.status == 'exploring'
    assert bfs_fallback.last_path_source == 'bfs'


def test_nav2_planner_client_round_trip_with_ros2_compute_path_to_pose_server():
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from nav2_msgs.action import ComputePathToPose
    from rclpy.action import ActionServer
    from rclpy.executors import SingleThreadedExecutor

    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.nav2_planner_client import Nav2PlannerClient

    action_name = '/test_amr_navfn/compute_path_to_pose'
    rclpy.init()
    server_node = rclpy.create_node('test_nav2_planner_server')
    client_node = rclpy.create_node('test_nav2_planner_client')
    server_exec = SingleThreadedExecutor()
    server_exec.add_node(server_node)
    client_exec = SingleThreadedExecutor()
    client_exec.add_node(client_node)
    received_goals = []
    mode = {'fail': False}

    def execute_cb(goal_handle):
        req = goal_handle.request
        received_goals.append((req.planner_id, req.use_start, req.start.header.frame_id))
        result = ComputePathToPose.Result()
        if mode['fail']:
            result.error_code = ComputePathToPose.Result.NO_VALID_PATH
            result.error_msg = 'no valid path'
            goal_handle.succeed()
            return result
        result.error_code = ComputePathToPose.Result.NONE
        result.path.header.frame_id = req.goal.header.frame_id
        for frac in (0.0, 0.5, 1.0):
            ps = PoseStamped()
            ps.header.frame_id = req.goal.header.frame_id
            ps.pose.position.x = req.start.pose.position.x + frac * (
                req.goal.pose.position.x - req.start.pose.position.x
            )
            ps.pose.position.y = req.start.pose.position.y + frac * (
                req.goal.pose.position.y - req.start.pose.position.y
            )
            ps.pose.orientation.w = 1.0
            result.path.poses.append(ps)
        goal_handle.succeed()
        return result

    action_server = ActionServer(server_node, ComputePathToPose, action_name, execute_cb)
    stop_event = threading.Event()

    def spin_server():
        while not stop_event.is_set() and rclpy.ok():
            server_exec.spin_once(timeout_sec=0.01)

    thread = threading.Thread(target=spin_server, daemon=True)
    thread.start()

    try:
        client = Nav2PlannerClient(
            client_node,
            action_name=action_name,
            planner_id='GridBased',
            timeout_sec=2.0,
            spin_once=lambda t: client_exec.spin_once(timeout_sec=t),
        )
        # Wait briefly for DDS discovery of local ActionServer.
        for _ in range(100):
            if client.is_ready():
                break
            client_exec.spin_once(timeout_sec=0.02)
        assert client.is_ready()

        start = PoseEstimate('map', 0.2, 0.3, 0.0, True, 1_000)
        path = client.plan_path(start, (1.2, 0.9), 'map')
        assert path is not None
        assert len(path) == 3
        assert path[0] == pytest.approx((0.2, 0.3))
        assert path[-1] == pytest.approx((1.2, 0.9))
        assert client.last_status.ok is True
        assert client.last_status.error_code == ComputePathToPose.Result.NONE
        assert received_goals[-1] == ('GridBased', True, 'map')

        mode['fail'] = True
        failed = client.plan_path(start, (1.2, 0.9), 'map')
        assert failed is None
        assert client.last_status.ok is False
        assert client.last_status.error_code == ComputePathToPose.Result.NO_VALID_PATH
        client.close()
    finally:
        stop_event.set()
        thread.join(timeout=2.0)
        action_server.destroy()
        server_exec.remove_node(server_node)
        client_exec.remove_node(client_node)
        server_node.destroy_node()
        client_node.destroy_node()
        rclpy.try_shutdown()


def test_laptop_mapping_service_wires_nav2_planner_when_ros_bridge_present(tmp_path):
    import rclpy
    from amr_bringup.laptop_mapping_node import LaptopMappingService, RosSlamBridge
    from amr_bringup.nav2_planner_client import Nav2PlannerClient
    from amr_bringup.simulation_fixture import SimulationFixture

    runtime_dir = tmp_path / 'rt_svc_nav2'
    runtime_dir.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()

    rclpy.init()
    node = rclpy.create_node('test_laptop_mapping_nav2_wiring')
    try:
        bridge = RosSlamBridge(node, publish_inputs=False)
        with LaptopMappingService(
            profile_id='simulation',
            robot_interface_version='1.0.0',
            adapter=fixture.adapter,
            runtime_dir=runtime_dir,
            map_root=tmp_path / 'maps',
            clock=lambda: fixture.now_ns,
            slam_bridge=bridge,
        ) as svc:
            assert isinstance(svc._global_planner, Nav2PlannerClient)
            snap = svc.status_snapshot()
            assert snap['plannerBackend'] == 'nav2_navfn'
            assert snap['lastPathSource'] == 'none'
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


def test_planner_commits_to_frontier_without_thrashing_between_opposite_frontiers():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    # 21x11 room (res 0.1m): robot in middle at cell (10, 5), unknown frontiers at both x=2 (west)
    # and x=18 (east).
    w, h = 21, 11
    cells = [0] * (w * h)
    for y in range(h):
        for x in range(w):
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                cells[y * w + x] = 100
            elif x <= 2 or x >= 18:
                cells[y * w + x] = -1
    grid1 = OccupancyGrid('map-sym', 'map', w, h, 0.1, (0.0, 0.0), tuple(cells))
    pose = PoseEstimate('map', 1.05, 0.55, 1.57, True, 1_000)
    planner = ExplorationPlanner()

    first = planner.propose(grid1, pose, live_obstacles=set())
    assert first.status == 'exploring'
    assert first.target_cell is not None
    committed_side_is_east = first.target_cell[0] >= 18

    # Make the opposite side 2 cells closer (simulating SLAM map jitter while rotating in place).
    shifted = list(cells)
    if committed_side_is_east:
        shifted[5 * w + 4] = -1  # west suddenly closer!
    else:
        shifted[5 * w + 16] = -1  # east suddenly closer!
    grid2 = OccupancyGrid('map-sym', 'map', w, h, 0.1, (0.0, 0.0), tuple(shifted))

    second = planner.propose(grid2, pose, live_obstacles=set())
    assert second.status == 'exploring'
    assert second.target_cell == first.target_cell
    # Steering direction stays consistent (no left/right thrashing).
    assert (second.angular_radps > 0.0) == (first.angular_radps > 0.0)


def test_planner_skips_navfn_astar_near_start_oscillation_loop():
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    grid = _make_obstacle_grid()
    pose = PoseEstimate('map', 0.45, 1.05, 0.0, True, 1_000)

    # Mirrors real NavFn A* near-start 2-cell oscillation observed before departing southeast.
    oscillating_path = [
        (0.45, 1.05),
        (0.42, 1.04),
        (0.42, 1.01),
        (0.42, 1.04),
        (0.42, 1.01),
        (0.42, 1.04),
        (0.42, 1.01),
        (0.55, 0.85),
        (0.75, 0.65),
        (1.25, 0.55),
        (1.65, 0.75),
    ]

    class OscillatingNav2:
        def plan_path(self, start, goal_xy, frame_id):
            return list(oscillating_path)

    planner = ExplorationPlanner(
        global_planner=OscillatingNav2(),
        waypoint_lookahead_m=0.35,
        fallback_to_bfs=False,
    )
    proposal = planner.propose(grid, pose, live_obstacles=set())
    assert proposal.status == 'exploring'
    assert planner.last_path_source == 'nav2_navfn'
    # Should turn smoothly southeast (negative angular), NOT spin west toward (0.42, 1.04).
    assert proposal.angular_radps < -0.1
    assert proposal.linear_mps >= 0.0


def test_nav2_planner_client_non_blocking_mode_completes_without_stalling():
    import time
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from nav2_msgs.action import ComputePathToPose
    from rclpy.action import ActionServer
    from rclpy.executors import SingleThreadedExecutor

    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.nav2_planner_client import Nav2PlannerClient

    action_name = '/test_amr_navfn_nb/compute_path_to_pose'
    rclpy.init()
    server_node = rclpy.create_node('test_nav2_nb_server')
    client_node = rclpy.create_node('test_nav2_nb_client')
    server_exec = SingleThreadedExecutor()
    server_exec.add_node(server_node)
    client_exec = SingleThreadedExecutor()
    client_exec.add_node(client_node)

    def execute_cb(goal_handle):
        result = ComputePathToPose.Result()
        result.error_code = ComputePathToPose.Result.NONE
        result.path.header.frame_id = goal_handle.request.goal.header.frame_id
        for x, y in ((0.2, 0.3), (0.8, 0.6), (1.2, 0.9)):
            ps = PoseStamped()
            ps.header.frame_id = goal_handle.request.goal.header.frame_id
            ps.pose.position.x = x
            ps.pose.position.y = y
            ps.pose.orientation.w = 1.0
            result.path.poses.append(ps)
        goal_handle.succeed()
        return result

    action_server = ActionServer(server_node, ComputePathToPose, action_name, execute_cb)
    stop_event = threading.Event()
    thread = threading.Thread(
        target=lambda: [
            server_exec.spin_once(timeout_sec=0.01) for _ in iter(lambda: stop_event.is_set() or not rclpy.ok(), True)
        ],
        daemon=True,
    )
    thread.start()

    try:
        client = Nav2PlannerClient(
            client_node,
            action_name=action_name,
            planner_id='GridBased',
            timeout_sec=1.0,
            non_blocking=True,
            spin_once=lambda t: client_exec.spin_once(timeout_sec=t),
        )
        for _ in range(100):
            if client.is_ready():
                break
            client_exec.spin_once(timeout_sec=0.02)
        assert client.is_ready()

        start = PoseEstimate('map', 0.2, 0.3, 0.0, True, 1_000)
        t0 = time.monotonic()
        first = client.plan_path(start, (1.2, 0.9), 'map')
        elapsed = time.monotonic() - t0
        assert elapsed < 0.05  # Non-blocking dispatch returns immediately.

        path = first
        for _ in range(100):
            if path is not None:
                break
            time.sleep(0.01)
            path = client.plan_path(start, (1.2, 0.9), 'map')
        assert path == [(0.2, 0.3), (0.8, 0.6), (1.2, 0.9)]
        client.close()
    finally:
        stop_event.set()
        thread.join(timeout=2.0)
        action_server.destroy()
        server_exec.remove_node(server_node)
        client_exec.remove_node(client_node)
        server_node.destroy_node()
        client_node.destroy_node()
        rclpy.try_shutdown()


def test_laptop_mapping_service_renews_drive_lease_across_lidar_jitter_gap(tmp_path):
    from math import pi
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import LaptopMappingService
    from amr_bringup.simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt_jitter'
    runtime_dir.mkdir(mode=0o700)
    now = [1_000_000_000]
    adapter = RobotObservations('sim-jitter-0', clock=lambda: now[0])
    gate = SimulationModeGate(adapter, clock=lambda: now[0], epoch='gate-jitter')
    seq = [0]

    def push_all():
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
        adapter.accept(
            Observation(
                adapter.epoch, 'lidar', s, now[0], 'lidar_link', Lidar(-pi, pi / 4.0, 0.15, 3.0, (1.5,) * 8), now[0]
            )
        )

    push_all()
    assert gate.request_mode('autonomous')
    now[0] += 10_000_000
    push_all()
    assert gate.confirm_stationary(adapter.health(now[0])['wheel_feedback'].sample)

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps',
        clock=lambda: now[0],
        gate=gate,
        backend=SlamToolboxBackendAdapter(width=40, height=40, resolution=0.10),
    ) as svc:
        assert (
            svc.handle_operator_payload({'requestId': 'j1', 'command': 'create-map', 'mapSelector': 'JitterMap'})[
                'disposition'
            ]
            == 'accepted'
        )
        assert svc.handle_operator_payload({'requestId': 'j2', 'command': 'start'})['disposition'] == 'accepted'
        svc.backend.select_new_map(svc.status_snapshot()['mapId'], origin=(-2.0, -2.0))

        now[0] += 50_000_000
        push_all()
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'running'
        assert svc.status_snapshot()['motionState'] == 'forwarding'

        # Simulate a 460 ms LiDAR jitter gap (> 400 ms DRIVE_COMMAND_TTL_NS, < 500 ms MAX_AGE_NS).
        for _ in range(4):
            seq[0] += 1
            now[0] += 115_000_000
            adapter.accept(
                Observation(
                    adapter.epoch,
                    'wheel_feedback',
                    seq[0],
                    now[0],
                    'base_link',
                    WheelFeedback(0.0, 0.0, 0.0, 0.0),
                    now[0],
                )
            )
            adapter.accept(
                Observation(
                    adapter.epoch, 'imu', seq[0], now[0], 'imu_link', Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), now[0]
                )
            )
            svc.step_once()
            snap = svc.status_snapshot()
            assert snap['phase'] == 'running'
            assert snap['faultReason'] is None
            assert snap['motionState'] == 'forwarding'
