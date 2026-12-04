"""ROS 2 Nav2 ComputePathToPose action client for nav2_navfn_planner::NavfnPlanner."""
from dataclasses import dataclass
from math import cos, sin
from time import monotonic
from typing import Callable, Protocol

from .laptop_mapping_models import PoseEstimate


class GlobalPathPlanner(Protocol):
    """Protocol for global path planners returning world-frame (x, y) waypoints."""

    def plan_path(
        self,
        start: PoseEstimate,
        goal_xy: tuple[float, float],
        frame_id: str,
    ) -> list[tuple[float, float]] | None:
        ...


@dataclass(frozen=True)
class PlannerResultStatus:
    """Observability record for the latest Nav2 planner call."""

    ok: bool
    error_code: int
    error_msg: str
    path_length: int = 0


class Nav2PlannerClient:
    """Bounded-wait ROS 2 action client for Nav2 planner_server (NavfnPlanner)."""

    def __init__(
        self,
        node,
        *,
        action_name: str = '/compute_path_to_pose',
        planner_id: str = 'GridBased',
        use_start: bool = True,
        timeout_sec: float = 0.15,
        non_blocking: bool = False,
        spin_once: Callable[[float], None] | None = None,
        action_client=None,
    ):
        from nav2_msgs.action import ComputePathToPose
        from rclpy.action import ActionClient

        self._node = node
        self._action_name = action_name
        self._planner_id = planner_id
        self._use_start = use_start
        self._timeout_sec = max(0.01, float(timeout_sec))
        self._non_blocking = bool(non_blocking)
        self._spin_once = spin_once
        self._ComputePathToPose = ComputePathToPose
        self._client = (
            action_client
            if action_client is not None
            else ActionClient(node, ComputePathToPose, action_name)
        )
        self._last_status = PlannerResultStatus(ok=False, error_code=0, error_msg='uninitialized')
        self._inflight_send = None
        self._inflight_handle = None
        self._inflight_result = None
        self._inflight_deadline = 0.0
        self._inflight_goal: tuple[float, float, str] | None = None

    @property
    def action_name(self) -> str:
        return self._action_name

    @property
    def planner_id(self) -> str:
        return self._planner_id

    @property
    def last_status(self) -> PlannerResultStatus:
        return self._last_status

    def is_ready(self) -> bool:
        return bool(self._client.server_is_ready())

    def _spin_step(self, timeout_sec: float) -> None:
        if self._spin_once is not None:
            self._spin_once(timeout_sec)
        else:
            import rclpy

            rclpy.spin_once(self._node, timeout_sec=timeout_sec)

    def _wait_future(self, future, deadline: float) -> bool:
        while not future.done():
            remaining = deadline - monotonic()
            if remaining <= 0.0:
                return False
            self._spin_step(min(remaining, 0.005))
        return True

    def _build_goal(
        self,
        start: PoseEstimate,
        goal_xy: tuple[float, float],
        frame_id: str,
    ):
        goal_msg = self._ComputePathToPose.Goal()
        stamp = self._node.get_clock().now().to_msg()

        goal_msg.planner_id = self._planner_id
        goal_msg.use_start = self._use_start

        goal_msg.start.header.stamp = stamp
        goal_msg.start.header.frame_id = frame_id
        goal_msg.start.pose.position.x = float(start.x)
        goal_msg.start.pose.position.y = float(start.y)
        goal_msg.start.pose.position.z = 0.0
        goal_msg.start.pose.orientation.x = 0.0
        goal_msg.start.pose.orientation.y = 0.0
        goal_msg.start.pose.orientation.z = sin(0.5 * start.yaw)
        goal_msg.start.pose.orientation.w = cos(0.5 * start.yaw)

        goal_msg.goal.header.stamp = stamp
        goal_msg.goal.header.frame_id = frame_id
        goal_msg.goal.pose.position.x = float(goal_xy[0])
        goal_msg.goal.pose.position.y = float(goal_xy[1])
        goal_msg.goal.pose.position.z = 0.0
        goal_msg.goal.pose.orientation.w = 1.0
        return goal_msg

    def _clear_inflight(self, *, cancel: bool = False) -> None:
        if cancel and self._inflight_handle is not None:
            fn = getattr(self._inflight_handle, 'cancel_goal_async', None)
            if callable(fn):
                fn()
        self._inflight_send = None
        self._inflight_handle = None
        self._inflight_result = None
        self._inflight_deadline = 0.0
        self._inflight_goal = None

    def _parse_wrapped_result(self, wrapped) -> list[tuple[float, float]] | None:
        result = None if wrapped is None else wrapped.result
        if result is None:
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=int(self._ComputePathToPose.Result.UNKNOWN),
                error_msg='planner_server returned empty result wrapper',
            )
            return None

        error_code = int(getattr(result, 'error_code', 0))
        error_msg = str(getattr(result, 'error_msg', ''))
        poses = list(result.path.poses) if result.path is not None else []
        if error_code != int(self._ComputePathToPose.Result.NONE) or not poses:
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=error_code,
                error_msg=error_msg or 'planner_server returned empty path',
            )
            return None

        waypoints = [
            (float(pose_stamped.pose.position.x), float(pose_stamped.pose.position.y))
            for pose_stamped in poses
        ]
        self._last_status = PlannerResultStatus(
            ok=True,
            error_code=int(self._ComputePathToPose.Result.NONE),
            error_msg='',
            path_length=len(waypoints),
        )
        return waypoints

    def _plan_path_non_blocking(
        self,
        start: PoseEstimate,
        goal_xy: tuple[float, float],
        frame_id: str,
    ) -> list[tuple[float, float]] | None:
        self._spin_step(0.0)
        now = monotonic()
        goal_key = (round(goal_xy[0], 3), round(goal_xy[1], 3), frame_id)

        if self._inflight_send is not None or self._inflight_result is not None:
            if self._inflight_goal != goal_key:
                self._clear_inflight(cancel=True)
            elif now >= self._inflight_deadline:
                self._clear_inflight(cancel=True)
                self._last_status = PlannerResultStatus(
                    ok=False,
                    error_code=int(self._ComputePathToPose.Result.TIMEOUT),
                    error_msg='non-blocking planner_server request timed out',
                )
            else:
                if self._inflight_send is not None and self._inflight_send.done():
                    goal_handle = self._inflight_send.result()
                    self._inflight_send = None
                    if goal_handle is None or not goal_handle.accepted:
                        self._clear_inflight()
                        self._last_status = PlannerResultStatus(
                            ok=False,
                            error_code=int(self._ComputePathToPose.Result.GOAL_REJECTED),
                            error_msg='planner_server rejected ComputePathToPose goal',
                        )
                    else:
                        self._inflight_handle = goal_handle
                        self._inflight_result = goal_handle.get_result_async()
                if self._inflight_result is not None and self._inflight_result.done():
                    wrapped = self._inflight_result.result()
                    self._clear_inflight()
                    return self._parse_wrapped_result(wrapped)
                return None

        goal_msg = self._build_goal(start, goal_xy, frame_id)
        self._inflight_send = self._client.send_goal_async(goal_msg)
        self._inflight_handle = None
        self._inflight_result = None
        self._inflight_deadline = now + max(self._timeout_sec, 0.5)
        self._inflight_goal = goal_key
        return None

    def plan_path(
        self,
        start: PoseEstimate,
        goal_xy: tuple[float, float],
        frame_id: str,
    ) -> list[tuple[float, float]] | None:
        if not self._client.server_is_ready():
            self._clear_inflight()
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=int(self._ComputePathToPose.Result.SEND_GOAL_FAILURE),
                error_msg='planner_server action not ready',
            )
            return None

        if self._non_blocking:
            return self._plan_path_non_blocking(start, goal_xy, frame_id)

        deadline = monotonic() + self._timeout_sec
        goal_msg = self._build_goal(start, goal_xy, frame_id)
        send_future = self._client.send_goal_async(goal_msg)
        if not self._wait_future(send_future, deadline):
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=int(self._ComputePathToPose.Result.TIMEOUT),
                error_msg='timed out waiting for planner_server goal acceptance',
            )
            return None

        goal_handle = send_future.result()
        if goal_handle is None or not goal_handle.accepted:
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=int(self._ComputePathToPose.Result.GOAL_REJECTED),
                error_msg='planner_server rejected ComputePathToPose goal',
            )
            return None

        result_future = goal_handle.get_result_async()
        if not self._wait_future(result_future, deadline):
            cancel = getattr(goal_handle, 'cancel_goal_async', None)
            if callable(cancel):
                cancel()
            self._last_status = PlannerResultStatus(
                ok=False,
                error_code=int(self._ComputePathToPose.Result.TIMEOUT),
                error_msg='timed out waiting for planner_server path result',
            )
            return None

        return self._parse_wrapped_result(result_future.result())

    def close(self) -> None:
        self._clear_inflight(cancel=True)
        destroy = getattr(self._client, 'destroy', None)
        if callable(destroy):
            destroy()
