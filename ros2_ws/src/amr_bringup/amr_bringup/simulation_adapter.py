"""Typed robot feedback and monotonic admission for the local simulation profile."""

from dataclasses import dataclass
from math import isfinite
from time import monotonic_ns
from typing import Callable


MAX_AGE_NS = 500_000_000
REQUIRED_FRAMES = {'lidar': 'lidar_link', 'wheel_feedback': 'base_link', 'imu': 'imu_link'}


def finite(value):
    return type(value) in (int, float) and -1e300 < value < 1e300 and isfinite(value)


@dataclass(frozen=True)
class Lidar:
    angle_start: float
    angle_increment: float
    range_min: float
    range_max: float
    ranges: tuple[float | None, ...]

    def valid(self):
        scalars = (self.angle_start, self.angle_increment, self.range_min, self.range_max)
        return (
            all(map(finite, scalars))
            and self.angle_increment > 0
            and 0 <= self.range_min < self.range_max
            and isinstance(self.ranges, tuple)
            and 0 < len(self.ranges) <= 8192
            and all(
                value is None or finite(value) and self.range_min <= value <= self.range_max for value in self.ranges
            )
        )


@dataclass(frozen=True)
class WheelFeedback:
    left_position: float
    right_position: float
    left_velocity: float
    right_velocity: float

    def valid(self):
        return all(map(finite, (self.left_position, self.right_position, self.left_velocity, self.right_velocity)))


@dataclass(frozen=True)
class Imu:
    angular_velocity: tuple[float, float, float]
    linear_acceleration: tuple[float, float, float]

    def valid(self):
        return all(
            isinstance(vector, tuple) and len(vector) == 3 and all(map(finite, vector))
            for vector in (self.angular_velocity, self.linear_acceleration)
        )


PAYLOAD_TYPES = {'lidar': Lidar, 'wheel_feedback': WheelFeedback, 'imu': Imu}


@dataclass(frozen=True)
class Observation:
    source_epoch: str
    stream: str
    sequence: int
    sampled_at_ns: int
    frame_id: str
    payload: Lidar | WheelFeedback | Imu
    capture_ns: int | None


@dataclass(frozen=True)
class StreamHealth:
    status: str
    sample: Observation | None = None
    reason: str | None = None


class RobotObservations:
    """One trusted producer epoch with a deadline per required stream."""

    def __init__(self, epoch: str, clock: Callable[[], int] = monotonic_ns, max_age_ns: int = MAX_AGE_NS):
        if not 0 < max_age_ns <= MAX_AGE_NS:
            raise ValueError('invalid feedback freshness bound')
        self._clock = clock
        self._max_age_ns = max_age_ns
        self.reset(epoch)

    def reset(self, epoch):
        if not epoch or epoch == getattr(self, 'epoch', None):
            raise ValueError('source reset must establish a fresh epoch')
        self.epoch = epoch
        self._samples = {}
        self._invalid = {}

    def reject(self, epoch, stream, sequence, reason):
        if epoch == self.epoch and stream in PAYLOAD_TYPES:
            prior = self._samples.get(stream)
            if prior is None or sequence > prior.sequence:
                self._invalid[stream] = reason

    def accept(self, sample: Observation):
        stream = sample.stream
        if stream not in PAYLOAD_TYPES or sample.source_epoch != self.epoch:
            return False
        prior = self._samples.get(stream)
        if type(sample.sequence) is not int or sample.sequence < 0:
            self._invalid[stream] = 'invalid sequence'
            return False
        if prior is not None and sample.sequence <= prior.sequence:
            return False
        reason = self._invalid_reason(sample)
        if reason:
            self._invalid[stream] = reason
            return False
        self._samples[stream] = sample
        self._invalid.pop(stream, None)
        return True

    def _invalid_reason(self, sample):
        now = self._clock()
        if (
            type(sample.sampled_at_ns) is not int
            or sample.sampled_at_ns < 0
            or type(sample.capture_ns) is not int
            or not 0 <= sample.capture_ns <= now
        ):
            return 'unknown or invalid capture time'
        if now >= sample.capture_ns + self._max_age_ns:
            return 'capture deadline elapsed'
        if sample.frame_id != REQUIRED_FRAMES[sample.stream]:
            return 'unexpected frame'
        if not isinstance(sample.payload, PAYLOAD_TYPES[sample.stream]) or not sample.payload.valid():
            return 'invalid sensor payload'
        return None

    def health(self, now_ns=None):
        now = self._clock() if now_ns is None else now_ns
        return {stream: self._health_for(stream, now) for stream in REQUIRED_FRAMES}

    def _health_for(self, stream, now):
        sample = self._samples.get(stream)
        if stream in self._invalid:
            return StreamHealth('invalid', sample, self._invalid[stream])
        if sample is None:
            return StreamHealth('missing', reason='awaiting current epoch feedback')
        if now >= sample.capture_ns + self._max_age_ns:
            return StreamHealth('stale', sample, 'capture deadline elapsed')
        return StreamHealth('fresh', sample)

    def required_fresh(self, now_ns=None):
        return all(health.status == 'fresh' for health in self.health(now_ns).values())

    def deadline(self, now_ns=None):
        health = self.health(now_ns)
        if any(value.status != 'fresh' for value in health.values()):
            return None
        return min(value.sample.capture_ns + self._max_age_ns for value in health.values())
