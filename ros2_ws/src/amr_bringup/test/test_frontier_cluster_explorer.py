"""TDD tests for the Frontier Cluster + Utility Explorer."""
from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
from amr_bringup.laptop_mapping_planner import ExplorationPlanner


def _make_grid(
    width: int,
    height: int,
    *,
    resolution: float = 0.1,
    map_id: str = 'map-tdd',
    unknown: set[tuple[int, int]] | None = None,
    walls: set[tuple[int, int]] | None = None,
) -> OccupancyGrid:
    cells = [0] * (width * height)
    for y in range(height):
        for x in range(width):
            if x == 0 or x == width - 1 or y == 0 or y == height - 1:
                cells[y * width + x] = 100
    for wx, wy in walls or ():
        cells[wy * width + wx] = 100
    for ux, uy in unknown or ():
        cells[uy * width + ux] = -1
    return OccupancyGrid(map_id, 'map', width, height, resolution, (0.0, 0.0), tuple(cells))


def test_clusters_connected_frontiers_and_filters_small_noise_specks():
    unknown = {(8, 10)} | {(14, y) for y in range(8, 13)}
    grid = _make_grid(20, 20, unknown=unknown)
    pose = PoseEstimate('map', 0.55, 1.05, 0.0, True, 1_000)

    planner = ExplorationPlanner(min_frontier_cells=3)
    decision = planner.propose(grid, pose, live_obstacles=set())

    assert decision.status == 'exploring'
    assert planner.last_cluster_count == 1
    assert decision.target_cell is not None
    assert decision.target_cell[0] == 14


def test_returns_exhausted_when_only_noise_specks_below_min_cluster_size_remain():
    unknown = {(6, 6), (7, 6), (12, 12), (13, 12)}
    grid = _make_grid(16, 16, unknown=unknown)
    pose = PoseEstimate('map', 0.35, 0.35, 0.0, True, 1_000)

    planner = ExplorationPlanner(min_frontier_cells=3)
    exhausted = planner.propose(grid, pose, live_obstacles=set())
    assert exhausted.status == 'exhausted'
    assert planner.last_cluster_count == 0

    blocked_speck = planner.propose(grid, pose, live_obstacles={(6, 6)})
    assert blocked_speck.status == 'exhausted'
    assert planner.last_cluster_count == 0


def test_selects_centroid_representative_target_instead_of_wall_corner():
    unknown = {(14, y) for y in range(4, 13)}
    grid = _make_grid(20, 20, unknown=unknown)
    pose = PoseEstimate('map', 0.55, 0.45, 0.0, True, 1_000)

    planner = ExplorationPlanner(min_frontier_cells=3)
    decision = planner.propose(grid, pose, live_obstacles=set())

    assert decision.status == 'exploring'
    assert decision.target_cell is not None
    assert decision.target_cell[0] == 14
    assert decision.target_cell[1] in (8, 9)


def test_utility_balances_information_gain_against_path_distance():
    # Case A: Larger 15-cell opening at x=14 outweighs slightly closer 3-cell cluster at x=11.
    unknown_a = {(11, y) for y in range(12, 15)} | {(14, y) for y in range(5, 20)}
    grid_a = _make_grid(25, 25, unknown=unknown_a)
    pose_a = PoseEstimate('map', 0.55, 1.25, 0.0, True, 1_000)

    planner_a = ExplorationPlanner(
        min_frontier_cells=3, gain_weight=1.0, distance_weight=1.0
    )
    decision_a = planner_a.propose(grid_a, pose_a, live_obstacles=set())
    assert decision_a.status == 'exploring'
    assert planner_a.last_selected_utility is not None
    assert decision_a.target_cell is not None
    assert decision_a.target_cell[0] == 14

    # Case B: Nearby 4-cell cluster at x=10 outweighs distant 15-cell opening at x=52.
    unknown_b = {(10, y) for y in range(9, 13)} | {(52, y) for y in range(3, 18)}
    grid_b = _make_grid(60, 20, unknown=unknown_b)
    pose_b = PoseEstimate('map', 0.55, 1.05, 0.0, True, 2_000)

    planner_b = ExplorationPlanner(
        min_frontier_cells=3, gain_weight=1.0, distance_weight=1.0
    )
    decision_b = planner_b.propose(grid_b, pose_b, live_obstacles=set())
    assert decision_b.status == 'exploring'
    assert decision_b.target_cell is not None
    assert decision_b.target_cell[0] == 10


def test_heading_penalty_prefers_forward_cluster_over_equidistant_rear_cluster():
    from math import pi

    unknown = {(4, y) for y in range(5, 10)} | {(20, y) for y in range(5, 10)}
    grid = _make_grid(25, 15, unknown=unknown)

    west_planner = ExplorationPlanner(min_frontier_cells=3, heading_weight=0.5)
    west_pose = PoseEstimate('map', 1.25, 0.75, pi, True, 1_000)
    west_decision = west_planner.propose(grid, west_pose, live_obstacles=set())
    assert west_decision.status == 'exploring'
    assert west_decision.target_cell is not None
    assert west_decision.target_cell[0] == 4

    east_planner = ExplorationPlanner(min_frontier_cells=3, heading_weight=0.5)
    east_pose = PoseEstimate('map', 1.25, 0.75, 0.0, True, 2_000)
    east_decision = east_planner.propose(grid, east_pose, live_obstacles=set())
    assert east_decision.status == 'exploring'
    assert east_decision.target_cell is not None
    assert east_decision.target_cell[0] == 20


def test_stuck_watchdog_blacklists_stalled_target_and_switches_cluster():
    unknown = {(16, y) for y in range(6, 15)} | {(x, 16) for x in range(4, 9)}
    grid = _make_grid(22, 22, unknown=unknown)
    now = [0.0]

    planner = ExplorationPlanner(
        min_frontier_cells=3,
        stuck_timeout_sec=8.0,
        progress_min_distance_m=0.12,
        blacklist_ttl_sec=30.0,
        clock=lambda: now[0],
    )

    p0 = planner.propose(grid, PoseEstimate('map', 0.55, 1.05, 0.0, True, 1_000), live_obstacles=set())
    assert p0.status == 'exploring'
    assert p0.target_cell is not None and p0.target_cell[0] == 16
    assert planner.blacklisted_count == 0

    # Translating >= 0.12 m resets the stuck watchdog anchor without blacklisting.
    now[0] = 5.0
    p1 = planner.propose(grid, PoseEstimate('map', 0.70, 1.05, 0.0, True, 2_000), live_obstacles=set())
    assert p1.status == 'exploring'
    assert p1.target_cell is not None and p1.target_cell[0] == 16
    assert planner.blacklisted_count == 0

    # Stalling (< 0.12 m) for >= 8.0 s blacklists the east target and switches to north.
    now[0] = 13.5
    p2 = planner.propose(grid, PoseEstimate('map', 0.73, 1.05, 0.0, True, 3_000), live_obstacles=set())
    assert planner.blacklisted_count == 1
    assert p2.status == 'exploring'
    assert p2.target_cell is not None and p2.target_cell[1] == 16


def test_blacklist_ttl_expiration_map_reset_and_exhaustion():
    unknown = {(15, y) for y in range(7, 13)}
    grid_a = _make_grid(20, 20, map_id='map-a', unknown=unknown)
    grid_b = _make_grid(20, 20, map_id='map-b', unknown=unknown)
    pose = PoseEstimate('map', 0.55, 1.05, 0.0, True, 1_000)
    now = [0.0]

    planner = ExplorationPlanner(
        min_frontier_cells=3,
        stuck_timeout_sec=5.0,
        progress_min_distance_m=0.12,
        blacklist_ttl_sec=20.0,
        clock=lambda: now[0],
    )

    p0 = planner.propose(grid_a, pose, live_obstacles=set())
    assert p0.status == 'exploring'

    now[0] = 6.0
    exhausted = planner.propose(grid_a, pose, live_obstacles=set())
    assert exhausted.status == 'exhausted'
    assert planner.blacklisted_count == 1

    now[0] = 27.0
    assert planner.blacklisted_count == 0
    revived = planner.propose(grid_a, pose, live_obstacles=set())
    assert revived.status == 'exploring'

    now[0] = 33.0
    exhausted_again = planner.propose(grid_a, pose, live_obstacles=set())
    assert exhausted_again.status == 'exhausted'
    assert planner.blacklisted_count == 1

    switched_map = planner.propose(grid_b, pose, live_obstacles=set())
    assert planner.blacklisted_count == 0
    assert switched_map.status == 'exploring'


def test_nav2_repeated_failures_blacklist_unreachable_cluster_and_pick_alternate():
    unknown = {(16, y) for y in range(6, 15)} | {(x, 16) for x in range(4, 10)}
    grid = _make_grid(22, 22, unknown=unknown)
    pose = PoseEstimate('map', 0.55, 1.05, 0.0, True, 1_000)
    now = [0.0]

    class SelectiveNav2:

        def plan_path(self, start, goal_xy, frame_id):
            if goal_xy[0] > 1.3:
                return None
            return [(start.x, start.y), (0.65, 1.35), goal_xy]

    planner = ExplorationPlanner(
        min_frontier_cells=3,
        global_planner=SelectiveNav2(),
        fallback_to_bfs=False,
        max_nav_failures=3,
        clock=lambda: now[0],
    )

    p1 = planner.propose(grid, pose, live_obstacles=set())
    assert p1.status == 'waiting'
    assert planner.blacklisted_count == 0

    now[0] = 0.6
    p2 = planner.propose(grid, pose, live_obstacles=set())
    assert p2.status == 'waiting'
    assert planner.blacklisted_count == 0

    now[0] = 1.2
    p3 = planner.propose(grid, pose, live_obstacles=set())
    assert planner.blacklisted_count == 1
    assert p3.status == 'exploring'
    assert planner.last_path_source == 'nav2_navfn'
    assert p3.target_cell is not None and p3.target_cell[1] == 16


def test_laptop_mapping_service_wires_cluster_explorer_config_clock_and_diagnostics(tmp_path):
    from math import isclose
    from amr_bringup.laptop_mapping_node import LaptopMappingService, load_laptop_mapping_config
    from amr_bringup.simulation_fixture import SimulationFixture

    cfg = load_laptop_mapping_config()
    assert cfg['planner']['min_frontier_cells'] == 1
    assert cfg['planner']['preferred_frontier_cells'] == 3
    assert cfg['planner']['stuck_timeout_sec'] == 8.0
    assert cfg['planner']['blacklist_ttl_sec'] == 30.0
    assert cfg['planner']['max_nav_failures'] == 3

    runtime_dir = tmp_path / 'rt_svc_cluster'
    runtime_dir.mkdir(mode=0o700)
    fixture = SimulationFixture()
    fixture.refresh()
    now_ns = [fixture.now_ns]

    with LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=tmp_path / 'maps',
        clock=lambda: now_ns[0],
        profile_config=cfg,
    ) as svc:
        assert svc.planner._min_frontier_cells == 1
        assert svc.planner._preferred_frontier_cells == 3
        t0 = svc.planner._clock()
        now_ns[0] += 5_000_000_000
        t1 = svc.planner._clock()
        assert isclose(t1 - t0, 5.0, abs_tol=1e-6)

        snap = svc.status_snapshot()
        assert snap['frontierClusterCount'] == 0
        assert snap['blacklistedTargets'] == 0


def test_preferred_frontier_cells_suppresses_specks_until_larger_clusters_cleared():
    unknown = {(7, 10)} | {(44, y) for y in range(8, 12)}
    grid_both = _make_grid(50, 20, unknown=unknown)
    pose = PoseEstimate('map', 0.55, 1.05, 0.0, True, 1_000)

    planner = ExplorationPlanner(min_frontier_cells=1, preferred_frontier_cells=3)
    decision = planner.propose(grid_both, pose, live_obstacles=set())
    assert decision.status == 'exploring'
    assert planner.last_cluster_count == 1
    assert decision.target_cell is not None and decision.target_cell[0] == 44

    grid_speck_only = _make_grid(50, 20, unknown={(7, 10)})
    fallback_decision = planner.propose(grid_speck_only, pose, live_obstacles=set())
    assert fallback_decision.status == 'exploring'
    assert fallback_decision.target_cell == (7, 10)
