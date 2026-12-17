"""Mapping backend adapter (SLAM Toolbox target) with persistent clearing and wall alignment."""

from math import atan2, cos, floor, hypot, sin
from uuid import uuid4

from .laptop_mapping_models import LiveMap, OccupancyGrid, PoseEstimate, ResumeState
from .simulation_adapter import Imu, Lidar, WheelFeedback


FIXED_WALL_TOLERANCE_M = 0.15
STATIONARY_WHEEL_RAD_S = 0.01
STATIONARY_IMU_RAD_S = 0.02


def _wrap_angle(angle: float) -> float:
    return atan2(sin(angle), cos(angle))


def _world_to_cell(x: float, y: float, origin: tuple[float, float], resolution: float) -> tuple[int, int]:
    return (int(floor((x - origin[0]) / resolution)), int(floor((y - origin[1]) / resolution)))


def _bresenham(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    cells: list[tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while True:
        cells.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
    return cells


class OdometryPoseTracker:
    """Pure differential-drive odometry tracker with stationarity checks."""

    def __init__(
        self,
        *,
        wheel_radius: float = 0.0325,
        wheel_separation: float = 0.220,
        frame_id: str = 'map',
        initial_pose: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ):
        self._wheel_radius = wheel_radius
        self._wheel_separation = wheel_separation
        self._frame_id = frame_id
        self._x, self._y, self._yaw = initial_pose
        self._last_wheels: tuple[float, float] | None = None
        self._observed_at_ns: int = 0

    def set_pose(self, pose: PoseEstimate) -> None:
        self._x = pose.x
        self._y = pose.y
        self._yaw = _wrap_angle(pose.yaw)
        self._observed_at_ns = pose.observed_at_ns

    def reset_origin(self, x: float = 0.0, y: float = 0.0, yaw: float = 0.0) -> None:
        self._x = x
        self._y = y
        self._yaw = _wrap_angle(yaw)
        self._last_wheels = None

    def current_pose(self, *, valid: bool = True) -> PoseEstimate:
        return PoseEstimate(self._frame_id, self._x, self._y, self._yaw, valid, self._observed_at_ns)

    @staticmethod
    def is_stationary(wheels: WheelFeedback, imu: Imu | None = None) -> bool:
        if max(abs(wheels.left_velocity), abs(wheels.right_velocity)) > STATIONARY_WHEEL_RAD_S:
            return False
        if imu is not None and abs(imu.angular_velocity[2]) > STATIONARY_IMU_RAD_S:
            return False
        return True

    def update(self, wheels: WheelFeedback, imu: Imu | None, observed_at_ns: int) -> PoseEstimate:
        if self._last_wheels is not None:
            dl = (wheels.left_position - self._last_wheels[0]) * self._wheel_radius
            dr = (wheels.right_position - self._last_wheels[1]) * self._wheel_radius
            ds = 0.5 * (dl + dr)
            dyaw = (dr - dl) / self._wheel_separation
            mid_yaw = self._yaw + 0.5 * dyaw
            self._x += ds * cos(mid_yaw)
            self._y += ds * sin(mid_yaw)
            self._yaw = _wrap_angle(self._yaw + dyaw)
        self._last_wheels = (wheels.left_position, wheels.right_position)
        self._observed_at_ns = observed_at_ns
        return self.current_pose(valid=True)


def extract_live_obstacles(
    grid: OccupancyGrid,
    pose: PoseEstimate,
    lidar: Lidar,
    *,
    safety_radius_m: float = 0.16,
) -> set[tuple[int, int]]:
    """Computes live obstructed cells from a fresh LiDAR scan independently of persistent walls."""
    if not pose.valid:
        return set()
    obstacles: set[tuple[int, int]] = set()
    inflate = max(0, int(safety_radius_m / grid.resolution))
    for idx, dist in enumerate(lidar.ranges):
        if dist is None or dist < lidar.range_min or dist >= lidar.range_max - 1e-3:
            continue
        angle = pose.yaw + lidar.angle_start + idx * lidar.angle_increment
        hx = pose.x + dist * cos(angle)
        hy = pose.y + dist * sin(angle)
        cx, cy = _world_to_cell(hx, hy, grid.origin, grid.resolution)
        for dx in range(-inflate, inflate + 1):
            for dy in range(-inflate, inflate + 1):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < grid.width and 0 <= ny < grid.height:
                    obstacles.add((nx, ny))
    return obstacles


def _occupied_points(grid: OccupancyGrid) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    ox, oy = grid.origin
    for idx, value in enumerate(grid.cells):
        if value == 100:
            x = ox + (idx % grid.width + 0.5) * grid.resolution
            y = oy + (idx // grid.width + 0.5) * grid.resolution
            points.append((x, y))
    return points


def max_wall_edge_deviation_m(baseline: OccupancyGrid, reloaded: OccupancyGrid) -> float:
    """Symmetric Hausdorff distance (m) between baseline and reloaded fixed wall cells."""
    base_pts = _occupied_points(baseline)
    rel_pts = _occupied_points(reloaded)
    if not base_pts or not rel_pts:
        return 0.0 if not base_pts and not rel_pts else float('inf')
    forward = max(min(hypot(bx - rx, by - ry) for rx, ry in rel_pts) for bx, by in base_pts)
    backward = max(min(hypot(rx - bx, ry - by) for bx, by in base_pts) for rx, ry in rel_pts)
    return max(forward, backward)


class SlamToolboxBackendAdapter:
    """Backend adapter isolating persistent occupancy updates from live obstacle avoidance."""

    def __init__(self, width: int = 20, height: int = 20, resolution: float = 0.05, frame_id: str = 'map'):
        self._width = width
        self._height = height
        self._resolution = resolution
        self._frame_id = frame_id
        self._map_id: str | None = None
        self._live_map_id: str | None = None
        self._origin: tuple[float, float] = (0.0, 0.0)
        self._origin_yaw: float = 0.0
        self._cells: list[int] = []
        self._pose: PoseEstimate | None = None
        self._observation_time: int | None = None
        self._revision: int = 0
        self._map_updated_ns: int = 0

    @property
    def map_revision(self) -> int:
        return self._revision

    @property
    def map_updated_ns(self) -> int:
        return self._map_updated_ns

    def select_new_map(
        self,
        map_id: str,
        origin: tuple[float, float] = (0.0, 0.0),
        origin_yaw: float = 0.0,
        observed_at_ns: int = 0,
    ) -> None:
        self._map_id = map_id
        self._live_map_id = f'live-{uuid4().hex[:10]}'
        self._origin = origin
        self._origin_yaw = float(origin_yaw)
        self._cells = [-1] * (self._width * self._height)
        self._pose = None
        self._observation_time = None
        self._revision += 1
        self._map_updated_ns = max(0, int(observed_at_ns))

    def _require_selected(self, map_id: str) -> None:
        if self._map_id != map_id:
            raise ValueError(f'backend active map {self._map_id} does not match {map_id}')

    def apply_observation(
        self,
        *,
        map_id: str,
        pose: PoseEstimate,
        free_cells: list[tuple[int, int]],
        occupied_cells: list[tuple[int, int]],
        observed_at_ns: int,
    ) -> None:
        self._require_selected(map_id)
        if not pose.valid:
            raise ValueError('cannot update persistent occupancy with invalid pose')
        changed = False
        for cx, cy in free_cells:
            if 0 <= cx < self._width and 0 <= cy < self._height:
                idx = cy * self._width + cx
                if self._cells[idx] != 0:
                    self._cells[idx] = 0
                    changed = True
        for cx, cy in occupied_cells:
            if 0 <= cx < self._width and 0 <= cy < self._height:
                idx = cy * self._width + cx
                if self._cells[idx] != 100:
                    self._cells[idx] = 100
                    changed = True
        self._pose = pose
        self._observation_time = observed_at_ns
        if changed:
            self._revision += 1
            self._map_updated_ns = observed_at_ns

    def ingest_lidar_scan(
        self,
        *,
        map_id: str,
        pose: PoseEstimate,
        lidar: Lidar,
        observed_at_ns: int,
    ) -> None:
        self._require_selected(map_id)
        if not pose.valid:
            raise ValueError('cannot update persistent occupancy with invalid pose')
        rx, ry = _world_to_cell(pose.x, pose.y, self._origin, self._resolution)
        free_cells: list[tuple[int, int]] = []
        occupied_cells: list[tuple[int, int]] = []
        for idx, dist in enumerate(lidar.ranges):
            angle = pose.yaw + lidar.angle_start + idx * lidar.angle_increment
            hit = dist is not None and lidar.range_min <= dist < lidar.range_max - 1e-3
            ray_len = dist if dist is not None else lidar.range_max
            ex = pose.x + ray_len * cos(angle)
            ey = pose.y + ray_len * sin(angle)
            tx, ty = _world_to_cell(ex, ey, self._origin, self._resolution)
            line = _bresenham(rx, ry, tx, ty)
            if hit:
                free_cells.extend(line[:-1])
                occupied_cells.append(line[-1])
            else:
                free_cells.extend(line)
        self.apply_observation(
            map_id=map_id,
            pose=pose,
            free_cells=free_cells,
            occupied_cells=occupied_cells,
            observed_at_ns=observed_at_ns,
        )

    def ingest_ros_map(
        self,
        *,
        map_id: str,
        grid: OccupancyGrid,
        pose: PoseEstimate | None,
        observed_at_ns: int,
    ) -> None:
        self._require_selected(map_id)
        if grid.map_id != map_id:
            raise ValueError('ROS occupancy grid map_id does not match active map')
        if pose is not None and not pose.valid:
            raise ValueError('cannot apply invalid ROS pose to live map')
        self._width = grid.width
        self._height = grid.height
        self._resolution = grid.resolution
        self._frame_id = grid.frame_id
        self._origin = grid.origin
        self._origin_yaw = grid.origin_yaw
        self._cells = list(grid.cells)
        if pose is not None:
            self._pose = pose
        self._observation_time = observed_at_ns
        self._revision += 1
        self._map_updated_ns = observed_at_ns

    def live_map(self, map_id: str) -> LiveMap:
        self._require_selected(map_id)
        grid = OccupancyGrid(
            map_id=map_id,
            frame_id=self._frame_id,
            width=self._width,
            height=self._height,
            resolution=self._resolution,
            origin=self._origin,
            cells=tuple(self._cells),
            origin_yaw=self._origin_yaw,
        )
        return LiveMap(
            liveMapId=self._live_map_id or f'live-{map_id}',
            mapId=map_id,
            occupancy=grid,
            mappingState=self._serialize_state(),
            poseEstimate=self._pose,
            observationTime=self._observation_time,
        )

    def _serialize_state(self) -> dict:
        free = []
        occupied = []
        for idx, value in enumerate(self._cells):
            coord = [idx % self._width, idx // self._width]
            if value == 0:
                free.append(coord)
            elif value == 100:
                occupied.append(coord)
        return {'backend': 'slam_toolbox', 'free_cells': free, 'occupied_cells': occupied}

    def capture(self, map_id: str, *, capture_id: str) -> tuple[OccupancyGrid, ResumeState]:
        live = self.live_map(map_id)
        state = ResumeState(
            map_id=map_id,
            capture_id=capture_id,
            format_version=1,
            payload=live.mappingState,
        )
        return live.occupancy, state

    def restore(
        self,
        map_id: str,
        occupancy: OccupancyGrid,
        resume_state: ResumeState,
        observed_at_ns: int = 0,
    ) -> None:
        if occupancy.map_id != map_id or resume_state.map_id != map_id:
            raise ValueError('restore pair does not match map_id')
        stale_occupied = resume_state.payload.get('occupied_cells', [])
        for coord in stale_occupied:
            cx, cy = int(coord[0]), int(coord[1])
            if 0 <= cx < occupancy.width and 0 <= cy < occupancy.height:
                if occupancy.cells[cy * occupancy.width + cx] == 0:
                    raise ValueError('stale backend state conflicts with cleared occupancy cell')
        self._map_id = map_id
        self._live_map_id = f'live-{uuid4().hex[:10]}'
        self._width = occupancy.width
        self._height = occupancy.height
        self._resolution = occupancy.resolution
        self._frame_id = occupancy.frame_id
        self._origin = occupancy.origin
        self._origin_yaw = occupancy.origin_yaw
        self._cells = list(occupancy.cells)
        self._pose = None
        self._observation_time = None
        self._revision += 1
        self._map_updated_ns = max(0, int(observed_at_ns))
