"""Frontier-based exploration planner distinguishing live waiting from proven exhaustion."""
from collections import deque
from dataclasses import dataclass
from math import atan2, pi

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


class ExplorationPlanner:
    """Selects reachable unknown frontiers while avoiding live obstacles."""

    def __init__(self, max_linear_mps: float = 0.12, max_angular_radps: float = 0.5):
        self._max_linear = max_linear_mps
        self._max_angular = max_angular_radps

    def _pose_to_cell(self, grid: OccupancyGrid, pose: PoseEstimate) -> tuple[int, int] | None:
        cx = int((pose.x - grid.origin[0]) / grid.resolution)
        cy = int((pose.y - grid.origin[1]) / grid.resolution)
        if 0 <= cx < grid.width and 0 <= cy < grid.height:
            return (cx, cy)
        return None

    def _find_frontier(
        self,
        grid: OccupancyGrid,
        start: tuple[int, int],
        blocked: set[tuple[int, int]],
    ) -> tuple[int, int] | None:
        visited = {start}
        queue = deque([start])
        while queue:
            cx, cy = queue.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < grid.width and 0 <= ny < grid.height):
                    continue
                if (nx, ny) in blocked or (nx, ny) in visited:
                    continue
                val = grid.cells[ny * grid.width + nx]
                if val == -1:
                    return (nx, ny)
                if val == 0:
                    visited.add((nx, ny))
                    queue.append((nx, ny))
        return None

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
        if start is None or start in live_obstacles:
            return ExplorationProposal('waiting', 0.0, 0.0, None)

        target = self._find_frontier(grid, start, live_obstacles)
        if target is None:
            unblocked_target = self._find_frontier(grid, start, set()) if live_obstacles else None
            if unblocked_target is not None:
                return ExplorationProposal('waiting', 0.0, 0.0, None)
            return ExplorationProposal('exhausted', 0.0, 0.0, None)

        tx = grid.origin[0] + (target[0] + 0.5) * grid.resolution
        ty = grid.origin[1] + (target[1] + 0.5) * grid.resolution
        heading_error = _wrap_angle(atan2(ty - pose.y, tx - pose.x) - pose.yaw)
        angular = max(-self._max_angular, min(self._max_angular, heading_error))
        linear = self._max_linear if abs(heading_error) < 0.7 else 0.0
        return ExplorationProposal('exploring', linear, angular, target)
