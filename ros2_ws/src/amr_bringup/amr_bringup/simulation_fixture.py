"""Deterministic C1 observations using the same adapter as the simulation host."""

from .simulation_adapter import Imu, Lidar, Observation, REQUIRED_FRAMES, RobotObservations
from .simulation_adapter import WheelFeedback


class SimulationFixture:
    def __init__(self):
        self.now_ns = 0
        self._generation = 0
        self._sequence = {}
        self.adapter = RobotObservations('fixture-0', lambda: self.now_ns)

    def advance(self, seconds):
        delta_ns = round(seconds * 1_000_000_000)
        if delta_ns < 0:
            raise ValueError('fixture clock cannot move backward')
        self.now_ns += delta_ns

    def reset(self):
        self._generation += 1
        self._sequence.clear()
        self.adapter.reset(f'fixture-{self._generation}')

    def observation(self, stream, sampled_at_ns=None):
        payloads = {
            'lidar': Lidar(-0.1, 0.1, 0.15, 3.0, (1.0, None, 3.0)),
            'wheel_feedback': WheelFeedback(0.0, 0.0, 0.0, 0.0),
            'imu': Imu((0.0, 0.0, 0.0), (0.0, 0.0, 9.81)),
        }
        sequence = self._sequence.get(stream, 0) + 1
        self._sequence[stream] = sequence
        return Observation(
            self.adapter.epoch,
            stream,
            sequence,
            self.now_ns if sampled_at_ns is None else sampled_at_ns,
            REQUIRED_FRAMES[stream],
            payloads[stream],
            self.now_ns,
        )

    def refresh(self):
        samples = [self.observation(stream) for stream in REQUIRED_FRAMES]
        for sample in samples:
            self.adapter.accept(sample)
        return samples
