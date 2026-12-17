"""TDD unit tests for U2 mapping backend adapter and exploration planner (Step 8)."""

import pytest


def test_backend_capture_reload_extension_and_fixed_wall_agreement():
    from amr_bringup.laptop_mapping_backend import (
        FIXED_WALL_TOLERANCE_M,
        SlamToolboxBackendAdapter,
        max_wall_edge_deviation_m,
    )
    from amr_bringup.laptop_mapping_models import PoseEstimate

    assert FIXED_WALL_TOLERANCE_M == 0.15

    backend = SlamToolboxBackendAdapter(width=6, height=6, resolution=0.05)
    backend.select_new_map('map-1', origin=(0.0, 0.0))
    pose = PoseEstimate('map', 0.10, 0.10, 0.0, True, 1_000)

    # Fixed walls along top edge (y=0) and free space in interior.
    backend.apply_observation(
        map_id='map-1',
        pose=pose,
        free_cells=[(1, 1), (2, 1), (1, 2)],
        occupied_cells=[(0, 0), (1, 0), (2, 0), (3, 0)],
        observed_at_ns=1_000,
    )
    grid1, state1 = backend.capture('map-1', capture_id='cap-1')
    assert grid1.map_id == 'map-1'
    assert state1.capture_id == 'cap-1'

    # Reload into a fresh backend instance and extend into unknown cells.
    reloaded = SlamToolboxBackendAdapter(width=6, height=6, resolution=0.05)
    reloaded.restore('map-1', grid1, state1)
    reloaded.apply_observation(
        map_id='map-1',
        pose=pose,
        free_cells=[(3, 1), (3, 2)],
        occupied_cells=[(4, 0)],
        observed_at_ns=2_000,
    )
    grid2, _ = reloaded.capture('map-1', capture_id='cap-2')
    assert grid2.cells.count(0) > grid1.cells.count(0)
    assert max_wall_edge_deviation_m(grid1, grid2) <= FIXED_WALL_TOLERANCE_M


def test_backend_observed_clearing_survives_reload_without_stale_regeneration():
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_models import PoseEstimate, ResumeState

    backend = SlamToolboxBackendAdapter(width=5, height=5, resolution=0.05)
    backend.select_new_map('map-clear', origin=(0.0, 0.0))
    pose = PoseEstimate('map', 0.10, 0.10, 0.0, True, 1_000)

    # Place a temporary obstacle at (2, 2) and fixed wall at (0, 0).
    backend.apply_observation(
        map_id='map-clear',
        pose=pose,
        free_cells=[(1, 1), (1, 2)],
        occupied_cells=[(0, 0), (2, 2)],
        observed_at_ns=1_000,
    )
    assert backend.live_map('map-clear').occupancy.cells[2 * 5 + 2] == 100

    # Obstacle removed: reliable free-space observation clears (2, 2) persistently.
    backend.apply_observation(
        map_id='map-clear',
        pose=pose,
        free_cells=[(2, 2)],
        occupied_cells=[(0, 0)],
        observed_at_ns=2_000,
    )
    cleaned_grid, cleaned_state = backend.capture('map-clear', capture_id='cap-clean')
    assert cleaned_grid.cells[2 * 5 + 2] == 0

    # Reload and resume updates: cleared footprint must remain clear.
    reloaded = SlamToolboxBackendAdapter(width=5, height=5, resolution=0.05)
    reloaded.restore('map-clear', cleaned_grid, cleaned_state)
    reloaded.apply_observation(
        map_id='map-clear',
        pose=pose,
        free_cells=[(3, 2)],
        occupied_cells=[(0, 0)],
        observed_at_ns=3_000,
    )
    assert reloaded.live_map('map-clear').occupancy.cells[2 * 5 + 2] == 0

    # Guard against stale backend state trying to regenerate the cleared obstacle.
    stale_state = ResumeState(
        map_id='map-clear',
        capture_id='cap-clean',
        format_version=1,
        payload={'occupied_cells': [[0, 0], [2, 2]], 'free_cells': [[1, 1]]},
    )
    with pytest.raises(ValueError):
        reloaded.restore('map-clear', cleaned_grid, stale_state)


def test_planner_admits_clear_frontier_and_withdraws_on_live_obstacle():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    # 4x3 grid: (0,1) free, (1,1) free, (2,1) unknown frontier
    cells = [
        100,
        100,
        100,
        100,
        0,
        0,
        -1,
        -1,
        100,
        100,
        100,
        100,
    ]
    grid = OccupancyGrid('map-1', 'map', 4, 3, 0.1, (0.0, 0.0), tuple(cells))
    pose = PoseEstimate('map', 0.05, 0.15, 0.0, True, 1_000)
    planner = ExplorationPlanner()

    decision = planner.propose(grid, pose, live_obstacles=set())
    assert decision.status == 'exploring'
    assert decision.linear_mps > 0.0
    assert decision.target_cell == (2, 1)

    # Fresh live obstacle on (1, 1) withdraws the proposal and waits (not exhausted).
    blocked = planner.propose(grid, pose, live_obstacles={(1, 1)})
    assert blocked.status == 'waiting'
    assert blocked.linear_mps == 0.0
    assert blocked.angular_radps == 0.0


def test_planner_distinguishes_waiting_from_proven_exhaustion():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    # Completely enclosed free room surrounded by walls -> no reachable unknown cells.
    cells = [
        100,
        100,
        100,
        100,
        0,
        100,
        100,
        100,
        100,
    ]
    grid = OccupancyGrid('map-1', 'map', 3, 3, 0.1, (0.0, 0.0), tuple(cells))
    pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, 1_000)
    planner = ExplorationPlanner()

    decision = planner.propose(grid, pose, live_obstacles=set())
    assert decision.status == 'exhausted'
    assert decision.linear_mps == 0.0
    assert decision.angular_radps == 0.0


def test_planner_rejects_invalid_pose_and_stays_stopped():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    grid = OccupancyGrid('map-1', 'map', 2, 2, 0.1, (0.0, 0.0), (0, -1, 0, -1))
    bad_pose = PoseEstimate('map', 0.05, 0.05, 0.0, False, 1_000)
    decision = ExplorationPlanner().propose(grid, bad_pose, live_obstacles=set())
    assert decision.status == 'waiting'
    assert decision.linear_mps == 0.0


def test_odometry_pose_tracker_integrates_wheels_and_detects_stationarity():
    from math import isclose
    from amr_bringup.laptop_mapping_backend import OdometryPoseTracker
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.simulation_adapter import Imu, WheelFeedback

    tracker = OdometryPoseTracker(wheel_radius=0.0325, wheel_separation=0.220)
    p0 = tracker.update(WheelFeedback(0.0, 0.0, 0.0, 0.0), Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), 1_000)
    assert p0.valid and isclose(p0.x, 0.0) and isclose(p0.y, 0.0)
    assert tracker.is_stationary(WheelFeedback(0.0, 0.0, 0.0, 0.0), Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)))

    # Both wheels rotate +10 rad forward -> distance = 10 * 0.0325 = 0.325 m along +x.
    p1 = tracker.update(WheelFeedback(10.0, 10.0, 1.0, 1.0), Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), 2_000)
    assert isclose(p1.x, 0.325, abs_tol=1e-6)
    assert isclose(p1.y, 0.0, abs_tol=1e-6)
    assert not tracker.is_stationary(WheelFeedback(10.0, 10.0, 1.0, 1.0), Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)))
    assert not tracker.is_stationary(WheelFeedback(10.0, 10.0, 0.0, 0.0), Imu((0.0, 0.0, 0.2), (0.0, 0.0, 9.81)))

    # Applying a relocalized pose replaces position without introducing a wheel-delta jump.
    tracker.set_pose(PoseEstimate('map', 2.0, -1.0, 0.5, True, 3_000))
    p2 = tracker.update(WheelFeedback(10.0, 10.0, 0.0, 0.0), Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)), 4_000)
    assert isclose(p2.x, 2.0, abs_tol=1e-6)
    assert isclose(p2.y, -1.0, abs_tol=1e-6)
    assert isclose(p2.yaw, 0.5, abs_tol=1e-6)


def test_backend_ingests_live_lidar_scan_clears_removed_obstacle_and_extracts_live_obstacles():
    from amr_bringup.laptop_mapping_backend import (
        FIXED_WALL_TOLERANCE_M,
        SlamToolboxBackendAdapter,
        extract_live_obstacles,
        max_wall_edge_deviation_m,
    )
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.simulation_adapter import Lidar

    backend = SlamToolboxBackendAdapter(width=40, height=40, resolution=0.10)
    backend.select_new_map('map-live', origin=(-2.0, -2.0))
    pose = PoseEstimate('map', 0.0, 0.0, 0.0, True, 1_000)

    # Baseline scan: wall at 1.2 m along +x (angle 0) and 1.2 m along +y (angle pi/2).
    baseline_scan = Lidar(0.0, 1.5707963267948966, 0.15, 3.0, (1.2, 1.2))
    backend.ingest_lidar_scan(map_id='map-live', pose=pose, lidar=baseline_scan, observed_at_ns=1_000)
    baseline_grid = backend.live_map('map-live').occupancy
    # Cell at x=0.45, y=0.05 -> col=24, row=20 is free; wall at x=1.2 -> col=32, row=20 is occupied.
    assert baseline_grid.cells[20 * 40 + 24] == 0
    assert baseline_grid.cells[20 * 40 + 32] == 100

    # Temporary obstacle appears at 0.45 m along +x.
    obs_scan = Lidar(0.0, 1.5707963267948966, 0.15, 3.0, (0.45, 1.2))
    live_obs = extract_live_obstacles(baseline_grid, pose, obs_scan, safety_radius_m=0.05)
    assert (24, 20) in live_obs
    backend.ingest_lidar_scan(map_id='map-live', pose=pose, lidar=obs_scan, observed_at_ns=2_000)
    assert backend.live_map('map-live').occupancy.cells[20 * 40 + 24] == 100

    # Obstacle leaves: fresh clear scan back to 1.2 m clears (24, 20) persistently.
    backend.ingest_lidar_scan(map_id='map-live', pose=pose, lidar=baseline_scan, observed_at_ns=3_000)
    cleaned_grid, cleaned_state = backend.capture('map-live', capture_id='cap-cleared')
    assert cleaned_grid.cells[20 * 40 + 24] == 0
    assert cleaned_grid.cells[20 * 40 + 32] == 100

    reloaded = SlamToolboxBackendAdapter(width=40, height=40, resolution=0.10)
    reloaded.restore('map-live', cleaned_grid, cleaned_state)
    assert reloaded.live_map('map-live').occupancy.cells[20 * 40 + 24] == 0
    assert max_wall_edge_deviation_m(baseline_grid, reloaded.live_map('map-live').occupancy) <= FIXED_WALL_TOLERANCE_M

    # Invalid pose must be rejected.
    with pytest.raises(ValueError):
        backend.ingest_lidar_scan(
            map_id='map-live',
            pose=PoseEstimate('map', 0.0, 0.0, 0.0, False, 4_000),
            lidar=baseline_scan,
            observed_at_ns=4_000,
        )


def test_backend_ingests_ros_occupancy_map_snapshot_and_rejects_mismatched_map():
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate

    backend = SlamToolboxBackendAdapter(width=4, height=4, resolution=0.1)
    backend.select_new_map('map-ros', origin=(0.0, 0.0))
    ros_grid = OccupancyGrid(
        map_id='map-ros',
        frame_id='map',
        width=6,
        height=6,
        resolution=0.05,
        origin=(-0.5, -0.5),
        cells=tuple(100 if i < 6 else (0 if i < 18 else -1) for i in range(36)),
    )
    pose = PoseEstimate('map', 0.0, 0.0, 0.0, True, 5_000)
    backend.ingest_ros_map(map_id='map-ros', grid=ros_grid, pose=pose, observed_at_ns=5_000)
    live = backend.live_map('map-ros')
    assert live.occupancy.width == 6 and live.occupancy.height == 6
    assert live.occupancy.origin == (-0.5, -0.5)
    assert live.occupancy.cells == ros_grid.cells
    assert live.poseEstimate == pose

    with pytest.raises(ValueError):
        backend.ingest_ros_map(map_id='other-map', grid=ros_grid, pose=pose, observed_at_ns=6_000)


def test_planner_routes_around_central_obstacle_instead_of_driving_straight_into_it():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    # 20x20 grid (2.0m x 2.0m, res 0.1m): central block directly between robot (x=0.35, y=1.05)
    # and unknown frontier strip on the far right (x >= 1.7m).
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
    grid = OccupancyGrid('map-obs', 'map', w, h, 0.1, (0.0, 0.0), tuple(cells))
    # Robot sits directly west of the block facing +x (straight at the block).
    pose = PoseEstimate('map', 0.45, 1.05, 0.0, True, 1_000)
    planner = ExplorationPlanner()

    decision = planner.propose(grid, pose, live_obstacles=set())
    assert decision.status == 'exploring'
    # Must turn away from +x to detour around the block rather than driving straight into it.
    assert abs(decision.angular_radps) > 0.1


def test_planner_escapes_from_live_obstacle_margin_and_waits_when_trapped():
    from amr_bringup.laptop_mapping_models import OccupancyGrid, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationPlanner

    w, h = 16, 16
    cells = [0] * (w * h)
    for y in range(h):
        for x in range(w):
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                cells[y * w + x] = 100
            elif x == 13 and 4 <= y <= 11:
                cells[y * w + x] = -1
    grid = OccupancyGrid('map-esc', 'map', w, h, 0.1, (0.0, 0.0), tuple(cells))
    # Robot at (0.75, 0.75) -> cell (7, 7) facing west (-x) toward an obstacle halo covering x <= 7.
    # Safe open space is behind the robot (+x, x >= 9).
    pose = PoseEstimate('map', 0.75, 0.75, 3.14159, True, 1_000)
    live_obs = {(x, y) for x in range(5, 8) for y in range(5, 10)}
    planner = ExplorationPlanner()

    escape = planner.propose(grid, pose, live_obstacles=live_obs)
    assert escape.status == 'exploring'
    assert escape.linear_mps < 0.0

    # If the robot is completely walled in on its cell inside live_obstacles, it stays waiting.
    trapped_cells = [100] * 9
    trapped_cells[4] = 0
    trapped_grid = OccupancyGrid('map-trap', 'map', 3, 3, 0.1, (0.0, 0.0), tuple(trapped_cells))
    trapped_pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, 2_000)
    trapped = planner.propose(trapped_grid, trapped_pose, live_obstacles={(1, 1)})
    assert trapped.status == 'waiting'
    assert trapped.linear_mps == 0.0
    assert trapped.angular_radps == 0.0

    # Out-of-bounds pose returns waiting.
    oob = planner.propose(grid, PoseEstimate('map', -1.0, -1.0, 0.0, True, 3_000), live_obstacles=set())
    assert oob.status == 'waiting'
