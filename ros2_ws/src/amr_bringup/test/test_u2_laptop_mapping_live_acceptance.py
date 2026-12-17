"""Fail-closed C5 integrated live mapping, ROS SLAM Toolbox, and 2-hour 100 m^2 acceptance suite."""

from math import ceil, cos, hypot, pi, radians, sin
import os
from pathlib import Path
import subprocess
from time import monotonic, monotonic_ns, process_time, sleep
import yaml

import pytest

FIXTURE_CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping_fixtures.yaml'
SLAM_CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'slam.yaml'


def _build_world_grid(
    map_id: str,
    *,
    width: int,
    height: int,
    resolution: float,
    origin: tuple[float, float] = (0.0, 0.0),
    walls: list[tuple[int, int]] | None = None,
    unknown_cells: set[tuple[int, int]] | None = None,
):
    from amr_bringup.laptop_mapping_models import OccupancyGrid

    cells = [0] * (width * height)
    for x in range(width):
        cells[0 * width + x] = 100
        cells[(height - 1) * width + x] = 100
    for y in range(height):
        cells[y * width + 0] = 100
        cells[y * width + (width - 1)] = 100
    for wx, wy in walls or ():
        if 0 <= wx < width and 0 <= wy < height:
            cells[wy * width + wx] = 100
    for ux, uy in unknown_cells or ():
        if 0 <= ux < width and 0 <= uy < height:
            cells[uy * width + ux] = -1
    return OccupancyGrid(map_id, 'map', width, height, resolution, origin, tuple(cells))


def _raycast_lidar(
    world_grid,
    x: float,
    y: float,
    yaw: float,
    *,
    num_beams: int = 36,
    extra_obstacles: set[tuple[int, int]] | None = None,
):
    from amr_bringup.simulation_adapter import Lidar

    angle_start = -pi
    angle_inc = (2.0 * pi) / num_beams
    range_min, range_max = 0.15, 3.0
    step = world_grid.resolution * 0.25
    extras = extra_obstacles or set()
    ranges = []
    for idx in range(num_beams):
        ang = yaw + angle_start + idx * angle_inc
        ca, sa = cos(ang), sin(ang)
        hit = None
        dist = range_min
        while dist <= range_max:
            cx = int((x + dist * ca - world_grid.origin[0]) / world_grid.resolution)
            cy = int((y + dist * sa - world_grid.origin[1]) / world_grid.resolution)
            if not (0 <= cx < world_grid.width and 0 <= cy < world_grid.height):
                break
            if world_grid.cells[cy * world_grid.width + cx] == 100 or (cx, cy) in extras:
                hit = dist
                break
            dist += step
        ranges.append(hit)
    return Lidar(angle_start, angle_inc, range_min, range_max, tuple(ranges))


class KinematicWorldRig:
    """Simulated robot physics + C1 observation stream decoupled from estimator."""

    def __init__(
        self,
        world_grid,
        *,
        start_pose: tuple[float, float, float],
        wheel_radius: float = 0.0325,
        wheel_separation: float = 0.220,
        start_ns: int = 1_000_000_000,
    ):
        from amr_bringup.simulation_adapter import RobotObservations

        self.world = world_grid
        self.x, self.y, self.yaw = start_pose
        self.wheel_radius = wheel_radius
        self.wheel_separation = wheel_separation
        self.now_ns = start_ns
        self.left_pos = 0.0
        self.right_pos = 0.0
        self.left_vel = 0.0
        self.right_vel = 0.0
        self.yaw_rate = 0.0
        self._seq = 0
        self.extra_obstacles: set[tuple[int, int]] = set()
        self.adapter = RobotObservations('sim-c5-0', clock=lambda: self.now_ns)

    def step_physics(self, linear_mps: float, angular_radps: float, dt_sec: float) -> None:
        self.now_ns += round(dt_sec * 1_000_000_000)
        vl = linear_mps - 0.5 * angular_radps * self.wheel_separation
        vr = linear_mps + 0.5 * angular_radps * self.wheel_separation
        self.left_vel = vl / self.wheel_radius
        self.right_vel = vr / self.wheel_radius
        self.yaw_rate = angular_radps
        ds = linear_mps * dt_sec
        dyaw = angular_radps * dt_sec
        nx = self.x + ds * cos(self.yaw + 0.5 * dyaw)
        ny = self.y + ds * sin(self.yaw + 0.5 * dyaw)
        cx = int((nx - self.world.origin[0]) / self.world.resolution)
        cy = int((ny - self.world.origin[1]) / self.world.resolution)
        blocked = (
            not (0 <= cx < self.world.width and 0 <= cy < self.world.height)
            or self.world.cells[cy * self.world.width + cx] == 100
            or (cx, cy) in self.extra_obstacles
        )
        if not blocked:
            self.x, self.y = nx, ny
            self.left_pos += self.left_vel * dt_sec
            self.right_pos += self.right_vel * dt_sec
        else:
            self.left_vel = 0.0
            self.right_vel = 0.0
        self.yaw = (self.yaw + dyaw + pi) % (2.0 * pi) - pi

    def emit_observations(self, *, num_beams: int = 36):
        from amr_bringup.simulation_adapter import Imu, Observation, WheelFeedback

        self._seq += 1
        s = self._seq
        w_sample = Observation(
            self.adapter.epoch,
            'wheel_feedback',
            s,
            self.now_ns,
            'base_link',
            WheelFeedback(self.left_pos, self.right_pos, self.left_vel, self.right_vel),
            self.now_ns,
        )
        i_sample = Observation(
            self.adapter.epoch,
            'imu',
            s,
            self.now_ns,
            'imu_link',
            Imu((0.0, 0.0, self.yaw_rate), (0.0, 0.0, 9.81)),
            self.now_ns,
        )
        scan = _raycast_lidar(
            self.world, self.x, self.y, self.yaw, num_beams=num_beams, extra_obstacles=self.extra_obstacles
        )
        l_sample = Observation(
            self.adapter.epoch,
            'lidar',
            s,
            self.now_ns,
            'lidar_link',
            scan,
            self.now_ns,
        )
        assert self.adapter.accept(w_sample)
        assert self.adapter.accept(i_sample)
        assert self.adapter.accept(l_sample)
        return w_sample, i_sample, l_sample


def _build_autonomous_service(
    tmp_path, rig: KinematicWorldRig, *, map_root: Path | None = None, with_provider: bool = True, slam_bridge=None
):
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_node import DeterministicReturnProvider, LaptopMappingService
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt'
    runtime_dir.mkdir(parents=True, exist_ok=True)
    runtime_dir.chmod(0o700)
    rig.emit_observations()
    gate = SimulationModeGate(rig.adapter, clock=lambda: rig.now_ns, epoch='gate-c5')
    assert gate.request_mode('autonomous')
    rig.step_physics(0.0, 0.0, 0.01)
    w_sample, _, _ = rig.emit_observations()
    assert gate.confirm_stationary(w_sample)

    provider = DeterministicReturnProvider(supported=True, stationary=True) if with_provider else None
    backend = SlamToolboxBackendAdapter(
        width=rig.world.width,
        height=rig.world.height,
        resolution=rig.world.resolution,
    )
    svc = LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=rig.adapter,
        runtime_dir=runtime_dir,
        map_root=map_root or (tmp_path / 'maps'),
        return_provider=provider,
        clock=lambda: rig.now_ns,
        gate=gate,
        backend=backend,
        slam_bridge=slam_bridge,
    )
    return provider, svc


def _distinctive_walls():
    walls = []
    for y in range(1, 9):
        walls.append((14, y))
    for x in range(14, 21):
        walls.append((x, 9))
    for y in range(12, 19):
        walls.append((6, y))
    return walls


def test_c5_live_ros_slam_toolbox_pipeline_and_gated_drive(tmp_path):
    """Wires live C1 scan/odometry -> ROS 2 slam_toolbox -> /map -> U2 coordinator -> gate drive."""
    import rclpy
    from rclpy.node import Node
    from amr_bringup.laptop_mapping_node import RosSlamBridge

    world = _build_world_grid(
        'world',
        width=40,
        height=40,
        resolution=0.10,
        origin=(-2.0, -2.0),
        walls=[(14, 15), (14, 16), (26, 22), (26, 23)],
    )
    rig = KinematicWorldRig(world, start_pose=(0.0, 0.0, 0.0), start_ns=monotonic_ns())

    slam_params = tmp_path / 'slam_live.yaml'
    raw = yaml.safe_load(SLAM_CONFIG.read_text(encoding='utf-8'))
    raw['slam_toolbox']['ros__parameters']['use_sim_time'] = False
    raw['slam_toolbox']['ros__parameters']['map_update_interval'] = 0.2
    raw['slam_toolbox']['ros__parameters']['minimum_travel_distance'] = 0.0
    raw['slam_toolbox']['ros__parameters']['minimum_travel_heading'] = 0.0
    slam_params.write_text(yaml.safe_dump(raw), encoding='utf-8')

    domain = str(180 + (os.getpid() % 40))
    env = {
        **os.environ,
        'ROS_DOMAIN_ID': domain,
        'ROS_AUTOMATIC_DISCOVERY_RANGE': 'LOCALHOST',
    }
    os.environ['ROS_DOMAIN_ID'] = domain
    os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'

    slam_proc = subprocess.Popen(
        [
            'ros2',
            'launch',
            'slam_toolbox',
            'online_async_launch.py',
            'use_sim_time:=false',
            f'slam_params_file:={slam_params}',
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    node = None
    try:
        rclpy.init(args=[])
        node = Node('u2_c5_slam_bridge')
        bridge = RosSlamBridge(node)
        _, svc = _build_autonomous_service(tmp_path, rig, slam_bridge=bridge)
        with svc:
            assert (
                svc.handle_operator_payload(
                    {'requestId': 'slam-1', 'command': 'create-map', 'mapSelector': 'SlamLive'}
                )['disposition']
                == 'accepted'
            )
            map_id = svc.status_snapshot()['mapId']
            svc.backend.select_new_map(map_id, origin=(-2.0, -2.0))
            svc.odometry.reset_origin(0.0, 0.0, 0.0)
            assert svc.handle_operator_payload({'requestId': 'slam-2', 'command': 'start'})['disposition'] == 'accepted'

            deadline = monotonic() + 15.0
            got_ros_map = False
            got_gated_drive = False
            got_walls = False
            while monotonic() < deadline and not (got_ros_map and got_gated_drive and got_walls):
                rig.now_ns = monotonic_ns()
                lin, ang = svc.gate.output()
                if lin != 0.0 or ang != 0.0:
                    got_gated_drive = True
                rig.step_physics(lin, ang, 0.05)
                rig.now_ns = monotonic_ns()
                rig.emit_observations(num_beams=72)
                svc.step_once()
                if bridge._map_version > 0:
                    got_ros_map = True
                    live = svc.backend.live_map(map_id)
                    if live.occupancy.cells.count(100) > 0 and live.occupancy.cells.count(0) > 0:
                        got_walls = True
                sleep(0.05)

            assert got_ros_map, 'slam_toolbox did not publish a live /map occupancy grid'
            assert got_gated_drive, 'planner did not emit gated autonomous drive through MotionGate'
            assert got_walls, 'slam_toolbox did not produce occupied wall cells on /map'
            live = svc.backend.live_map(map_id)
            assert live.occupancy.cells.count(0) > 0
            assert live.occupancy.cells.count(100) > 0
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
        slam_proc.terminate()
        try:
            slam_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            slam_proc.kill()
            slam_proc.wait(timeout=5)


def test_c5_live_three_restart_cycles_and_named_map_isolation(tmp_path):
    """Three save/restart/resume cycles grow BuildingLive via live step_once() while Unselected stays isolated."""
    world = _build_world_grid('world', width=24, height=20, resolution=0.10, walls=_distinctive_walls())
    map_root = tmp_path / 'persistent_maps'

    # Create an unrelated map first to prove strict isolation across restarts.
    rig_iso = KinematicWorldRig(world, start_pose=(0.55, 0.55, 0.0))
    _, svc_iso = _build_autonomous_service(tmp_path / 'iso', rig_iso, map_root=map_root)
    with svc_iso:
        assert (
            svc_iso.handle_operator_payload(
                {'requestId': 'iso-1', 'command': 'create-map', 'mapSelector': 'UnselectedMap'}
            )['disposition']
            == 'accepted'
        )
        iso_id = svc_iso.status_snapshot()['mapId']
        assert svc_iso.handle_operator_payload({'requestId': 'iso-2', 'command': 'stop'})['disposition'] == 'accepted'
        svc_iso.step_once()
        iso_version = svc_iso.status_snapshot()['lastCommittedVersionId']
        assert iso_version is not None

    free_counts = []
    # Visit distinct poses across the 3 cycles so each cycle observes new unexplored regions.
    # Cycle 0 establishes the distinctive main area around (0.75, 0.75); cycles 1 & 2 relocalize there then extend.
    cycle_starts = [(0.75, 0.75, 0.0), (1.05, 1.45, 0.2), (1.85, 1.55, -0.4)]
    for cycle, start_pose in enumerate(cycle_starts):
        rig = KinematicWorldRig(world, start_pose=start_pose)
        provider, svc = _build_autonomous_service(tmp_path / f'c{cycle}', rig, map_root=map_root)
        with svc:
            if cycle == 0:
                assert (
                    svc.handle_operator_payload(
                        {'requestId': f'cr-{cycle}', 'command': 'create-map', 'mapSelector': 'BuildingLive'}
                    )['disposition']
                    == 'accepted'
                )
                svc.odometry.reset_origin(*start_pose)
                assert (
                    svc.handle_operator_payload({'requestId': f'st-{cycle}', 'command': 'start'})['disposition']
                    == 'accepted'
                )
            else:
                assert (
                    svc.handle_operator_payload(
                        {'requestId': f'sel-{cycle}', 'command': 'select-map', 'mapSelector': 'BuildingLive'}
                    )['disposition']
                    == 'accepted'
                )
                # Reloaded map starts with invalid pose; stationary scans recover pose without ground truth.
                provider.set_state(supported=True, stationary=True, sampled_at_ns=rig.now_ns)
                svc.poll_return_provider()
                assert (
                    svc.handle_operator_payload({'requestId': f'res-{cycle}', 'command': 'resume'})['disposition']
                    == 'accepted'
                )
                assert svc.status_snapshot()['phase'] == 'recovering'
                # Place robot at the mapped distinctive spot (0.75, 0.75, 0.0) for stationary recovery.
                rig.x, rig.y, rig.yaw = (0.75, 0.75, 0.0)
                for _ in range(5):
                    rig.step_physics(0.0, 0.0, 0.08)
                    rig.emit_observations()
                    provider.set_state(supported=True, stationary=True, sampled_at_ns=rig.now_ns)
                    svc.step_once()
                    if svc.status_snapshot()['phase'] == 'running':
                        break
                assert svc.status_snapshot()['phase'] == 'running'
                # Move to the cycle's fresh exploration area via odometry.
                rig.x, rig.y, rig.yaw = start_pose
                svc.odometry.reset_origin(*start_pose)

            map_id = svc.status_snapshot()['mapId']
            # Drive several live exploration ticks with gated output.
            for _ in range(6):
                lin, ang = svc.gate.output()
                rig.step_physics(lin, ang, 0.15)
                rig.emit_observations()
                svc.step_once()
            assert (
                svc.handle_operator_payload({'requestId': f'stop-{cycle}', 'command': 'stop'})['disposition']
                == 'accepted'
            )
            svc.step_once()
            assert svc.status_snapshot()['phase'] == 'stopped'
            free_counts.append(svc.store.load_current(map_id).occupancySnapshot.cells.count(0))
            # UnselectedMap must remain unchanged.
            assert svc.store.load_current(iso_id).versionId == iso_version

    assert free_counts[0] < free_counts[1] < free_counts[2]


def test_c5_live_obstacle_avoidance_and_persistent_clearing_separately(tmp_path):
    """Separate FR4 live avoidance and FR5/NFR4 durable clearing + <= 0.15 m fixed walls via live LiDAR."""
    from amr_bringup.laptop_mapping_backend import FIXED_WALL_TOLERANCE_M, max_wall_edge_deviation_m

    world = _build_world_grid('world', width=24, height=20, resolution=0.10, walls=_distinctive_walls())
    rig = KinematicWorldRig(world, start_pose=(0.55, 0.55, 0.0))
    map_root = tmp_path / 'maps_obs'
    _, svc = _build_autonomous_service(tmp_path / 'run1', rig, map_root=map_root)
    with svc:
        svc.handle_operator_payload({'requestId': 'o1', 'command': 'create-map', 'mapSelector': 'ObsLive'})
        map_id = svc.status_snapshot()['mapId']
        svc.odometry.reset_origin(0.55, 0.55, 0.0)
        svc.handle_operator_payload({'requestId': 'o2', 'command': 'start'})

        # Establish baseline fixed walls via live LiDAR scan.
        rig.step_physics(0.0, 0.0, 0.05)
        rig.emit_observations()
        svc.step_once()
        baseline_grid = svc.backend.live_map(map_id).occupancy
        assert svc.gate.output() != (0.0, 0.0)

        # Check 1 (FR4 live avoidance): surround robot path with a close temporary obstacle barrier.
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if (dx, dy) != (0, 0):
                    rig.extra_obstacles.add((5 + dx * 2, 5 + dy * 2))
        rig.step_physics(0.0, 0.0, 0.05)
        rig.emit_observations()
        svc.step_once()
        assert svc.last_proposal is not None and svc.last_proposal.status == 'waiting'
        assert svc.gate.output() == (0.0, 0.0)

        # Check 2 (FR5/NFR4 persistent clearing): remove obstacle, reobserve clear, save & reload.
        rig.extra_obstacles.clear()
        rig.step_physics(0.0, 0.0, 0.05)
        rig.emit_observations()
        svc.step_once()
        assert svc.gate.output() != (0.0, 0.0)
        svc.handle_operator_payload({'requestId': 'o3', 'command': 'stop'})
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'stopped'

    # Restart and reload -> cleared footprint remains free and fixed walls stay within 0.15 m.
    rig2 = KinematicWorldRig(world, start_pose=(0.55, 0.55, 0.0))
    _, svc2 = _build_autonomous_service(tmp_path / 'run2', rig2, map_root=map_root)
    with svc2:
        svc2.handle_operator_payload({'requestId': 'o4', 'command': 'select-map', 'mapSelector': 'ObsLive'})
        reloaded = svc2.store.load_current(map_id).occupancySnapshot
        assert reloaded.cells[5 * reloaded.width + 7] == 0
        assert max_wall_edge_deviation_m(baseline_grid, reloaded) <= FIXED_WALL_TOLERANCE_M


def test_c5_live_charging_return_open_tight_ambiguous_and_ordinary_stop(tmp_path):
    """Real scan-to-map relocalization (no ground truth in estimator) for open, tight, ambiguous, and Stop."""
    from amr_bringup.laptop_mapping_recovery import wrapped_heading_error_rad

    cfg = yaml.safe_load(FIXTURE_CONFIG.read_text(encoding='utf-8'))
    r = cfg['robot_footprint_radius_m']
    u = cfg['uncertainty_budget_m']
    t_lim = cfg['frozen_limits']['translation_error_max_m']
    h_lim = radians(cfg['frozen_limits']['heading_error_max_deg'])
    min_clearance = cfg['scenarios']['tight_clearance_distinctive']['minimum_clearance_m']
    assert t_lim + 2.0 * r * sin(h_lim / 2.0) + u < min_clearance

    distinctive = _build_world_grid('world', width=24, height=20, resolution=0.10, walls=_distinctive_walls())
    # Open and tight-clearance distinctive poses (ground truth used ONLY to simulate sensor scans & assert error).
    distinctive_cases = [
        ('open_distinctive', (0.75, 0.75, 0.25)),
        ('tight_clearance_distinctive', (0.35, 0.35, -0.40)),
    ]
    for idx, (name, gt) in enumerate(distinctive_cases):
        rig = KinematicWorldRig(distinctive, start_pose=(0.75, 0.75, 0.0))
        provider, svc = _build_autonomous_service(tmp_path / f'dist_{idx}', rig)
        with svc:
            svc.handle_operator_payload({'requestId': 'd1', 'command': 'create-map', 'mapSelector': name})
            map_id = svc.status_snapshot()['mapId']
            # Populate committed map with an unexplored alcove so exploration resumes after recovery.
            unk = {(x, y) for y in range(15, 19) for x in range(17, 23)}
            committed = _build_world_grid(
                map_id, width=24, height=20, resolution=0.10, walls=_distinctive_walls(), unknown_cells=unk
            )
            svc.backend.ingest_ros_map(map_id=map_id, grid=committed, pose=None, observed_at_ns=rig.now_ns)
            svc.handle_operator_payload({'requestId': 'd2', 'command': 'start'})
            provider.set_state(supported=True, stationary=True, sampled_at_ns=rig.now_ns)
            svc.poll_return_provider()
            svc.handle_operator_payload({'requestId': 'd3', 'command': 'pause', 'chargingIntent': True})
            svc.step_once()
            assert svc.status_snapshot()['chargingReady'] is True

            # Lift, relocate to gt pose, return to floor -> automatic stationary recovery via step_once().
            rig.step_physics(0.0, 0.0, 0.05)
            rig.emit_observations()
            provider.set_state(supported=False, stationary=False, sampled_at_ns=rig.now_ns)
            svc.step_once()

            rig.x, rig.y, rig.yaw = gt
            started_ns = rig.now_ns
            for _ in range(5):
                rig.step_physics(0.0, 0.0, 0.08)
                rig.emit_observations()
                provider.set_state(supported=True, stationary=True, sampled_at_ns=rig.now_ns)
                svc.step_once()
                if svc.status_snapshot()['phase'] == 'running':
                    break
            elapsed_s = (rig.now_ns - started_ns) / 1e9
            assert elapsed_s < 60.0
            assert svc.status_snapshot()['phase'] == 'running'
            est = svc.backend.live_map(map_id).poseEstimate
            assert est is not None and est.valid
            assert hypot(est.x - gt[0], est.y - gt[1]) <= t_lim
            assert wrapped_heading_error_rad(est.yaw, gt[2]) <= h_lim

    # Ambiguous symmetric room -> stays stopped and fails localization at 60s monotonic deadline.
    sym_world = _build_world_grid('sym', width=20, height=20, resolution=0.10)
    rig_sym = KinematicWorldRig(sym_world, start_pose=(0.65, 0.65, 0.0))
    provider_sym, svc_sym = _build_autonomous_service(tmp_path / 'sym', rig_sym)
    with svc_sym:
        svc_sym.handle_operator_payload({'requestId': 's1', 'command': 'create-map', 'mapSelector': 'SymRoom'})
        map_id = svc_sym.status_snapshot()['mapId']
        svc_sym.backend.ingest_ros_map(
            map_id=map_id,
            grid=_build_world_grid(map_id, width=20, height=20, resolution=0.10),
            pose=None,
            observed_at_ns=rig_sym.now_ns,
        )
        svc_sym.handle_operator_payload({'requestId': 's2', 'command': 'start'})
        provider_sym.set_state(supported=True, stationary=True, sampled_at_ns=rig_sym.now_ns)
        svc_sym.poll_return_provider()
        # Ordinary Stop NEVER opts into charging return.
        svc_sym.handle_operator_payload({'requestId': 's3', 'command': 'stop'})
        svc_sym.step_once()
        assert svc_sym.status_snapshot()['chargingReady'] is False

        # Explicit chargingIntent Pause -> lift -> return in symmetric room -> stays recovering until 60s timeout.
        svc_sym.handle_operator_payload({'requestId': 's4', 'command': 'resume'})
        svc_sym.handle_operator_payload({'requestId': 's5', 'command': 'pause', 'chargingIntent': True})
        svc_sym.step_once()
        assert svc_sym.status_snapshot()['chargingReady'] is True
        rig_sym.step_physics(0.0, 0.0, 0.05)
        rig_sym.emit_observations()
        provider_sym.set_state(supported=False, stationary=False, sampled_at_ns=rig_sym.now_ns)
        svc_sym.step_once()
        for _ in range(4):
            rig_sym.step_physics(0.0, 0.0, 0.08)
            rig_sym.emit_observations()
            provider_sym.set_state(supported=True, stationary=True, sampled_at_ns=rig_sym.now_ns)
            svc_sym.step_once()
        assert svc_sym.status_snapshot()['phase'] == 'recovering'
        assert svc_sym.gate.output() == (0.0, 0.0)
        rig_sym.now_ns += 60_000_000_000
        svc_sym.step_once()
        assert svc_sym.status_snapshot()['phase'] == 'faulted'
        assert svc_sym.status_snapshot()['faultReason'] == 'localization-failed'


def test_c5_live_checkpoint_durability_and_physical_adapter_parity(tmp_path):
    """Verifies <= 60s durability on abrupt crash/restart AND U3 PhysicalRobotAdapter C2 parity."""
    from amr_bringup.physical_mapping_node import compose
    from test_u3_physical_adapter import start as start_physical

    world = _build_world_grid('world', width=24, height=20, resolution=0.10, walls=_distinctive_walls())
    rig = KinematicWorldRig(world, start_pose=(0.55, 0.55, 0.0))
    map_root = tmp_path / 'maps_dur'
    _, svc = _build_autonomous_service(tmp_path / 'dur', rig, map_root=map_root)
    with svc:
        svc.handle_operator_payload({'requestId': 'c1', 'command': 'create-map', 'mapSelector': 'DurMap'})
        map_id = svc.status_snapshot()['mapId']
        svc.odometry.reset_origin(0.55, 0.55, 0.0)
        svc.handle_operator_payload({'requestId': 'c2', 'command': 'start'})
        for _ in range(105):  # 26.25s in 0.25s steps -> periodic 20s commit occurs automatically.
            lin, ang = svc.gate.output()
            rig.step_physics(lin, ang, 0.25)
            rig.emit_observations()
            svc.step_once()
        pre_crash_ns = rig.now_ns
        committed_before_crash = svc.status_snapshot()['lastCommittedVersionId']
        assert committed_before_crash is not None
        # Leave an uncommitted staged artifact behind to simulate abrupt power loss.
        stale_stage = map_root / 'maps' / map_id / 'staging' / 'uncommitted-crash'
        stale_stage.mkdir(parents=True, exist_ok=True)
        (stale_stage / 'partial.json').write_text('{corrupt', encoding='utf-8')

    # Restart against the same map_root: uncommitted staging is discarded and progress loss <= 60s.
    rig2 = KinematicWorldRig(world, start_pose=(0.55, 0.55, 0.0), start_ns=pre_crash_ns + 1_000_000_000)
    _, svc2 = _build_autonomous_service(tmp_path / 'dur2', rig2, map_root=map_root)
    with svc2:
        assert not stale_stage.exists()
        recovered = svc2.store.load_current(map_id)
        assert recovered.versionId == committed_before_crash
        assert (pre_crash_ns - recovered.coveredThrough) / 1e9 <= 60.0

    # Verify the same U2 runtime composes cleanly with U3's authenticated PhysicalRobotAdapter.
    now, peer, adapter = start_physical()
    peer.streams(now[0])
    adapter.poll()
    phys_rt = tmp_path / 'phys_rt'
    phys_rt.mkdir(mode=0o700)
    with compose(adapter, phys_rt, tmp_path / 'phys_maps', clock=lambda: now[0]) as phys_svc:
        assert (
            phys_svc.handle_operator_payload({'requestId': 'u3-1', 'command': 'create-map', 'mapSelector': 'PhysMap'})[
                'disposition'
            ]
            == 'accepted'
        )
        assert phys_svc.handle_operator_payload({'requestId': 'u3-2', 'command': 'start'})['disposition'] == 'accepted'
        now[0] += 50_000_000
        peer.streams(now[0])
        adapter.poll()
        snap = phys_svc.step_once()
        assert snap['phase'] == 'running'
        assert snap['chargingReturnSupported'] is False


def _run_100m2_mapping_workload(tmp_path, *, duration_sec: float, simulated_step_sec: float | None = None):
    """Exercises a 10 m x 10 m (100 m^2) indoor layout with live observations, checkpoints, and latency tracking."""
    # 10 m x 10 m = 100 m^2 at 0.10 m resolution (100 x 100 cells) with interior room partitions.
    walls = []
    for y in range(1, 70):
        if not (30 <= y <= 45):
            walls.append((35, y))
    for y in range(25, 99):
        if not (55 <= y <= 70):
            walls.append((68, y))
    for x in range(35, 68):
        if not (48 <= x <= 56):
            walls.append((x, 45))
    world = _build_world_grid('world-100m2', width=100, height=100, resolution=0.10, walls=walls)
    use_wall_clock = simulated_step_sec is None
    start_ns = monotonic_ns() if use_wall_clock else 1_000_000_000
    rig = KinematicWorldRig(world, start_pose=(1.0, 1.0, 0.0), start_ns=start_ns)
    _, svc = _build_autonomous_service(tmp_path, rig)

    latencies_ms: list[float] = []
    max_lag_sec = 0.0
    commits = 0
    ticks = 0
    cpu_start = process_time()
    wall_start = monotonic()

    with svc:
        assert (
            svc.handle_operator_payload({'requestId': 'e-create', 'command': 'create-map', 'mapSelector': 'Home100m2'})[
                'disposition'
            ]
            == 'accepted'
        )
        map_id = svc.status_snapshot()['mapId']
        svc.odometry.reset_origin(1.0, 1.0, 0.0)
        assert svc.handle_operator_payload({'requestId': 'e-start', 'command': 'start'})['disposition'] == 'accepted'
        last_ver = None

        while True:
            if use_wall_clock:
                elapsed = monotonic() - wall_start
                if elapsed >= duration_sec:
                    break
                dt = 0.10
                rig.now_ns = monotonic_ns()
            else:
                elapsed = (rig.now_ns - start_ns) / 1e9
                if elapsed >= duration_sec:
                    break
                dt = simulated_step_sec

            lin, ang = svc.gate.output()
            rig.step_physics(lin, ang, dt)
            if use_wall_clock:
                rig.now_ns = monotonic_ns()
            rig.emit_observations(num_beams=36)

            t0 = monotonic_ns()
            snap = svc.step_once()
            status_ack = svc.handle_readonly_payload({'requestId': f'st-{ticks}', 'command': 'status'})
            latencies_ms.append((monotonic_ns() - t0) / 1e6)
            assert status_ack['disposition'] == 'accepted'
            assert snap['phase'] == 'running', f'endurance stopped early: {snap}'

            if snap['lastCommittedVersionId'] != last_ver and snap['lastCommittedVersionId'] is not None:
                last_ver = snap['lastCommittedVersionId']
                commits += 1
            if svc.coordinator._budget is not None:
                lag = svc.coordinator._budget.lag_ns(rig.now_ns) / 1e9
                if lag > max_lag_sec:
                    max_lag_sec = lag
            ticks += 1
            if use_wall_clock:
                sleep(0.05)

        free_cells = svc.backend.live_map(map_id).occupancy.cells.count(0)
        assert svc.handle_operator_payload({'requestId': 'e-stop', 'command': 'stop'})['disposition'] == 'accepted'
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'stopped'
        final_ver = svc.store.load_current(map_id)

    wall_elapsed = monotonic() - wall_start
    cpu_sec = process_time() - cpu_start
    latencies_ms.sort()
    p95_ms = latencies_ms[min(len(latencies_ms) - 1, ceil(len(latencies_ms) * 0.95) - 1)]
    max_ms = latencies_ms[-1]
    rss_line = next(line for line in Path('/proc/self/status').read_text().splitlines() if line.startswith('VmHWM:'))
    rss_mib = int(rss_line.split()[1]) / 1024.0
    return {
        'wall_elapsed_s': wall_elapsed,
        'cpu_sec': cpu_sec,
        'p95_ms': p95_ms,
        'max_ms': max_ms,
        'max_lag_sec': max_lag_sec,
        'commits': commits,
        'ticks': ticks,
        'free_cells': free_cells,
        'rss_mib': rss_mib,
        'final_version_id': final_ver.versionId,
    }


def test_c5_100m2_live_mapping_workload_and_latency_bounds(tmp_path):
    """Fast deterministic 100 m^2 live mapping + periodic checkpointing + client-latency verification."""
    metrics = _run_100m2_mapping_workload(tmp_path, duration_sec=65.0, simulated_step_sec=0.25)
    assert metrics['commits'] >= 3
    assert metrics['max_lag_sec'] < 45.0
    assert metrics['p95_ms'] <= 1000.0
    assert metrics['max_ms'] <= 1000.0
    assert metrics['free_cells'] > 0


def test_c5_two_hour_100m2_live_mapping_endurance(request, tmp_path):
    """Full 7,200 s (two-hour) 100 m^2 target-laptop C5 qualification workload (no wall-clock shortcut)."""
    explicit = any(
        Path(str(arg).split('::', 1)[0]).name == 'test_u2_laptop_mapping_live_acceptance.py'
        for arg in request.config.args
    )
    if not explicit and os.environ.get('AMR_RUN_ENDURANCE') != '1':
        pytest.skip(
            'Target test_u2_laptop_mapping_live_acceptance.py directly or set AMR_RUN_ENDURANCE=1 for 2h C5 run'
        )

    metrics = _run_100m2_mapping_workload(tmp_path, duration_sec=7200.0, simulated_step_sec=None)
    print(
        f"C5 endurance wall={metrics['wall_elapsed_s']:.2f}s ticks={metrics['ticks']} "
        f"commits={metrics['commits']} p95={metrics['p95_ms']:.2f}ms max={metrics['max_ms']:.2f}ms "
        f"max_lag={metrics['max_lag_sec']:.2f}s rss={metrics['rss_mib']:.2f}MiB "
        f"cpu={metrics['cpu_sec']:.2f}s free_cells={metrics['free_cells']}"
    )
    assert metrics['wall_elapsed_s'] >= 7200.0
    assert metrics['commits'] >= 300
    assert metrics['max_lag_sec'] < 45.0
    assert metrics['p95_ms'] <= 1000.0
    assert metrics['max_ms'] <= 1000.0
    assert metrics['free_cells'] > 0
