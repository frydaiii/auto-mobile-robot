"""Frontier-based exploration planner distinguishing live waiting from proven exhaustion."""
from collections import deque
from dataclasses import dataclass
from math import atan2, cos, floor, pi

from .laptop_mapping_models import OccupancyGrid, PoseEstimate


@dataclass(frozen=True)
class ExplorationProposal:
    status: str  # 'exploring' | 'waiting' | 'exhausted'
    linear_mps: float
    angular_radps: float
    target_cell: tuple[int, int] | None = None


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
    """Selects reachable unknown frontiers via obstacle-inflated paths and safe waypoint following."""

    def __init__(
        self,
        max_linear_mps: float = 0.12,
        max_angular_radps: float = 0.5,
        obstacle_clearance_m: float = 0.22,
    ):
        self._max_linear = max_linear_mps
        self._max_angular = max_angular_radps
        self._obstacle_clearance_m = obstacle_clearance_m
        self._cached_cells: tuple[int, ...] | None = None
        self._cached_key: tuple[int, int, float] | None = None
        self._cached_inflated: frozenset[tuple[int, int]] = frozenset()

    def _pose_to_cell(self, grid: OccupancyGrid, pose: PoseEstimate) -> tuple[int, int] | None:
        cx = int(floor((pose.x - grid.origin[0]) / grid.resolution))
        cy = int(floor((pose.y - grid.origin[1]) / grid.resolution))
        if 0 <= cx < grid.width and 0 <= cy < grid.height:
            return (cx, cy)
        return None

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

    def _find_frontier_path(
        self,
        grid: OccupancyGrid,
        start: tuple[int, int],
        blocked: set[tuple[int, int]] | frozenset[tuple[int, int]],
        *,
        hard_frontier_blocked: set[tuple[int, int]] | frozenset[tuple[int, int]] | None = None,
    ) -> tuple[list[tuple[int, int]], tuple[int, int]] | None:
        width, height = grid.width, grid.height
        cells = grid.cells
        frontier_blocked = blocked if hard_frontier_blocked is None else hard_frontier_blocked
        parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        queue = deque([start])
        fallback: tuple[list[tuple[int, int]], tuple[int, int]] | None = None
        while queue:
            cx, cy = queue.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                nxt = (nx, ny)
                if nxt in parent:
                    continue
                val = cells[ny * width + nx]
                if val == -1:
                    if nxt not in blocked:
                        parent[nxt] = (cx, cy)
                        return _reconstruct_path(parent, nxt), nxt
                    if fallback is None and (cx, cy) != start and nxt not in frontier_blocked:
                        fallback = (_reconstruct_path(parent, (cx, cy)), nxt)
                    continue
                if nxt in blocked:
                    continue
                if val == 0:
                    parent[nxt] = (cx, cy)
                    queue.append(nxt)
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                nxt = (nx, ny)
                if nxt in blocked or nxt in parent:
                    continue
                if cells[ny * width + nx] != 0:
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
                parent[nxt] = (cx, cy)
                queue.append(nxt)
        return fallback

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

    def _steer_toward(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate,
        waypoint: tuple[int, int],
        target: tuple[int, int],
        *,
        allow_reverse: bool = False,
    ) -> ExplorationProposal:
        wx = grid.origin[0] + (waypoint[0] + 0.5) * grid.resolution
        wy = grid.origin[1] + (waypoint[1] + 0.5) * grid.resolution
        heading_error = _wrap_angle(atan2(wy - pose.y, wx - pose.x) - pose.yaw)
        if allow_reverse and abs(heading_error) > 2.35:
            reverse_error = _wrap_angle(heading_error - pi)
            angular = max(-self._max_angular, min(self._max_angular, 1.5 * reverse_error))
            return ExplorationProposal('exploring', -0.6 * self._max_linear, angular, target)
        angular = max(-self._max_angular, min(self._max_angular, 1.5 * heading_error))
        linear = self._max_linear * max(0.35, cos(heading_error)) if abs(heading_error) < 0.65 else 0.0
        return ExplorationProposal('exploring', linear, angular, target)

    def propose(
        self,
        grid: OccupancyGrid,
        pose: PoseEstimate | None,
        *,
        live_obstacles: set[tuple[int, int]],
    ) -> ExplorationProposal:
        if pose is None or not pose.valid:
            return ExplorationProposal('waiting', 0.0, 0.0, None)
        start = self._pose_to_cell(grid, pose)
        if start is None:
            return ExplorationProposal('waiting', 0.0, 0.0, None)

        map_inflated = self._inflate_occupied(grid)
        safe_blocked = map_inflated | live_obstacles

        if start in safe_blocked:
            escape_steps = max(4, int(round(self._obstacle_clearance_m / grid.resolution)) + 3)
            hard_blocked: set[tuple[int, int]] = set() if start in live_obstacles else live_obstacles
            escape_path = self._find_escape_path(grid, start, safe_blocked, hard_blocked, escape_steps)
            if escape_path is not None:
                escape_cell = escape_path[-1]
                found = self._find_frontier_path(
                    grid, escape_cell, safe_blocked, hard_frontier_blocked=live_obstacles
                )
                if found is not None:
                    _, target = found
                    waypoint = escape_path[min(len(escape_path) - 1, 2)]
                    return self._steer_toward(
                        grid, pose, waypoint, target, allow_reverse=True
                    )
                if (
                    live_obstacles
                    and self._find_frontier_path(
                        grid, escape_cell, map_inflated, hard_frontier_blocked=set()
                    ) is not None
                ):
                    return ExplorationProposal('waiting', 0.0, 0.0, None)
                return ExplorationProposal('exhausted', 0.0, 0.0, None)

            if start in live_obstacles:
                return ExplorationProposal('waiting', 0.0, 0.0, None)

            # Narrow corridor fallback when no cell outside map inflation is reachable.
            found = self._find_frontier_path(grid, start, live_obstacles)
            if found is None:
                if live_obstacles and self._find_frontier_path(grid, start, set()) is not None:
                    return ExplorationProposal('waiting', 0.0, 0.0, None)
                return ExplorationProposal('exhausted', 0.0, 0.0, None)
            path, target = found
            waypoint = self._select_waypoint(grid, path, live_obstacles)
            return self._steer_toward(grid, pose, waypoint, target)

        found = self._find_frontier_path(
            grid, start, safe_blocked, hard_frontier_blocked=live_obstacles
        )
        if found is None:
            if (
                live_obstacles
                and self._find_frontier_path(
                    grid, start, map_inflated, hard_frontier_blocked=set()
                ) is not None
            ):
                return ExplorationProposal('waiting', 0.0, 0.0, None)
            return ExplorationProposal('exhausted', 0.0, 0.0, None)

        path, target = found
        waypoint = self._select_waypoint(grid, path, safe_blocked)
        return self._steer_toward(grid, pose, waypoint, target)
