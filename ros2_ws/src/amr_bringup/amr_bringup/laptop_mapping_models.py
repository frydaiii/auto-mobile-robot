"""Domain models and shared identity/context validation for U2 laptop mapping."""
from collections import OrderedDict
from dataclasses import dataclass, replace
from math import isfinite
from typing import Any


RECOVERY_DEADLINE_NS = 60_000_000_000
SESSION_PHASES = (
    'ready',
    'running',
    'saving',
    'paused',
    'stopped',
    'recovering',
    'completed',
    'faulted',
)
RECOVERY_OUTCOMES = ('active', 'succeeded', 'failed', 'cancelled')
AUTHORIZATION_STATES = ('active', 'revoked', 'expired')
OPERATOR_COMMANDS = (
    'create-map',
    'select-map',
    'start',
    'resume',
    'pause',
    'stop',
    'inspect-map',
    'status',
)
DISPOSITIONS = ('accepted', 'rejected')
VALID_CELL_VALUES = (-1, 0, 100)


def _require_nonempty(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} must be a non-empty string')
    return value


def _require_int(value: int, field: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f'{field} must be an integer >= {minimum}')
    return value


def _require_finite(value: float, field: str) -> float:
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f'{field} must be finite')
    return float(value)


@dataclass(frozen=True)
class OccupancyGrid:
    """Framed 2D occupancy snapshot with explicit unknown (-1), free (0), and occupied (100)."""

    map_id: str
    frame_id: str
    width: int
    height: int
    resolution: float
    origin: tuple[float, float]
    cells: tuple[int, ...]
    origin_yaw: float = 0.0

    def __post_init__(self):
        _require_nonempty(self.map_id, 'map_id')
        _require_nonempty(self.frame_id, 'frame_id')
        _require_int(self.width, 'width', minimum=1)
        _require_int(self.height, 'height', minimum=1)
        res = _require_finite(self.resolution, 'resolution')
        if res <= 0.0:
            raise ValueError('resolution must be positive')
        if not isinstance(self.origin, tuple) or len(self.origin) != 2:
            raise ValueError('origin must be a 2-tuple')
        _require_finite(self.origin[0], 'origin.x')
        _require_finite(self.origin[1], 'origin.y')
        _require_finite(self.origin_yaw, 'origin_yaw')
        if not isinstance(self.cells, tuple) or len(self.cells) != self.width * self.height:
            raise ValueError('cells length must equal width * height')
        if any(cell not in VALID_CELL_VALUES for cell in self.cells):
            raise ValueError('cells must contain only -1 (unknown), 0 (free), or 100 (occupied)')


@dataclass(frozen=True)
class ResumeState:
    """Versioned opaque backend state paired with an OccupancyGrid capture."""

    map_id: str
    capture_id: str
    format_version: int
    payload: dict[str, Any]

    def __post_init__(self):
        _require_nonempty(self.map_id, 'map_id')
        _require_nonempty(self.capture_id, 'capture_id')
        _require_int(self.format_version, 'format_version', minimum=1)
        if not isinstance(self.payload, dict):
            raise ValueError('payload must be a dictionary')


@dataclass(frozen=True)
class NamedMap:
    """Isolated named map catalogue entry."""

    mapId: str
    displayName: str
    currentVersionId: str | None = None

    def __post_init__(self):
        _require_nonempty(self.mapId, 'mapId')
        _require_nonempty(self.displayName, 'displayName')
        if self.currentVersionId is not None:
            _require_nonempty(self.currentVersionId, 'currentVersionId')


@dataclass(frozen=True)
class MapVersion:
    """Immutable committed pair of occupancy and resumable mapping state."""

    versionId: str
    mapId: str
    committedAt: int
    coveredThrough: int
    occupancySnapshot: OccupancyGrid
    resumeState: ResumeState

    def __post_init__(self):
        _require_nonempty(self.versionId, 'versionId')
        _require_nonempty(self.mapId, 'mapId')
        _require_int(self.committedAt, 'committedAt')
        _require_int(self.coveredThrough, 'coveredThrough')
        if not isinstance(self.occupancySnapshot, OccupancyGrid):
            raise ValueError('occupancySnapshot must be an OccupancyGrid')
        if not isinstance(self.resumeState, ResumeState):
            raise ValueError('resumeState must be a ResumeState')
        if self.occupancySnapshot.map_id != self.mapId or self.resumeState.map_id != self.mapId:
            raise ValueError('MapVersion pair must belong to the same mapId')


@dataclass(frozen=True)
class PoseEstimate:
    """Framed 2D pose estimate with explicit validity and observation timestamp."""

    frame_id: str
    x: float
    y: float
    yaw: float
    valid: bool
    observed_at_ns: int

    def __post_init__(self):
        _require_nonempty(self.frame_id, 'frame_id')
        _require_finite(self.x, 'x')
        _require_finite(self.y, 'y')
        _require_finite(self.yaw, 'yaw')
        if type(self.valid) is not bool:
            raise ValueError('valid must be a bool')
        _require_int(self.observed_at_ns, 'observed_at_ns')


@dataclass(frozen=True)
class MappingSession:
    """Operator-visible mapping session and authority state."""

    sessionId: str
    mapId: str
    phase: str
    resumeRequired: bool = False
    faultReason: str | None = None
    lastCommittedVersionId: str | None = None

    def __post_init__(self):
        _require_nonempty(self.sessionId, 'sessionId')
        _require_nonempty(self.mapId, 'mapId')
        if self.phase not in SESSION_PHASES:
            raise ValueError(f'invalid session phase: {self.phase}')
        if type(self.resumeRequired) is not bool:
            raise ValueError('resumeRequired must be a bool')
        if self.lastCommittedVersionId is not None:
            _require_nonempty(self.lastCommittedVersionId, 'lastCommittedVersionId')


@dataclass(frozen=True)
class LiveMap:
    """Volatile live mapping state for the currently selected map."""

    liveMapId: str
    mapId: str
    occupancy: OccupancyGrid
    mappingState: dict[str, Any]
    poseEstimate: PoseEstimate | None = None
    observationTime: int | None = None

    def __post_init__(self):
        _require_nonempty(self.liveMapId, 'liveMapId')
        _require_nonempty(self.mapId, 'mapId')
        if not isinstance(self.occupancy, OccupancyGrid) or self.occupancy.map_id != self.mapId:
            raise ValueError('LiveMap occupancy must match mapId')
        if not isinstance(self.mappingState, dict):
            raise ValueError('mappingState must be a dictionary')
        if self.poseEstimate is not None and not isinstance(self.poseEstimate, PoseEstimate):
            raise ValueError('poseEstimate must be a PoseEstimate')
        if self.observationTime is not None:
            _require_int(self.observationTime, 'observationTime')


@dataclass(frozen=True)
class RecoveryAttempt:
    """Stationary recovery search with a single 60-second monotonic deadline."""

    attemptId: str
    sessionId: str
    mapId: str
    startedAt: int
    deadline: int
    outcome: str = 'active'
    candidatePose: PoseEstimate | None = None

    def __post_init__(self):
        _require_nonempty(self.attemptId, 'attemptId')
        _require_nonempty(self.sessionId, 'sessionId')
        _require_nonempty(self.mapId, 'mapId')
        _require_int(self.startedAt, 'startedAt')
        _require_int(self.deadline, 'deadline')
        if self.deadline != self.startedAt + RECOVERY_DEADLINE_NS:
            raise ValueError('deadline must equal startedAt + 60 seconds')
        if self.outcome not in RECOVERY_OUTCOMES:
            raise ValueError(f'invalid recovery outcome: {self.outcome}')
        if self.outcome == 'succeeded' and (
            self.candidatePose is None or not self.candidatePose.valid
        ):
            raise ValueError('succeeded recovery requires a valid candidatePose')

    @classmethod
    def start(cls, attempt_id: str, session_id: str, map_id: str, started_at: int) -> 'RecoveryAttempt':
        return cls(
            attemptId=attempt_id,
            sessionId=session_id,
            mapId=map_id,
            startedAt=started_at,
            deadline=started_at + RECOVERY_DEADLINE_NS,
            outcome='active',
            candidatePose=None,
        )

    def finish(self, outcome: str, candidate_pose: PoseEstimate | None = None) -> 'RecoveryAttempt':
        if self.outcome != 'active':
            raise ValueError('recovery attempt already transitioned out of active')
        if outcome == 'active' or outcome not in RECOVERY_OUTCOMES:
            raise ValueError(f'invalid terminal recovery outcome: {outcome}')
        return replace(self, outcome=outcome, candidatePose=candidate_pose)


@dataclass(frozen=True)
class MotionAuthorization:
    """Bounded permission to admit current autonomous drive proposals."""

    authorizationId: str
    sessionId: str
    issuedAt: int
    expiresAt: int
    authorizationState: str = 'active'

    def __post_init__(self):
        _require_nonempty(self.authorizationId, 'authorizationId')
        _require_nonempty(self.sessionId, 'sessionId')
        _require_int(self.issuedAt, 'issuedAt')
        _require_int(self.expiresAt, 'expiresAt')
        if self.expiresAt <= self.issuedAt:
            raise ValueError('expiresAt must be strictly after issuedAt')
        if self.authorizationState not in AUTHORIZATION_STATES:
            raise ValueError(f'invalid authorizationState: {self.authorizationState}')

    def is_active(self, now_ns: int) -> bool:
        return self.authorizationState == 'active' and now_ns < self.expiresAt

    def revoke(self) -> 'MotionAuthorization':
        if self.authorizationState != 'active':
            raise ValueError('authorization cannot be reactivated or transitioned twice')
        return replace(self, authorizationState='revoked')

    def expire(self, now_ns: int) -> 'MotionAuthorization':
        if self.authorizationState != 'active':
            raise ValueError('authorization cannot be reactivated or transitioned twice')
        if now_ns < self.expiresAt:
            raise ValueError('authorization has not reached expiresAt')
        return replace(self, authorizationState='expired')


@dataclass(frozen=True)
class CommandRequest:
    """C7 1.1 operator request with additive chargingIntent defaulting to False."""

    requestId: str
    command: str
    mapSelector: str | None = None
    chargingIntent: bool = False

    def __post_init__(self):
        _require_nonempty(self.requestId, 'requestId')
        if self.command not in OPERATOR_COMMANDS:
            raise ValueError(f'unsupported operator command: {self.command}')
        if type(self.chargingIntent) is not bool:
            raise ValueError('chargingIntent must be a bool')

    def payload_key(self) -> tuple[str, str | None, bool]:
        return (self.command, self.mapSelector, self.chargingIntent)


@dataclass(frozen=True)
class CommandAcknowledgement:
    """Immediate C7 request acknowledgement separate from eventual session outcome."""

    requestId: str
    disposition: str
    reason: str = ''

    def __post_init__(self):
        _require_nonempty(self.requestId, 'requestId')
        if self.disposition not in DISPOSITIONS:
            raise ValueError(f'invalid disposition: {self.disposition}')


class RequestIdempotencyLog:
    """Bounded in-process request deduplication table for C7 commands."""

    def __init__(self, max_entries: int = 256):
        _require_int(max_entries, 'max_entries', minimum=1)
        self._max_entries = max_entries
        self._entries: OrderedDict[str, tuple[tuple[str, str | None, bool], CommandAcknowledgement]] = OrderedDict()

    def lookup(self, request: CommandRequest) -> CommandAcknowledgement | None:
        prior = self._entries.get(request.requestId)
        if prior is None:
            return None
        prior_payload, prior_ack = prior
        if prior_payload == request.payload_key():
            return prior_ack
        return CommandAcknowledgement(
            requestId=request.requestId,
            disposition='rejected',
            reason='conflicting requestId reuse with different payload',
        )

    def record(self, request: CommandRequest, ack: CommandAcknowledgement) -> CommandAcknowledgement:
        self._entries[request.requestId] = (request.payload_key(), ack)
        if len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)
        return ack


def validate_matching_context(
    session: MappingSession,
    *,
    live_map: LiveMap | None = None,
    recovery: RecoveryAttempt | None = None,
    authorization: MotionAuthorization | None = None,
) -> None:
    """Shared bounded-context validator preserving distinct entity owners."""
    if live_map is not None and live_map.mapId != session.mapId:
        raise ValueError('live_map mapId does not match session mapId')
    if recovery is not None and (
        recovery.sessionId != session.sessionId or recovery.mapId != session.mapId
    ):
        raise ValueError('recovery context does not match active session and map')
    if authorization is not None and authorization.sessionId != session.sessionId:
        raise ValueError('motion authorization does not match active session')
