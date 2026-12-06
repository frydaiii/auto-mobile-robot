"""U2 laptop mapping runtime service, C2 profile composition, and separated local IPC."""
from argparse import ArgumentParser
from dataclasses import asdict
import json
from math import atan2, cos, sin
import os
from pathlib import Path
import signal
import socket
from time import monotonic, monotonic_ns, sleep
from typing import Callable
import yaml

from .laptop_mapping_backend import (
    OdometryPoseTracker,
    SlamToolboxBackendAdapter,
    extract_live_obstacles,
)
from .laptop_mapping_models import CommandAcknowledgement, CommandRequest, OccupancyGrid, PoseEstimate
from .laptop_mapping_planner import ExplorationPlanner, ExplorationProposal
from .laptop_mapping_recovery import RecoveryController, match_scan_to_map
from .laptop_mapping_session import SessionCoordinator
from .laptop_mapping_store import MapStore
from .nav2_planner_client import GlobalPathPlanner, Nav2PlannerClient
from .simulation_adapter import Imu, Lidar, Observation, RobotObservations, WheelFeedback
from .simulation_mode_gate import FaultEvent, GateState, SimulationModeGate
from .simulation_profile_node import OperatorRequests, PACKET_MAX


SUPPORTED_PROFILES = ('simulation', 'physical')
SUPPORTED_C1_MAJOR = '1'
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping.yaml'


class ProfileConfigError(ValueError):
    """Raised when C2 profile composition fails closed at startup."""


def load_laptop_mapping_config(path: str | Path | None = None) -> dict:
    cfg_path = DEFAULT_CONFIG_PATH if path is None else Path(path)
    loaded = yaml.safe_load(cfg_path.read_text(encoding='utf-8'))
    if not isinstance(loaded, dict) or 'laptop_mapping' not in loaded:
        raise ProfileConfigError(f'invalid-config: missing laptop_mapping root in {cfg_path}')
    return loaded['laptop_mapping']


def validate_private_runtime_dir(path: str | Path) -> Path:
    runtime = Path(path)
    if (
        not runtime.is_absolute()
        or not runtime.is_dir()
        or runtime.is_symlink()
        or runtime.stat().st_uid != os.getuid()
        or runtime.stat().st_mode & 0o077
    ):
        raise ProfileConfigError('invalid-config: runtime_dir must be absolute and owner-only (0700)')
    return runtime


class DeterministicReturnProvider:
    """Optional C2-adjacent placement/return evidence provider (never exposes ground-truth pose)."""

    def __init__(self, *, supported: bool = True, stationary: bool = True):
        self._supported = supported
        self._stationary = stationary
        self._sequence = 0
        self._sampled_at_ns = 0

    def set_state(self, *, supported: bool, stationary: bool, sampled_at_ns: int) -> None:
        self._sequence += 1
        self._supported = supported
        self._stationary = stationary
        self._sampled_at_ns = sampled_at_ns

    def latest(self) -> tuple[bool, bool, int, int] | None:
        if self._sequence == 0:
            return None
        return (self._supported, self._stationary, self._sequence, self._sampled_at_ns)


def validate_c2_inputs(
    *,
    profile_id: str,
    robot_interface_version: str,
    adapter: RobotObservations | None,
    profile_config: dict | None = None,
) -> None:
    if profile_id not in SUPPORTED_PROFILES:
        raise ProfileConfigError(f'invalid-config: unsupported profileId {profile_id}')
    if adapter is None or not isinstance(adapter, RobotObservations):
        raise ProfileConfigError('missing-adapter: explicit C1 RobotObservations adapter required')
    major = str(robot_interface_version).split('.', 1)[0]
    if major != SUPPORTED_C1_MAJOR:
        raise ProfileConfigError(
            f'incompatible-version: robotInterfaceVersion {robot_interface_version} not compatible with 1.x'
        )
    if profile_config is not None and not isinstance(profile_config, dict):
        raise ProfileConfigError('invalid-config: profile_config must be a mapping')


def ros_occupancy_grid_to_model(map_id: str, msg) -> OccupancyGrid:
    """Converts a ROS nav_msgs/OccupancyGrid message to an immutable U2 OccupancyGrid."""
    cells = tuple(-1 if int(v) < 0 else (100 if int(v) >= 50 else 0) for v in msg.data)
    frame_id = msg.header.frame_id or 'map'
    origin = (float(msg.info.origin.position.x), float(msg.info.origin.position.y))
    return OccupancyGrid(
        map_id=map_id,
        frame_id=frame_id,
        width=int(msg.info.width),
        height=int(msg.info.height),
        resolution=float(msg.info.resolution),
        origin=origin,
        cells=cells,
    )


def observation_from_dict(data: dict) -> Observation:
    """Deserializes a JSON observation published by simulation_profile."""
    stream = data['stream']
    raw = data['payload']
    if stream == 'lidar':
        payload = Lidar(
            float(raw['angle_start']),
            float(raw['angle_increment']),
            float(raw['range_min']),
            float(raw['range_max']),
            tuple(None if value is None else float(value) for value in raw['ranges']),
        )
    elif stream == 'wheel_feedback':
        payload = WheelFeedback(
            float(raw['left_position']),
            float(raw['right_position']),
            float(raw['left_velocity']),
            float(raw['right_velocity']),
        )
    elif stream == 'imu':
        payload = Imu(
            tuple(float(v) for v in raw['angular_velocity']),
            tuple(float(v) for v in raw['linear_acceleration']),
        )
    else:
        raise ValueError(f'unsupported observation stream: {stream}')
    return Observation(
        str(data['source_epoch']),
        stream,
        int(data['sequence']),
        int(data['sampled_at_ns']),
        str(data['frame_id']),
        payload,
        int(data['capture_ns']),
    )


class RemoteSimulationGate:
    """Coordinator-side proxy speaking to simulation_profile over coordinator.sock."""

    def __init__(self, socket_path: str | Path, observations: RobotObservations, *, timeout: float = 0.5):
        self._path = Path(socket_path)
        self.observations = observations
        self._timeout = timeout
        self.epoch = 'unbound'

    def _call(self, payload: dict) -> dict | None:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
                peer.settimeout(self._timeout)
                peer.connect(str(self._path))
                peer.send(json.dumps(payload, allow_nan=False).encode('utf-8'))
                raw = peer.recv(PACKET_MAX)
            return json.loads(raw.decode('utf-8')) if raw else None
        except (OSError, ValueError):
            return None

    def advance(self, now=None) -> None:
        return None

    def snapshot(self) -> GateState:
        resp = self._call({'op': 'state'})
        if not isinstance(resp, dict) or 'gate_epoch' not in resp:
            fault = FaultEvent(self.epoch, 0, 0, 'coordinator unavailable', monotonic_ns())
            return GateState(self.epoch, 0, 'manual', 'stopped', fault, None)
        self.epoch = resp['gate_epoch']
        fault = None if resp.get('fault') is None else FaultEvent(**resp['fault'])
        pending = None if resp.get('pending') is None else FaultEvent(**resp['pending'])
        return GateState(self.epoch, int(resp['generation']), str(resp['mode']), str(resp['state']), fault, pending)

    def acknowledge(self, epoch: str, fault_id: int) -> bool:
        resp = self._call({'op': 'ack', 'epoch': epoch, 'fault_id': fault_id})
        return bool(isinstance(resp, dict) and resp.get('accepted'))

    def resume(self, request) -> str:
        resp = self._call({'op': 'resume', 'request': asdict(request)})
        return str(resp.get('disposition', 'ineligible')) if isinstance(resp, dict) else 'ineligible'

    def authorize(self, authorization) -> bool:
        resp = self._call({'op': 'authorize', 'authorization': asdict(authorization)})
        return bool(isinstance(resp, dict) and resp.get('accepted'))

    def admit(self, command, channel: str) -> bool:
        resp = self._call({'op': 'drive', 'command': asdict(command)})
        return bool(isinstance(resp, dict) and resp.get('accepted'))

    def stop(self) -> None:
        self._call({'op': 'stop'})

    def revoke(self) -> None:
        self._call({'op': 'stop'})


class RosSlamBridge:
    """Optional ROS 2 adapter bridging C1 observations to SLAM Toolbox /scan, /odom, /tf, and /map."""

    def __init__(
        self,
        node,
        *,
        map_frame: str = 'map',
        odom_frame: str = 'odom',
        base_frame: str = 'base_link',
        publish_inputs: bool = True,
        adapter: RobotObservations | None = None,
        subscribe_observations: bool = False,
    ):
        from geometry_msgs.msg import TransformStamped
        from nav_msgs.msg import OccupancyGrid as RosOccupancyGrid, Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
        from sensor_msgs.msg import LaserScan
        from std_msgs.msg import String
        from tf2_msgs.msg import TFMessage

        self._node = node
        self._executor = SingleThreadedExecutor()
        self._executor.add_node(node)
        self._map_frame = map_frame
        self._odom_frame = odom_frame
        self._base_frame = base_frame
        self.publish_inputs = publish_inputs
        self._adapter = adapter
        self._TransformStamped = TransformStamped
        self._TFMessage = TFMessage
        self._Odometry = Odometry
        self._LaserScan = LaserScan
        self._received_count = 0
        if publish_inputs:
            self._scan_pub = node.create_publisher(LaserScan, '/scan', 10)
            self._odom_pub = node.create_publisher(Odometry, '/odom', 10)
            self._tf_pub = node.create_publisher(TFMessage, '/tf', 10)
        else:
            self._scan_pub = self._odom_pub = self._tf_pub = None
            node.create_subscription(Odometry, '/odom', self._on_odom, 10)
        self._latest_map_msg = None
        self._map_version = 0
        self._consumed_version = 0
        self._map_to_odom = (0.0, 0.0, 0.0)
        self._last_odom = (0.0, 0.0, 0.0)
        self._has_map_tf = False
        node.create_subscription(RosOccupancyGrid, '/map', self._on_map, 10)
        node.create_subscription(TFMessage, '/tf', self._on_tf, 20)
        if subscribe_observations and adapter is not None:
            obs_qos = QoSProfile(
                reliability=QoSReliabilityPolicy.BEST_EFFORT,
                history=QoSHistoryPolicy.KEEP_LAST,
                depth=32,
            )
            node.create_subscription(
                String,
                '/simulation_profile/observation',
                self._on_observation,
                obs_qos,
            )

    @property
    def node(self):
        return self._node

    def _on_map(self, msg) -> None:
        self._latest_map_msg = msg
        self._map_version += 1
        self._received_count += 1

    def _on_odom(self, msg) -> None:
        q = msg.pose.pose.orientation
        yaw = atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        self._last_odom = (float(msg.pose.pose.position.x), float(msg.pose.pose.position.y), yaw)
        self._received_count += 1

    def _on_observation(self, msg) -> None:
        self._received_count += 1
        try:
            sample = observation_from_dict(json.loads(msg.data))
        except (ValueError, KeyError, TypeError):
            return
        if sample.source_epoch != self._adapter.epoch:
            self._adapter.reset(sample.source_epoch)
        self._adapter.accept(sample)

    def _on_tf(self, msg) -> None:
        self._received_count += 1
        for tf in msg.transforms:
            if tf.header.frame_id == self._map_frame and tf.child_frame_id == self._odom_frame:
                q = tf.transform.rotation
                yaw = atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
                self._map_to_odom = (float(tf.transform.translation.x), float(tf.transform.translation.y), yaw)
                self._has_map_tf = True

    def publish_observations(self, lidar_sample, pose: PoseEstimate, now_ns: int) -> None:
        if not self.publish_inputs:
            return
        stamp = self._node.get_clock().now().to_msg()
        self._last_odom = (pose.x, pose.y, pose.yaw)

        odom = self._Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = self._odom_frame
        odom.child_frame_id = self._base_frame
        odom.pose.pose.position.x = pose.x
        odom.pose.pose.position.y = pose.y
        odom.pose.pose.orientation.z = sin(0.5 * pose.yaw)
        odom.pose.pose.orientation.w = cos(0.5 * pose.yaw)
        self._odom_pub.publish(odom)

        tf_odom = self._TransformStamped()
        tf_odom.header = odom.header
        tf_odom.child_frame_id = self._base_frame
        tf_odom.transform.translation.x = pose.x
        tf_odom.transform.translation.y = pose.y
        tf_odom.transform.rotation = odom.pose.pose.orientation

        tf_lidar = self._TransformStamped()
        tf_lidar.header.stamp = odom.header.stamp
        tf_lidar.header.frame_id = self._base_frame
        tf_lidar.child_frame_id = lidar_sample.frame_id
        tf_lidar.transform.rotation.w = 1.0
        self._tf_pub.publish(self._TFMessage(transforms=[tf_odom, tf_lidar]))

        lidar = lidar_sample.payload
        scan = self._LaserScan()
        scan.header.stamp = odom.header.stamp
        scan.header.frame_id = lidar_sample.frame_id
        scan.angle_min = float(lidar.angle_start)
        scan.angle_increment = float(lidar.angle_increment)
        scan.angle_max = float(lidar.angle_start + lidar.angle_increment * max(0, len(lidar.ranges) - 1))
        scan.range_min = float(lidar.range_min)
        scan.range_max = float(lidar.range_max)
        scan.ranges = [float('inf') if r is None else float(r) for r in lidar.ranges]
        self._scan_pub.publish(scan)

    def poll(self, timeout_sec: float = 0.0, max_callbacks: int = 128) -> None:
        before = self._received_count
        self._executor.spin_once(timeout_sec=timeout_sec)
        for _ in range(max_callbacks - 1):
            if self._received_count == before:
                break
            before = self._received_count
            self._executor.spin_once(timeout_sec=0.0)

    def latest_snapshot(self, map_id: str, now_ns: int) -> tuple[OccupancyGrid, PoseEstimate | None] | None:
        if self._latest_map_msg is None or self._map_version == self._consumed_version:
            return None
        self._consumed_version = self._map_version
        grid = ros_occupancy_grid_to_model(map_id, self._latest_map_msg)
        mx, my, myaw = self._map_to_odom
        ox, oy, oyaw = self._last_odom
        px = mx + ox * cos(myaw) - oy * sin(myaw)
        py = my + ox * sin(myaw) + oy * cos(myaw)
        pyaw = atan2(sin(myaw + oyaw), cos(myaw + oyaw))
        pose = PoseEstimate(grid.frame_id, px, py, pyaw, True, now_ns) if self._has_map_tf else None
        return grid, pose


class LaptopMappingService:
    """Composes C1/C2 adapter, MapStore, Backend, Planner, Recovery, and separated local IPC."""

    def __init__(
        self,
        *,
        profile_id: str,
        robot_interface_version: str,
        adapter: RobotObservations | None,
        runtime_dir: str | Path,
        map_root: str | Path,
        return_provider: DeterministicReturnProvider | None = None,
        clock: Callable[[], int] = monotonic_ns,
        gate: SimulationModeGate | None = None,
        profile_config: dict | None = None,
        backend: SlamToolboxBackendAdapter | None = None,
        slam_bridge: RosSlamBridge | None = None,
        global_planner: GlobalPathPlanner | None = None,
    ):
        cfg = load_laptop_mapping_config() if profile_config is None else profile_config
        validate_c2_inputs(
            profile_id=profile_id,
            robot_interface_version=robot_interface_version,
            adapter=adapter,
            profile_config=cfg,
        )
        self._runtime_dir = validate_private_runtime_dir(runtime_dir)
        self.profile_id = profile_id
        self.robot_interface_version = robot_interface_version
        self.config = cfg
        self._adapter = adapter
        self._clock = clock
        self._return_provider = return_provider
        self._store = MapStore(map_root)
        self._backend = backend if backend is not None else SlamToolboxBackendAdapter()
        planner_cfg = cfg.get('planner', {}) if isinstance(cfg.get('planner'), dict) else {}
        self._planner_backend = str(planner_cfg.get('backend', 'bfs'))
        self._owned_global_planner = False
        if (
            global_planner is None
            and slam_bridge is not None
            and self._planner_backend == 'nav2_navfn'
        ):
            global_planner = Nav2PlannerClient(
                slam_bridge.node,
                action_name=str(planner_cfg.get('action_name', '/compute_path_to_pose')),
                planner_id=str(planner_cfg.get('planner_id', 'GridBased')),
                timeout_sec=float(planner_cfg.get('timeout_sec', 0.15)),
                non_blocking=True,
                spin_once=slam_bridge.poll,
            )
            self._owned_global_planner = True
        self._global_planner = global_planner
        self._planner = ExplorationPlanner(
            global_planner=global_planner,
            replan_interval_sec=float(planner_cfg.get('replan_interval_sec', 0.5)),
            waypoint_lookahead_m=float(planner_cfg.get('waypoint_lookahead_m', 0.35)),
            fallback_to_bfs=bool(planner_cfg.get('fallback_to_bfs', True)),
            min_frontier_cells=int(planner_cfg.get('min_frontier_cells', 1)),
            preferred_frontier_cells=int(planner_cfg.get('preferred_frontier_cells', 1)),
            gain_weight=float(planner_cfg.get('gain_weight', 1.0)),
            distance_weight=float(planner_cfg.get('distance_weight', 1.0)),
            heading_weight=float(planner_cfg.get('heading_weight', 0.35)),
            commitment_bonus=float(planner_cfg.get('commitment_bonus', 1.2)),
            commitment_radius_m=float(planner_cfg.get('commitment_radius_m', 0.40)),
            stuck_timeout_sec=float(planner_cfg.get('stuck_timeout_sec', 8.0)),
            progress_min_distance_m=float(planner_cfg.get('progress_min_distance_m', 0.12)),
            blacklist_radius_m=float(planner_cfg.get('blacklist_radius_m', 0.35)),
            blacklist_ttl_sec=float(planner_cfg.get('blacklist_ttl_sec', 30.0)),
            max_nav_failures=int(planner_cfg.get('max_nav_failures', 3)),
            clock=lambda: self._clock() * 1e-9,
        )
        self._recovery = RecoveryController()
        self._odometry = OdometryPoseTracker()
        self._slam_bridge = slam_bridge
        self._last_wheel_seq = -1
        self._last_lidar_seq = -1
        self._last_map_id: str | None = None
        self._last_proposal: ExplorationProposal | None = None
        self._renewable_proposal: ExplorationProposal | None = None
        self._gate = gate if gate is not None else SimulationModeGate(adapter, clock=clock)
        support_age_ns = int(float(cfg.get('support', {}).get('max_age_sec', 0.25)) * 1e9)
        self._coordinator = SessionCoordinator(
            store=self._store,
            backend=self._backend,
            gate=self._gate,
            recovery=self._recovery,
            clock=clock,
            profile_epoch=f'{profile_id}-{self._gate.epoch}',
            charging_return_supported=return_provider is not None,
            support_max_age_ns=support_age_ns,
        )
        # Separate local endpoints: operator commands vs read-only status/visualization.
        self._requests = OperatorRequests(self._runtime_dir / 'laptop_operator.sock', os.getuid())
        self._status_requests = OperatorRequests(self._runtime_dir / 'laptop_status.sock', os.getuid())

    @property
    def coordinator(self) -> SessionCoordinator:
        return self._coordinator

    @property
    def backend(self) -> SlamToolboxBackendAdapter:
        return self._backend

    @property
    def planner(self) -> ExplorationPlanner:
        return self._planner

    @property
    def gate(self) -> SimulationModeGate:
        return self._gate

    @property
    def store(self) -> MapStore:
        return self._store

    @property
    def odometry(self) -> OdometryPoseTracker:
        return self._odometry

    @property
    def last_proposal(self) -> ExplorationProposal | None:
        return self._last_proposal

    def __enter__(self) -> 'LaptopMappingService':
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def close(self) -> None:
        self._gate.revoke()
        self._requests.close()
        self._status_requests.close()
        self._store.close()
        if self._owned_global_planner and self._global_planner is not None:
            closer = getattr(self._global_planner, 'close', None)
            if callable(closer):
                closer()
        closer = getattr(self._adapter, 'close', None)
        if callable(closer):
            closer()

    def poll_return_provider(self) -> bool:
        if self._return_provider is None:
            return False
        sample = self._return_provider.latest()
        if sample is None:
            return False
        supported, stationary, sequence, sampled_at_ns = sample
        token = self._coordinator.charging_token
        if (
            supported
            and stationary
            and token is not None
            and self._coordinator.charging_ready
            and self._coordinator.saw_lift_after_token
        ):
            if self._coordinator.submit_return_evidence(token, sequence=sequence, sampled_at_ns=sampled_at_ns):
                return True
        return self._coordinator.update_support(
            supported=supported,
            stationary=stationary,
            sequence=sequence,
            sampled_at_ns=sampled_at_ns,
        )

    def poll_operator(self) -> None:
        self._requests.poll(self.handle_operator_payload)
        self._status_requests.poll(self.handle_readonly_payload)

    def _step_live_mapping(self) -> None:
        sess = self._coordinator.status()
        if sess.mapId == 'none' or sess.phase not in ('running', 'recovering'):
            self._renewable_proposal = None
            return
        if sess.mapId != self._last_map_id:
            self._last_wheel_seq = -1
            self._last_lidar_seq = -1
            self._last_map_id = sess.mapId
            self._renewable_proposal = None
            existing_pose = self._backend.live_map(sess.mapId).poseEstimate
            if existing_pose is not None and existing_pose.valid:
                self._odometry.set_pose(existing_pose)

        now = self._clock()
        health = self._adapter.health(now)
        if any(item.status != 'fresh' for item in health.values()):
            self._renewable_proposal = None
            return
        wheel_sample = health['wheel_feedback'].sample
        imu_sample = health['imu'].sample
        lidar_sample = health['lidar'].sample
        stationary = OdometryPoseTracker.is_stationary(wheel_sample.payload, imu_sample.payload)

        if wheel_sample.sequence > self._last_wheel_seq:
            self._odometry.update(wheel_sample.payload, imu_sample.payload, now)
            self._last_wheel_seq = wheel_sample.sequence

        if lidar_sample.sequence <= self._last_lidar_seq:
            if (
                sess.phase == 'running'
                and self._renewable_proposal is not None
                and self._renewable_proposal.status == 'exploring'
                and self._coordinator.can_admit_progress(now)
            ):
                self._coordinator.submit_drive_proposal(self._renewable_proposal)
            return
        self._last_lidar_seq = lidar_sample.sequence

        if sess.phase == 'recovering':
            committed = self._backend.live_map(sess.mapId).occupancy
            evidence = match_scan_to_map(committed, lidar_sample.payload, stationary=stationary)
            updated = self._coordinator.submit_recovery_scan(evidence)
            if updated.phase == 'running':
                recovered_pose = self._backend.live_map(sess.mapId).poseEstimate
                if recovered_pose is not None and recovered_pose.valid:
                    self._odometry.set_pose(recovered_pose)
            return

        if not self._coordinator.can_admit_progress(now):
            return

        pose = self._odometry.current_pose(valid=True)
        ros_updated = False
        if self._slam_bridge is not None:
            self._slam_bridge.publish_observations(lidar_sample, pose, now)
            self._slam_bridge.poll()
            snap = self._slam_bridge.latest_snapshot(sess.mapId, now)
            if snap is not None:
                ros_grid, ros_pose = snap
                if ros_pose is not None:
                    pose = ros_pose
                    self._odometry.set_pose(ros_pose)
                self._backend.ingest_ros_map(map_id=sess.mapId, grid=ros_grid, pose=pose, observed_at_ns=now)
                ros_updated = True

        if not ros_updated:
            self._backend.ingest_lidar_scan(
                map_id=sess.mapId,
                pose=pose,
                lidar=lidar_sample.payload,
                observed_at_ns=now,
            )

        live = self._backend.live_map(sess.mapId)
        live_obs = extract_live_obstacles(live.occupancy, pose, lidar_sample.payload)
        proposal = self._planner.propose(live.occupancy, pose, live_obstacles=live_obs)
        self._last_proposal = proposal
        self._renewable_proposal = proposal if proposal.status == 'exploring' else None
        if proposal.status == 'exhausted' and live.occupancy.cells.count(0) > 0:
            self._coordinator.complete_exploration()
        else:
            self._coordinator.submit_drive_proposal(proposal)

    def step_once(self) -> dict:
        """Single control/worker tick: polls ROS, providers, IPC, live observations, planner, gate, and saves."""
        if self._slam_bridge is not None:
            self._slam_bridge.poll()
        self.poll_return_provider()
        self.poll_operator()
        self._coordinator.tick()
        self._step_live_mapping()
        return self.status_snapshot()

    def handle_readonly_payload(self, payload: dict) -> dict:
        cmd = payload.get('command', '')
        if cmd not in ('status', 'inspect-map'):
            return asdict(CommandAcknowledgement(
                requestId=str(payload.get('requestId') or 'invalid'),
                disposition='rejected',
                reason='read-only endpoint permits status and inspect-map only',
            ))
        return self.handle_operator_payload(payload)

    def handle_operator_payload(self, payload: dict) -> dict:
        request_id = payload.get('requestId', '')
        command = payload.get('command', '')
        map_selector = payload.get('mapSelector')
        charging_intent = payload.get('chargingIntent', False)
        try:
            req = CommandRequest(
                requestId=request_id,
                command=command,
                mapSelector=map_selector,
                chargingIntent=charging_intent,
            )
        except ValueError as exc:
            ack = CommandAcknowledgement(
                requestId=request_id if isinstance(request_id, str) and request_id.strip() else 'invalid',
                disposition='rejected',
                reason=str(exc),
            )
            return asdict(ack)

        ack = self._coordinator.handle_command(req)
        result = asdict(ack)
        if req.command == 'status':
            result['status'] = self.status_snapshot()
        elif req.command == 'inspect-map' and ack.disposition == 'accepted':
            result['visualization'] = self.visualization_snapshot()
        return result

    def status_snapshot(self) -> dict:
        sess = self._coordinator.status()
        gate_state = self._gate.snapshot()
        return {
            'sessionId': sess.sessionId,
            'mapId': sess.mapId,
            'phase': sess.phase,
            'motionState': gate_state.state,
            'resumeRequired': sess.resumeRequired,
            'faultReason': sess.faultReason,
            'lastCommittedVersionId': sess.lastCommittedVersionId,
            'chargingReturnSupported': self._return_provider is not None,
            'chargingIntentAccepted': self._coordinator.charging_intent_accepted,
            'chargingReady': self._coordinator.charging_ready,
            'profileId': self.profile_id,
            'robotInterfaceVersion': self.robot_interface_version,
            'plannerBackend': self._planner_backend,
            'lastPathSource': self._planner.last_path_source,
            'frontierClusterCount': self._planner.last_cluster_count,
            'blacklistedTargets': self._planner.blacklisted_count,
        }

    def visualization_snapshot(self) -> dict:
        sess = self._coordinator.status()
        live = self._backend.live_map(sess.mapId)
        pose = live.poseEstimate
        return {
            'mapId': live.mapId,
            'frameId': live.occupancy.frame_id,
            'width': live.occupancy.width,
            'height': live.occupancy.height,
            'resolution': live.occupancy.resolution,
            'occupancy': list(live.occupancy.cells),
            'pose': None if pose is None else {'x': pose.x, 'y': pose.y, 'yaw': pose.yaw},
            'poseValidity': bool(pose is not None and pose.valid),
        }


def run_service_loop(
    svc: LaptopMappingService,
    *,
    tick_hz: float = 20.0,
    max_ticks: int | None = None,
    stop_flag: Callable[[], bool] | None = None,
) -> int:
    period = 1.0 / max(1.0, float(tick_hz))
    ticks = 0
    bridge = getattr(svc, '_slam_bridge', None)
    while True:
        started = monotonic()
        svc.step_once()
        ticks += 1
        if max_ticks is not None and ticks >= max_ticks:
            return 0
        if stop_flag is not None and stop_flag():
            return 0
        while True:
            remaining = period - (monotonic() - started)
            if remaining <= 0.0:
                break
            if stop_flag is not None and stop_flag():
                return 0
            if bridge is not None:
                bridge.poll(timeout_sec=min(remaining, 0.005))
            else:
                sleep(remaining)
                break


def main(argv=None) -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-dir', required=True)
    parser.add_argument('--map-root', required=True)
    parser.add_argument('--profile-id', default='simulation', choices=SUPPORTED_PROFILES)
    parser.add_argument('--config', default=str(DEFAULT_CONFIG_PATH))
    parser.add_argument('--coordinator-socket', default=None)
    parser.add_argument('--use-ros', action='store_true', default=False)
    parser.add_argument('--tick-hz', type=float, default=20.0)
    parser.add_argument('--once', action='store_true', default=False)
    args, ros_args = parser.parse_known_args(argv)
    if args.profile_id == 'physical':
        parser.error('use the physical_mapping entry point to inject the authenticated adapter')
    cfg = load_laptop_mapping_config(args.config)
    adapter = RobotObservations(f'{args.profile_id}-startup')
    provider = DeterministicReturnProvider()
    gate = None
    slam_bridge = None
    ros_node = None
    rclpy_mod = None
    stop_requested = [False]

    def _on_signal(*_):
        stop_requested[0] = True

    coord_socket = args.coordinator_socket
    if coord_socket is None and args.use_ros:
        coord_socket = str(Path(args.runtime_dir) / 'coordinator.sock')
    if coord_socket is not None:
        gate = RemoteSimulationGate(coord_socket, adapter)

    if args.use_ros:
        import rclpy

        rclpy_mod = rclpy
        rclpy_mod.init(args=ros_args or None)
        ros_node = rclpy_mod.create_node('laptop_mapping')
        slam_bridge = RosSlamBridge(
            ros_node,
            publish_inputs=False,
            adapter=adapter,
            subscribe_observations=True,
        )

    prev_sigterm = signal.signal(signal.SIGTERM, _on_signal)
    try:
        with LaptopMappingService(
            profile_id=args.profile_id,
            robot_interface_version=cfg['profile']['robot_interface_version'],
            adapter=adapter,
            runtime_dir=args.runtime_dir,
            map_root=args.map_root,
            return_provider=provider,
            gate=gate,
            profile_config=cfg,
            slam_bridge=slam_bridge,
        ) as svc:
            return run_service_loop(
                svc,
                tick_hz=args.tick_hz,
                max_ticks=1 if args.once else None,
                stop_flag=lambda: stop_requested[0] or (rclpy_mod is not None and not rclpy_mod.ok()),
            )
    except KeyboardInterrupt:
        return 0
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        if ros_node is not None:
            ros_node.destroy_node()
        if rclpy_mod is not None:
            rclpy_mod.try_shutdown()
