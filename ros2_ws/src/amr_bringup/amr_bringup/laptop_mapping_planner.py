"""Frontier-based exploration planner with optional Nav2 NavfnPlanner global pathing."""
from collections import deque
from dataclasses import dataclass
import heapq
from math import atan2, cos, floor, hypot, log1p, pi
from time import monotonic
from typing import Callable

from .laptop_mapping_models import OccupancyGrid, PoseEstimate
from .nav2_planner_client import GlobalPathPlanner


@dataclass(frozen=True)
class ExplorationProposal:
    status: str  # 'exploring' | 'waiting' | 'exhausted'
    linear_mps: float
    angular_radps: float
    target_cell: tuple[int, int] | None = None


@dataclass(frozen=True)
class FrontierCluster:
    cells: frozenset[tuple[int, int]]
    size: int
    centroid_world: tuple[float, float]
    target_cell: tuple[int, int]
    approach_cell: tuple[int, int]
    path_distance_m: float
    heading_delta_rad: float
    utility: float
    direct: bool = True


@dataclass(frozen=True)
class BlacklistEntry:
    world_xy: tuple[float, float]
    map_id: str
    expires_at: float
    reason: str


def _wrap_angle(angle: float) -> float:
    while angle > pi:
        angle -= 2.0 * pi
    while angle < -pi:
        angle += 2.0 * pi
    return angle


def _line_cells(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    x0, y0 = start
    x1, y1 = end
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    cells: list[tuple[int, int]] = []
    while True:
        cells.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return cells


def _reconstruct_path(
    parent: dict[tuple[int, int], tuple[int, int] | None],
    end: tuple[int, int],
) -> list[tuple[int, int]]:
    path: list[tuple[int, int]] = []
    cur: tuple[int, int] | None = end
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    return path


class ExplorationPlanner:
    """Selects reachable unknown frontiers via Nav2 NavfnPlanner or obstacle-inflated BFS paths."""

    def __init__(
        self,
        max_linear_mps: float = 0.12,
        max_angular_radps: float = 0.5,
        obstacle_clearance_m: float = 0.22,
        *,
        global_planner: GlobalPathPlanner | None = None,
        replan_interval_sec: float = 0.5,
        waypoint_lookahead_m: float = 0.35,
        fallback_to_bfs: bool = True,
        min_frontier_cells: int = 1,
        preferred_frontier_cells: int = 1,
        gain_weight: float = 1.0,
        distance_weight: float = 1.0,
        heading_weight: float = 0.35,
        commitment_bonus: float = 1.2,
        commitment_radius_m: float = 0.40,
        stuck_timeout_sec: float = 8.0,
        progress_min_distance_m: float = 0.12,
        blacklist_radius_m: float = 0.35,
        blacklist_ttl_sec: float = 30.0,
        max_nav_failures: int = 3,
        clock: Callable[[], float] = monotonic,
    ):
        self._max_linear = max_linear_mps
        self._max_angular = max_angular_radps
        self._obstacle_clearance_m = obstacle_clearance_m
        self._global_planner = global_planner
        self._replan_interval_sec = max(0.0, float(replan_interval_sec))
        self._waypoint_lookahead_m = max(0.05, float(waypoint_lookahead_m))
        self._fallback_to_bfs = bool(fallback_to_bfs)
        self._min_frontier_cells = max(1, int(min_frontier_cells))
        self._preferred_frontier_cells = max(self._min_frontier_cells, int(preferred_frontier_cells))
        self._gain_weight = float(gain_weight)
        self._distance_weight = float(distance_weight)
        self._heading_weight = float(heading_weight)
        self._commitment_bonus = float(commitment_bonus)
        self._commitment_radius_m = max(0.0, float(commitment_radius_m))
        self._stuck_timeout_sec = max(0.0, float(stuck_timeout_sec))
        self._progress_min_distance_m = max(0.0, float(progress_min_distance_m))
        self._blacklist_radius_m = max(0.0, float(blacklist_radius_m))
        self._blacklist_ttl_sec = max(0.0, float(blacklist_ttl_sec))
        self._max_nav_failures = max(1, int(max_nav_failures))
        self._clock = clock
        self._cached_cells: tuple[int, ...] | None = None
        self._cached_key: tuple[int, int, float] | None = None
        self._cached_inflated: frozenset[tuple[int, int]] = frozenset()
        self._cached_nav_target: tuple[int, int] | None = None
        self._cached_nav_map_id: str | None = None
        self._cached_nav_time: float = -1e9
        self._cached_nav_path: list[tuple[float, float]] | None = None
        self._committed_target_world: tuple[float, float] | None = None
        self._committed_map_id: str | None = None
        self._active_map_id: str | None = None
        self._progress_anchor_xy: tuple[float, float] | None = None
        self._progress_anchor_time: float = -1e9
        self._progress_target_world: tuple[float, float] | None = None
        self._nav_failure_target: tuple[int, int] | None = None
        self._consecutive_nav_failures: int = 0
        self._blacklist: list[BlacklistEntry] = []
        self._last_path_source: str = 'none'
        self._last_world_path: tuple[tuple[float, float], ...] = ()
        self._last_cluster_count: int = 0
        self._last_selected_utility: float | None = None

    @property
    def last_path_source(self) -> str:
        return self._last_path_source

    @property
    def last_world_path(self) -> tuple[tuple[float, float], ...]:
        return self._last_world_path

    @property
    def last_cluster_count(self) -> int:
        return self._last_cluster_count

    @property
    def last_selected_utility(self) -> float | None:
        return self._last_selected_utility

    @property
    def blacklisted_count(self) -> int:
        now = self._clock()
        self._prune_blacklist(now)
        return len(self._blacklist)

    def clear_blacklist(self) -> None:
        self._blacklist.clear()

    def _prune_blacklist(self, now: float) -> None:
        self._blacklist = [entry for entry in self._blacklist if entry.expires_at > now]

    def _add_blacklist(
        self, world_xy: tuple[float, float], map_id: str, now: float, reason: str
    ) -> None:
        self._blacklist.append(
            BlacklistEntry(
                world_xy=world_xy,
                map_id=map_id,
                expires_at=now + self._blacklist_ttl_sec,
                reason=reason,
            )
        )

    def _is_blacklisted(
        self,
        map_id: str,
        centroid_world: tuple[float, float],
        target_world: tuple[float, float],
    ) -> bool:
        for entry in self._blacklist:
            if entry.map_id != map_id:
                continue
            ex, ey = entry.world_xy
            if (
                hypot(centroid_world[0] - ex, centroid_world[1] - ey) <= self._blacklist_radius_m
                or hypot(target_world[0] - ex, target_world[1] - ey) <= self._blacklist_radius_m
            ):
                return True
        return False

    def _reset_progress_watchdog(self) -> None:
        self._progress_anchor_xy = None
        self._progress_anchor_time = -1e9
        self._progress_target_world = None

    def _pause_progress_watchdog(self, pose: PoseEstimate, now: float) -> None:
        if self._progress_target_world is not None:
            self._progress_anchor_xy = (pose.x, pose.y)
            self._progress_anchor_time = now

    def _update_progress_watchdog(
        self, grid: OccupancyGrid, pose: PoseEstimate, now: float
    ) -> None:
        if (
            self._committed_target_world is None
            or self._committed_map_id != grid.map_id
            or self._progress_anchor_xy is None
        ):
            return
        moved = hypot(pose.x - self._progress_anchor_xy[0], pose.y - self._progress_anchor_xy[1])
        if moved >= self._progress_min_distance_m:
            self._progress_anchor_xy = (pose.x, pose.y)
            self._progress_anchor_time = now
            return
        if self._stuck_timeout_sec > 0.0 and (now - self._progress_anchor_time) >= self._stuck_timeout_sec:
            self._add_blacklist(self._committed_target_world, grid.map_id, now, 'stuck_no_progress')
            self._clear_committed_target()
            self._reset_progress_watchdog()
            self.invalidate_cache()

    def _commit_cluster(
        self, grid: OccupancyGrid, pose: PoseEstimate, cluster: FrontierCluster, now: float
    ) -> None:
        target_world = self._cell_to_world(grid, cluster.target_cell)
        self._committed_target_world = target_world
        self._committed_map_id = grid.map_id
        self._last_selected_utility = cluster.utility
        if (
            self._progress_target_world is None
            or hypot(
                target_world[0] - self._progress_target_world[0],
                target_world[1] - self._progress_target_world[1],
            )
            > self._commitment_radius_m
        ):
            self._progress_target_world = target_world
            self._progress_anchor_xy = (pose.x, pose.y)
            self._progress_anchor_time = now

    def invalidate_cache(self) -> None:
        self._cached_nav_target = None
        self._cached_nav_map_id = None
        self._cached_nav_time = -1e9
        self._cached_nav_path = None

    def _clear_committed_target(self) -> None:
        self._committed_target_world = None
        self._committed_map_id = None

    def _cell_to_world(self, grid: OccupancyGrid, cell: tuple[int, int]) -> tuple[float, float]:
        return (
            grid.origin[0] + (cell[0] + 0.5) * grid.resolution,
            grid.origin[1] + (cell[1] + 0.5) * grid.resolution,
        )

    def _world_to_cell(self, grid: OccupancyGrid, wx: float, wy: float) -> tuple[int, int] | None:
        cx = int(floor((wx - grid.origin[0]) / grid.resolution))
        cy = int(floor((wy - grid.origin[1]) / grid.resolution))
        if 0 <= cx < grid.width and 0 <= cy < grid.height:
            return (cx, cy)
        return None

    def _pose_to_cell(self, grid: OccupancyGrid, pose: PoseEstimate) -> tuple[int, int] | None:
        return self._world_to_cell(grid, pose.x, pose.y)

    def _inflate_occupied(self, grid: OccupancyGrid) -> frozenset[tuple[int, int]]:
        key = (grid.width, grid.height, grid.resolution)
        if self._cached_cells is grid.cells and self._cached_key == key:
            return self._cached_inflated
        radius = max(0, int(round(self._obstacle_clearance_m / grid.resolution)))
        if radius == 0:
            inflated: frozenset[tuple[int, int]] = frozenset()
        else:
            offsets = [
                (dx, dy)
                for dx in range(-radius, radius + 1)
                for dy in range(-radius, radius + 1)
                if dx * dx + dy * dy <= radius * radius
            ]
            width, height = grid.width, grid.height
            cells = grid.cells
            marked: set[tuple[int, int]] = set()
            for y in range(height):
                row = y * width
                for x in range(width):
                    if cells[row + x] >= 50:
                        for dx, dy in offsets:
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < width and 0 <= ny < height:
                                marked.add((nx, ny))
            inflated = frozenset(marked)
        self._cached_cells = grid.cells
        self._cached_key = key
        self._cached_inflated = inflated
        return inflated

    def _find_escape_path(
        self,
        grid: OccupancyGrid,
        start: tuple[int, int],
        safe_blocked: frozenset[tuple[int, int]] | set[tuple[int, int]],
        hard_blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        max_steps: int,
    ) -> list[tuple[int, int]] | None:
        width, height = grid.width, grid.height
        cells = grid.cells
        parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        queue = deque([(start, 0)])
        while queue:
            (cx, cy), dist = queue.popleft()
            if dist >= max_steps:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                nxt = (nx, ny)
                if nxt in parent or nxt in hard_blocked:
                    continue
                if cells[ny * width + nx] != 0:
                    continue
                parent[nxt] = (cx, cy)
                if nxt not in safe_blocked:
                    return _reconstruct_path(parent, nxt)
                queue.append((nxt, dist + 1))
        return None

    def _select_waypoint(
        self,
        grid: OccupancyGrid,
        path: list[tuple[int, int]],
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
    ) -> tuple[int, int]:
        if len(path) <= 2:
            return path[-1]
        start = path[0]
        target = path[-1]
        max_index = min(len(path) - 1, max(2, int(round(0.35 / grid.resolution))))
        width = grid.width
        cells = grid.cells
        chosen = path[1]
        for idx in range(2, max_index + 1):
            candidate = path[idx]
            clear = True
            for cell in _line_cells(start, candidate):
                if cell == start:
                    continue
                val = cells[cell[1] * width + cell[0]]
                if cell in blocked or (val != 0 and cell != target):
                    clear = False
                    break
            if clear:
                chosen = candidate
            else:
                break
        return chosen

    def _nearest_world_index(
        self,
        pose: PoseEstimate,
        world_path: list[tuple[float, float]],
    ) -> int:
        best_idx = 0
        best_dist = float('inf')
        dists: list[float] = []
        for idx, (wx, wy) in enumerate(world_path):
            d = hypot(wx - pose.x, wy - pose.y)
            dists.append(d)
            if d < best_dist:
                best_dist = d
                best_idx = idx
        # Skip past any near-start gradient-descent oscillation loops emitted by NavFn A*.
        near_radius = max(best_dist + 0.05, 0.12)
        last_near = best_idx
        for idx in range(best_idx, len(world_path)):
            if dists[idx] <= near_radius:
                last_near = idx
        return last_near

    def _world_path_is_clear(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        world_path: list[tuple[float, float]],
        live_obstacles: set[tuple[int, int]],
        target: tuple[int, int],
    ) -> bool:
        if not world_path:
            return False
        start_idx = self._nearest_world_index(pose, world_path)
        width = grid.width
        cells = grid.cells
        for wx, wy in world_path[start_idx:]:
            cell = self._world_to_cell(grid, wx, wy)
            if cell is None:
                return False
            if cell in live_obstacles:
                return False
            if cell != target and cells[cell[1] * width + cell[0]] >= 50:
                return False
        return True

    def _select_world_waypoint(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        start: tuple[int, int],
        world_path: list[tuple[float, float]],
        live_obstacles: set[tuple[int, int]],
        target: tuple[int, int],
    ) -> tuple[float, float]:
        start_idx = self._nearest_world_index(pose, world_path)
        width = grid.width
        cells = grid.cells
        chosen = world_path[min(start_idx + 1, len(world_path) - 1)]
        for idx in range(start_idx + 1, len(world_path)):
            wx, wy = world_path[idx]
            dist = hypot(wx - pose.x, wy - pose.y)
            cell = self._world_to_cell(grid, wx, wy)
            if cell is None:
                break
            clear = True
            for step in _line_cells(start, cell):
                if step == start:
                    continue
                val = cells[step[1] * width + step[0]]
                if step in live_obstacles or (val >= 50 and step != target):
                    clear = False
                    break
            if clear:
                chosen = (wx, wy)
                if dist >= self._waypoint_lookahead_m:
                    break
            else:
                break
        return chosen

    def _plan_with_global_planner(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        target: tuple[int, int],
        live_obstacles: set[tuple[int, int]],
    ) -> list[tuple[float, float]] | None:
        if self._global_planner is None:
            return None
        now = self._clock()
        cache_usable = (
            self._cached_nav_path is not None
            and self._cached_nav_target == target
            and self._cached_nav_map_id == grid.map_id
            and self._world_path_is_clear(grid, pose, self._cached_nav_path, live_obstacles, target)
        )
        if cache_usable and (now - self._cached_nav_time) < self._replan_interval_sec:
            return self._cached_nav_path

        goal_xy = self._cell_to_world(grid, target)
        world_path = self._global_planner.plan_path(pose, goal_xy, grid.frame_id)
        if (
            world_path
            and self._world_path_is_clear(grid, pose, world_path, live_obstacles, target)
            and (
                hypot(goal_xy[0] - pose.x, goal_xy[1] - pose.y) <= 0.25
                or max(hypot(wx - pose.x, wy - pose.y) for wx, wy in world_path) > 0.08
            )
        ):
            self._cached_nav_target = target
            self._cached_nav_map_id = grid.map_id
            self._cached_nav_time = now
            self._cached_nav_path = list(world_path)
            return self._cached_nav_path
        if cache_usable:
            # Keep following the still-clear cached Nav2 path while an async replan is in flight.
            return self._cached_nav_path
        self.invalidate_cache()
        return None

    def _steer_toward_point(
        self,
        wx: float,
        wy: float,
        pose: PoseEstimate,
        target: tuple[int, int],
        *,
        allow_reverse: bool = False,
    ) -> ExplorationProposal:
        heading_error = _wrap_angle(atan2(wy - pose.y, wx - pose.x) - pose.yaw)
        if allow_reverse and abs(heading_error) > 2.35:
            reverse_error = _wrap_angle(heading_error - pi)
            angular = max(-self._max_angular, min(self._max_angular, 1.5 * reverse_error))
            return ExplorationProposal('exploring', -0.6 * self._max_linear, angular, target)
        angular = max(-self._max_angular, min(self._max_angular, 1.5 * heading_error))
        linear = self._max_linear * max(0.35, cos(heading_error)) if abs(heading_error) < 0.65 else 0.0
        return ExplorationProposal('exploring', linear, angular, target)

    def _steer_toward(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        waypoint: tuple[int, int],
        target: tuple[int, int],
        *,
        allow_reverse: bool = False,
    ) -> ExplorationProposal:
        wx, wy = self._cell_to_world(grid, waypoint)
        return self._steer_toward_point(wx, wy, pose, target, allow_reverse=allow_reverse)

    def _extract_frontier_clusters(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        start: tuple[int, int],
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        *,
        hard_frontier_blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] | None = None,
    ) -> tuple[list[FrontierCluster], dict[tuple[int, int], tuple[int, int] | None]]:
        width, height = grid.width, grid.height
        cells = grid.cells
        res = grid.resolution
        diag_cost = hypot(1.0, 1.0) * res
        frontier_blocked = blocked if hard_frontier_blocked is None else hard_frontier_blocked

        parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        dist_m: dict[tuple[int, int], float] = {start: 0.0}
        heap: list[tuple[float, tuple[int, int]]] = [(0.0, start)]
        frontier_candidates: dict[tuple[int, int], tuple[bool, float, tuple[int, int]]] = {}

        while heap:
            cur_d, (cx, cy) = heapq.heappop(heap)
            if cur_d > dist_m.get((cx, cy), float('inf')):
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                nxt = (nx, ny)
                val = cells[ny * width + nx]
                if val == -1 and nxt not in frontier_blocked:
                    is_direct = nxt not in blocked
                    if is_direct or (cx, cy) != start:
                        cand_d = cur_d + res
                        prev = frontier_candidates.get(nxt)
                        if prev is None or (is_direct, -cand_d) > (prev[0], -prev[1]):
                            frontier_candidates[nxt] = (is_direct, cand_d, (cx, cy))
                    continue
                if nxt in blocked or val != 0:
                    continue
                nd = cur_d + res
                if nd + 1e-12 < dist_m.get(nxt, float('inf')):
                    dist_m[nxt] = nd
                    parent[nxt] = (cx, cy)
                    heapq.heappush(heap, (nd, nxt))
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                nxt = (nx, ny)
                if nxt in blocked or cells[ny * width + nx] != 0:
                    continue
                side_a = (cx + dx, cy)
                side_b = (cx, cy + dy)
                if (
                    side_a in blocked
                    or side_b in blocked
                    or cells[side_a[1] * width + side_a[0]] != 0
                    or cells[side_b[1] * width + side_b[0]] != 0
                ):
                    continue
                nd = cur_d + diag_cost
                if nd + 1e-12 < dist_m.get(nxt, float('inf')):
                    dist_m[nxt] = nd
                    parent[nxt] = (cx, cy)
                    heapq.heappush(heap, (nd, nxt))

        if not frontier_candidates:
            return [], parent

        visited: set[tuple[int, int]] = set()
        raw_components: list[set[tuple[int, int]]] = []
        for seed in frontier_candidates:
            if seed in visited:
                continue
            comp: set[tuple[int, int]] = set()
            q = deque([seed])
            visited.add(seed)
            while q:
                fx, fy = q.popleft()
                comp.add((fx, fy))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nb = (fx + dx, fy + dy)
                        if nb in frontier_candidates and nb not in visited:
                            visited.add(nb)
                            q.append(nb)
            if len(comp) >= self._min_frontier_cells:
                raw_components.append(comp)

        if not raw_components:
            return [], parent

        anchor_cell = (
            self._world_to_cell(grid, *self._committed_target_world)
            if self._committed_target_world is not None and self._committed_map_id == grid.map_id
            else None
        )
        clusters: list[FrontierCluster] = []
        for comp in raw_components:
            direct_cells = [c for c in comp if frontier_candidates[c][0]]
            usable_cells = direct_cells if direct_cells else list(comp)
            world_by_cell = {c: self._cell_to_world(grid, c) for c in comp}
            cx_w = sum(p[0] for p in world_by_cell.values()) / len(world_by_cell)
            cy_w = sum(p[1] for p in world_by_cell.values()) / len(world_by_cell)
            centroid = (cx_w, cy_w)

            is_committed = False
            if self._committed_target_world is not None and self._committed_map_id == grid.map_id:
                cw_x, cw_y = self._committed_target_world
                is_committed = (
                    (anchor_cell is not None and anchor_cell in comp)
                    or min(hypot(px - cw_x, py - cw_y) for px, py in world_by_cell.values())
                    <= self._commitment_radius_m
                )
            if is_committed and anchor_cell is not None and (
                anchor_cell in usable_cells or not direct_cells and anchor_cell in comp
            ):
                target_cell = anchor_cell
            else:
                target_cell = min(
                    usable_cells,
                    key=lambda c: (
                        hypot(world_by_cell[c][0] - cx_w, world_by_cell[c][1] - cy_w),
                        frontier_candidates[c][1],
                        c[0],
                        c[1],
                    ),
                )

            cell_direct, path_dist, approach_cell = frontier_candidates[target_cell]
            tx_w, ty_w = world_by_cell[target_cell]
            if self._is_blacklisted(grid.map_id, centroid, (tx_w, ty_w)):
                continue
            heading_delta = _wrap_angle(atan2(ty_w - pose.y, tx_w - pose.x) - pose.yaw)
            score = (
                self._gain_weight * log1p(len(comp))
                - self._distance_weight * path_dist
                - self._heading_weight * abs(heading_delta)
                + (self._commitment_bonus if is_committed else 0.0)
            )
            clusters.append(
                FrontierCluster(
                    cells=frozenset(comp),
                    size=len(comp),
                    centroid_world=centroid,
                    target_cell=target_cell,
                    approach_cell=approach_cell,
                    path_distance_m=path_dist,
                    heading_delta_rad=heading_delta,
                    utility=score,
                    direct=cell_direct,
                )
            )

        if self._preferred_frontier_cells > self._min_frontier_cells:
            preferred = [cl for cl in clusters if cl.size >= self._preferred_frontier_cells]
            if preferred:
                clusters = preferred

        clusters.sort(key=lambda cl: (-cl.utility, cl.path_distance_m))
        return clusters, parent

    def _has_unblocked_clusters(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        start: tuple[int, int],
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
    ) -> bool:
        clusters, _ = self._extract_frontier_clusters(
            grid, pose, start, blocked, hard_frontier_blocked=set()
        )
        return bool(clusters)

    def propose(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate | None,
        *,
        live_obstacles: set[tuple[int, int]],
    ) -> ExplorationProposal:
        if pose is None or not pose.valid:
            self._last_path_source = 'none'
            self._last_world_path = ()
            self._last_cluster_count = 0
            self._last_selected_utility = None
            return ExplorationProposal('waiting', 0.0, 0.0, None)
        start = self._pose_to_cell(grid, pose)
        if start is None:
            self._last_path_source = 'none'
            self._last_world_path = ()
            self._last_cluster_count = 0
            self._last_selected_utility = None
            return ExplorationProposal('waiting', 0.0, 0.0, None)

        now = self._clock()
        if self._active_map_id != grid.map_id:
            self._active_map_id = grid.map_id
            self.clear_blacklist()
            self._clear_committed_target()
            self._reset_progress_watchdog()
            self._nav_failure_target = None
            self._consecutive_nav_failures = 0
            self.invalidate_cache()
        self._prune_blacklist(now)
        self._update_progress_watchdog(grid, pose, now)

        map_inflated = self._inflate_occupied(grid)
        safe_blocked = map_inflated | live_obstacles

        if start in safe_blocked:
            escape_steps = max(4, int(round(self._obstacle_clearance_m / grid.resolution)) + 3)
            hard_blocked: set[tuple[int, int]] = set() if start in live_obstacles else live_obstacles
            escape_path = self._find_escape_path(grid, start, safe_blocked, hard_blocked, escape_steps)
            if escape_path is not None:
                escape_cell = escape_path[-1]
                clusters, _ = self._extract_frontier_clusters(
                    grid, pose, escape_cell, safe_blocked, hard_frontier_blocked=live_obstacles
                )
                self._last_cluster_count = len(clusters)
                if clusters:
                    target = clusters[0].target_cell
                    waypoint = escape_path[min(len(escape_path) - 1, 2)]
                    self._last_path_source = 'escape'
                    self._last_world_path = tuple(self._cell_to_world(grid, c) for c in escape_path)
                    self._commit_cluster(grid, pose, clusters[0], now)
                    return self._steer_toward(
                        grid, pose, waypoint, target, allow_reverse=True
                    )
                self._last_path_source = 'none'
                self._last_world_path = ()
                self._last_selected_utility = None
                if live_obstacles and self._has_unblocked_clusters(grid, pose, escape_cell, map_inflated):
                    self._pause_progress_watchdog(pose, now)
                    return ExplorationProposal('waiting', 0.0, 0.0, None)
                return ExplorationProposal('exhausted', 0.0, 0.0, None)

            if start in live_obstacles:
                self._last_path_source = 'none'
                self._last_world_path = ()
                self._last_cluster_count = 0
                self._last_selected_utility = None
                self._pause_progress_watchdog(pose, now)
                return ExplorationProposal('waiting', 0.0, 0.0, None)

            # Narrow corridor fallback when no cell outside map inflation is reachable.
            return self._select_and_follow_cluster(
                grid,
                pose,
                start,
                blocked=live_obstacles,
                unblocked_check_blocked=set(),
                live_obstacles=live_obstacles,
                now=now,
            )

        return self._select_and_follow_cluster(
            grid,
            pose,
            start,
            blocked=safe_blocked,
            unblocked_check_blocked=map_inflated,
            live_obstacles=live_obstacles,
            now=now,
        )

    def _select_and_follow_cluster(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        start: tuple[int, int],
        *,
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        unblocked_check_blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        live_obstacles: set[tuple[int, int]],
        now: float,
    ) -> ExplorationProposal:
        clusters, parent = self._extract_frontier_clusters(
            grid, pose, start, blocked, hard_frontier_blocked=live_obstacles
        )
        remaining = len(clusters)
        self._last_cluster_count = remaining
        for chosen in clusters:
            target = chosen.target_cell
            path = _reconstruct_path(parent, chosen.approach_cell) + ([target] if chosen.direct else [])
            self._commit_cluster(grid, pose, chosen, now)
            proposal = self._follow_frontier_path(
                grid, pose, start, path, target, blocked=blocked, live_obstacles=live_obstacles
            )
            if proposal.status == 'exploring':
                self._consecutive_nav_failures = 0
                self._nav_failure_target = None
                return proposal
            if self._nav_failure_target == target:
                self._consecutive_nav_failures += 1
            else:
                self._nav_failure_target = target
                self._consecutive_nav_failures = 1
            if self._consecutive_nav_failures < self._max_nav_failures:
                self._pause_progress_watchdog(pose, now)
                return proposal
            self._add_blacklist(self._cell_to_world(grid, target), grid.map_id, now, 'nav2_unreachable')
            self._consecutive_nav_failures = 0
            self._nav_failure_target = None
            self._clear_committed_target()
            self._reset_progress_watchdog()
            self.invalidate_cache()
            remaining -= 1
            self._last_cluster_count = remaining

        self._clear_committed_target()
        self._reset_progress_watchdog()
        self._last_path_source = 'none'
        self._last_world_path = ()
        self._last_selected_utility = None
        if live_obstacles and self._has_unblocked_clusters(grid, pose, start, unblocked_check_blocked):
            return ExplorationProposal('waiting', 0.0, 0.0, None)
        return ExplorationProposal('exhausted', 0.0, 0.0, None)

    def _follow_frontier_path(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        start: tuple[int, int],
        bfs_path: list[tuple[int, int]],
        target: tuple[int, int],
        *,
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        live_obstacles: set[tuple[int, int]],
    ) -> ExplorationProposal:
        if self._global_planner is not None:
            world_path = self._plan_with_global_planner(grid, pose, target, live_obstacles)
            if world_path is not None:
                self._last_path_source = 'nav2_navfn'
                self._last_world_path = tuple(world_path)
                wx, wy = self._select_world_waypoint(
                    grid, pose, start, world_path, live_obstacles, target
                )
                return self._steer_toward_point(wx, wy, pose, target)
            if not self._fallback_to_bfs:
                self._last_path_source = 'none'
                self._last_world_path = ()
                return ExplorationProposal('waiting', 0.0, 0.0, None)

        self._last_path_source = 'bfs'
        self._last_world_path = tuple(self._cell_to_world(grid, c) for c in bfs_path)
        waypoint = self._select_waypoint(grid, bfs_path, blocked)
        return self._steer_toward(grid, pose, waypoint, target)
