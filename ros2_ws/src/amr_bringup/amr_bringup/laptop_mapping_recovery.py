"""Stationary multi-scan relocalization controller for U2 charging recovery."""
from dataclasses import dataclass
from math import atan2, cos, floor, hypot, pi, radians, sin

from .laptop_mapping_models import OccupancyGrid, PoseEstimate, RecoveryAttempt
from .simulation_adapter import Lidar


MIN_INLIER_FRACTION = 0.80
MIN_COMPETITOR_MARGIN = 0.10
REQUIRED_CONSECUTIVE_SCANS = 3
FROZEN_TRANSLATION_TOL_M = 0.10
FROZEN_HEADING_TOL_RAD = radians(5.0)
MIN_NONPARALLEL_WALL_SEGMENTS = 2


def wrapped_heading_error_rad(a: float, b: float) -> float:
    return abs(atan2(sin(a - b), cos(a - b)))


@dataclass(frozen=True)
class PoseClusterHypothesis:
    x: float
    y: float
    yaw: float
    inlier_fraction: float


@dataclass(frozen=True)
class RecoveryScanEvidence:
    stationary: bool
    nonparallel_wall_segments: int
    clusters: tuple[PoseClusterHypothesis, ...]


def _count_nonparallel_segments(points: list[tuple[float, float]]) -> int:
    if len(points) < 3:
        return 0
    angles: list[float] = []
    for idx in range(len(points)):
        x1, y1 = points[idx]
        x2, y2 = points[(idx + 1) % len(points)]
        dist = hypot(x2 - x1, y2 - y1)
        if 0.02 <= dist <= 0.45:
            theta = atan2(y2 - y1, x2 - x1) % pi
            angles.append(theta)
    if not angles:
        return 0
    buckets: dict[int, int] = {}
    for theta in angles:
        b = int(round(theta / radians(15.0))) % 12
        buckets[b] = buckets.get(b, 0) + 1
    distinct: list[float] = []
    for b, count in sorted(buckets.items(), key=lambda item: item[1], reverse=True):
        if count < 2:
            continue
        ang = b * radians(15.0)
        if all(min(abs(ang - d), pi - abs(ang - d)) >= radians(20.0) for d in distinct):
            distinct.append(ang)
    return len(distinct)


def match_scan_to_map(
    grid: OccupancyGrid,
    lidar: Lidar,
    *,
    stationary: bool,
) -> RecoveryScanEvidence:
    """Matches a fresh LiDAR scan against a committed occupancy grid without ground-truth pose."""
    denom = len(lidar.ranges)
    if denom == 0:
        return RecoveryScanEvidence(stationary=stationary, nonparallel_wall_segments=0, clusters=())

    pts: list[tuple[float, float]] = []
    for idx, dist in enumerate(lidar.ranges):
        if dist is not None and lidar.range_min <= dist < lidar.range_max - 1e-3:
            ang = lidar.angle_start + idx * lidar.angle_increment
            pts.append((dist * cos(ang), dist * sin(ang)))

    nonparallel = _count_nonparallel_segments(pts)
    if not pts or nonparallel < MIN_NONPARALLEL_WALL_SEGMENTS:
        return RecoveryScanEvidence(stationary=stationary, nonparallel_wall_segments=nonparallel, clusters=())

    w, _h, res = grid.width, grid.height, grid.resolution
    ox, oy = grid.origin
    occ: set[tuple[int, int]] = set()
    free: list[tuple[int, int]] = []
    for idx, val in enumerate(grid.cells):
        cx, cy = idx % w, idx // w
        if val == 100:
            occ.add((cx, cy))
        elif val == 0:
            free.append((cx, cy))

    if not occ or not free:
        return RecoveryScanEvidence(stationary=stationary, nonparallel_wall_segments=nonparallel, clusters=())

    dilated: set[tuple[int, int]] = set()
    for cx, cy in occ:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                dilated.add((cx + dx, cy + dy))

    stride = 1 if len(free) <= 400 else max(2, int(round(0.20 / res)))
    sampled_free = [cell for cell in free if (cell[0] % stride == 0 and cell[1] % stride == 0)] or free

    inv_res = 1.0 / res
    coarse_headings = [(-pi + i * radians(15.0)) for i in range(24)]
    heading_rot = [(yaw, cos(yaw), sin(yaw)) for yaw in coarse_headings]

    def _score_coarse(px: float, py: float, cyaw: float, syaw: float) -> float:
        hits = 0
        for lx, ly in pts:
            wx = px + lx * cyaw - ly * syaw
            wy = py + lx * syaw + ly * cyaw
            if (int(floor((wx - ox) * inv_res)), int(floor((wy - oy) * inv_res))) in dilated:
                hits += 1
        return hits / denom

    tol_sq = (res * 0.85) ** 2

    def _score_fine(px: float, py: float, cyaw: float, syaw: float) -> tuple[float, float]:
        hits = 0
        dist_sum = 0.0
        for lx, ly in pts:
            wx = px + lx * cyaw - ly * syaw
            wy = py + lx * syaw + ly * cyaw
            gx = int(floor((wx - ox) * inv_res))
            gy = int(floor((wy - oy) * inv_res))
            best_d2 = tol_sq + 1.0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    ncx, ncy = gx + dx, gy + dy
                    if (ncx, ncy) in occ:
                        ccx = ox + (ncx + 0.5) * res
                        ccy = oy + (ncy + 0.5) * res
                        d2 = (wx - ccx) ** 2 + (wy - ccy) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
            if best_d2 <= tol_sq:
                hits += 1
                dist_sum += best_d2
        return (hits / denom, -dist_sum)

    coarse_peaks: list[tuple[float, float, float, float]] = []
    for cx, cy in sampled_free:
        px = ox + (cx + 0.5) * res
        py = oy + (cy + 0.5) * res
        for yaw, cyaw, syaw in heading_rot:
            frac = _score_coarse(px, py, cyaw, syaw)
            if frac >= 0.55:
                coarse_peaks.append((frac, px, py, yaw))

    coarse_peaks.sort(key=lambda item: item[0], reverse=True)
    # Merge adjacent coarse cells belonging to the same pose mode before fine refinement.
    basin_xy = max(FROZEN_TRANSLATION_TOL_M * 2.5, res * 2.5)
    basin_yaw = radians(25.0)
    basins: list[tuple[float, float, float, float]] = []
    for peak in coarse_peaks:
        _, px, py, yaw = peak
        if all(
            hypot(px - bx, py - by) > basin_xy
            or wrapped_heading_error_rad(yaw, byaw) > basin_yaw
            for _, bx, by, byaw in basins
        ):
            basins.append(peak)
            if len(basins) >= 16:
                break

    refined: list[tuple[float, float, PoseClusterHypothesis]] = []
    step_xy = res * 0.5
    fine_offsets = (-2.0 * step_xy, -step_xy, 0.0, step_xy, 2.0 * step_xy)
    fine_dyaws = tuple(radians(deg) for deg in (-7.5, -5.0, -2.5, 0.0, 2.5, 5.0, 7.5))
    for _, bx, by, byaw in basins:
        best_key = (-1.0, float('-inf'))
        best_pose = (bx, by, byaw)
        for dx in fine_offsets:
            for dy in fine_offsets:
                tx, ty = bx + dx, by + dy
                for dyaw in fine_dyaws:
                    tyaw = atan2(sin(byaw + dyaw), cos(byaw + dyaw))
                    key = _score_fine(tx, ty, cos(tyaw), sin(tyaw))
                    if key > best_key:
                        best_key = key
                        best_pose = (tx, ty, tyaw)
        refined.append(
            (best_key[0], best_key[1], PoseClusterHypothesis(best_pose[0], best_pose[1], best_pose[2], best_key[0]))
        )

    refined.sort(key=lambda item: (item[0], item[1]), reverse=True)
    clusters: list[PoseClusterHypothesis] = []
    for _, _, hyp in refined:
        if all(
            hypot(hyp.x - existing.x, hyp.y - existing.y) > basin_xy
            or wrapped_heading_error_rad(hyp.yaw, existing.yaw) > basin_yaw
            for existing in clusters
        ):
            clusters.append(hyp)
    return RecoveryScanEvidence(
        stationary=stationary,
        nonparallel_wall_segments=nonparallel,
        clusters=tuple(clusters),
    )


class RecoveryController:
    """Evaluates consecutive stationary LiDAR scan clusters within one 60s episode deadline."""

    def __init__(self):
        self._attempt: RecoveryAttempt | None = None
        self._consistent_poses: list[PoseClusterHypothesis] = []

    @property
    def active_attempt(self) -> RecoveryAttempt | None:
        return self._attempt

    def start_attempt(self, attempt_id: str, session_id: str, map_id: str, now_ns: int) -> RecoveryAttempt:
        self._attempt = RecoveryAttempt.start(attempt_id, session_id, map_id, started_at=now_ns)
        self._consistent_poses = []
        return self._attempt

    def cancel(self) -> RecoveryAttempt | None:
        if self._attempt is None or self._attempt.outcome != 'active':
            return self._attempt
        self._attempt = self._attempt.finish('cancelled')
        self._consistent_poses = []
        return self._attempt

    def check_deadline(self, now_ns: int) -> RecoveryAttempt | None:
        if self._attempt is None or self._attempt.outcome != 'active':
            return self._attempt
        if now_ns >= self._attempt.deadline:
            self._attempt = self._attempt.finish('failed')
            self._consistent_poses = []
        return self._attempt

    def evaluate_scan(
        self,
        evidence: RecoveryScanEvidence,
        *,
        now_ns: int,
        frame_id: str = 'map',
    ) -> RecoveryAttempt | None:
        if self._attempt is None or self._attempt.outcome != 'active':
            return self._attempt
        if now_ns >= self._attempt.deadline:
            return self.check_deadline(now_ns)

        if (
            not evidence.stationary
            or evidence.nonparallel_wall_segments < MIN_NONPARALLEL_WALL_SEGMENTS
            or not evidence.clusters
        ):
            self._consistent_poses.clear()
            return self._attempt

        ranked = sorted(evidence.clusters, key=lambda c: c.inlier_fraction, reverse=True)
        best = ranked[0]
        if best.inlier_fraction < MIN_INLIER_FRACTION:
            self._consistent_poses.clear()
            return self._attempt

        if len(ranked) > 1 and (best.inlier_fraction - ranked[1].inlier_fraction) <= MIN_COMPETITOR_MARGIN:
            self._consistent_poses.clear()
            return self._attempt

        if self._consistent_poses:
            anchor = self._consistent_poses[0]
            dist = hypot(best.x - anchor.x, best.y - anchor.y)
            heading = wrapped_heading_error_rad(best.yaw, anchor.yaw)
            if dist > FROZEN_TRANSLATION_TOL_M or heading > FROZEN_HEADING_TOL_RAD:
                self._consistent_poses = [best]
                return self._attempt

        self._consistent_poses.append(best)
        if len(self._consistent_poses) >= REQUIRED_CONSECUTIVE_SCANS:
            n = len(self._consistent_poses)
            avg_x = sum(p.x for p in self._consistent_poses) / n
            avg_y = sum(p.y for p in self._consistent_poses) / n
            avg_yaw = atan2(
                sum(sin(p.yaw) for p in self._consistent_poses),
                sum(cos(p.yaw) for p in self._consistent_poses),
            )
            pose = PoseEstimate(frame_id, avg_x, avg_y, avg_yaw, True, now_ns)
            self._attempt = self._attempt.finish('succeeded', candidate_pose=pose)
            self._consistent_poses.clear()
        return self._attempt
