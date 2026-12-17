"""Single-threaded policy for the opt-in simulation drive path."""

from collections import OrderedDict
from dataclasses import dataclass, replace
from time import monotonic_ns
from uuid import uuid4

from .simulation_adapter import MAX_AGE_NS, RobotObservations, finite


SWITCH_TIMEOUT_NS = 2_000_000_000
STATIONARY_RAD_S = 0.01
ZERO = (0.0, 0.0)
MODES = ('manual', 'autonomous')


@dataclass(frozen=True)
class ModeDriveAdmission:
    gate_epoch: str
    mode_generation: int
    source_mode: str
    sequence: int
    valid_until_ns: int
    linear: float
    angular: float
    session_id: str | None = None
    authorization_id: str | None = None


@dataclass(frozen=True)
class ResumeRequest:
    request_id: str
    session_id: str
    gate_epoch: str
    mode_generation: int
    fault_id: int
    fault_revision: int
    authorization_id: str
    localization_valid: bool
    valid_until_ns: int


@dataclass(frozen=True)
class MotionAuthorization:
    session_id: str
    authorization_id: str
    gate_epoch: str
    mode_generation: int
    localization_valid: bool
    valid_until_ns: int


@dataclass(frozen=True)
class FaultEvent:
    gate_epoch: str
    fault_id: int
    revision: int
    cause: str
    detected_at_ns: int
    session_id: str | None = None


@dataclass(frozen=True)
class GateState:
    gate_epoch: str
    generation: int
    mode: str
    state: str
    fault: FaultEvent | None
    pending: FaultEvent | None


class SimulationModeGate:
    def __init__(
        self,
        observations: RobotObservations,
        clock=monotonic_ns,
        epoch=None,
        *,
        defer_startup_inhibit: bool = False,
    ):
        self.observations = observations
        self._clock = clock
        self.epoch = uuid4().hex if epoch is None else epoch
        self.mode = 'manual'
        self.generation = 0
        self._state = 'stopped'
        self._sequence = -1
        self._drive = ZERO
        self._drive_deadline_ns = 0
        self._authorization = None
        self._fault = self._pending = FaultEvent(self.epoch, 0, 0, 'gate restart', clock())
        self._last_fault_id = 0
        self._input_problem = None
        self._switch = None
        self._results = OrderedDict()
        self._defer_startup_inhibit = defer_startup_inhibit
        self._ever_ready = not defer_startup_inhibit

    @property
    def transition_state(self) -> str:
        if self._state == 'transitioning':
            return 'transitioning'
        if self._state in ('switch_failed', 'inhibited'):
            return 'faulted'
        return 'idle'

    def _is_benign_startup_fault(self) -> bool:
        return (
            self._fault is not None
            and self._fault.fault_id == 0
            and self._fault.revision == 0
            and self._fault.cause == 'gate restart'
        )

    def init_autonomous(self) -> bool:
        """Clears only benign initial gate-restart latch and enters stationary autonomous mode."""
        now = self._clock()
        self.advance(now)
        if self._state == 'inhibited' or (self._fault is not None and not self._is_benign_startup_fault()):
            return False
        if self._switch is not None:
            return False
        wheel_h = self.observations.health(now)['wheel_feedback']
        if wheel_h.status == 'fresh' and wheel_h.sample is not None:
            if (
                max(abs(wheel_h.sample.payload.left_velocity), abs(wheel_h.sample.payload.right_velocity))
                > STATIONARY_RAD_S
            ):
                return False
        self.stop()
        self._authorization = None
        self._fault = None
        self._pending = None
        if self.mode != 'autonomous':
            self.mode = 'autonomous'
            self.generation += 1
            self._sequence = -1
        self._state = 'stopped'
        return True

    def snapshot(self):
        self.advance()
        return GateState(self.epoch, self.generation, self.mode, self._state, self._fault, self._pending)

    def request_mode(self, mode):
        self.advance()
        if mode not in MODES or self._switch is not None:
            return False
        if mode == self.mode and self._state != 'switch_failed':
            return True
        self.stop()
        self._authorization = None
        self._switch = (mode, self._clock())
        self._state = 'transitioning'
        return True

    def confirm_stationary(self, sample):
        now = self._clock()
        self.advance(now)
        if self._switch is None:
            return False
        health = self.observations.health(now)['wheel_feedback']
        if health.status != 'fresh' or sample != health.sample:
            return False
        _, started_at = self._switch
        if (
            sample.capture_ns <= started_at
            or max(abs(sample.payload.left_velocity), abs(sample.payload.right_velocity)) > STATIONARY_RAD_S
        ):
            return False
        self.mode, _ = self._switch
        self._switch = None
        self._sequence = -1
        self.generation += 1
        self._state = 'stopped'
        return True

    def admit(self, command, channel):
        now = self._clock()
        self.advance(now)
        if self._state not in ('stopped', 'forwarding') or not self._valid_drive(command, channel, now):
            return False
        if self.mode == 'autonomous' and not self._authorized_drive(command, now):
            return False
        self._sequence = command.sequence
        self._drive = (command.linear, command.angular)
        self._drive_deadline_ns = min(command.valid_until_ns, now + MAX_AGE_NS)
        self._state = 'stopped' if self._drive == ZERO else 'forwarding'
        return True

    def _valid_drive(self, command, channel, now):
        return (
            command.gate_epoch == self.epoch
            and type(command.mode_generation) is int
            and command.mode_generation == self.generation
            and command.source_mode == self.mode == channel
            and type(command.sequence) is int
            and command.sequence > self._sequence
            and type(command.valid_until_ns) is int
            and command.valid_until_ns > now
            and finite(command.linear)
            and finite(command.angular)
        )

    def _authorized_drive(self, command, now):
        auth = self._authorization
        return (
            self._fault is None
            and auth is not None
            and auth.valid_until_ns > now
            and auth.session_id == command.session_id
            and auth.authorization_id == command.authorization_id
        )

    def stop(self):
        self._drive = ZERO
        self._drive_deadline_ns = 0
        if self._state == 'forwarding':
            self._state = 'stopped'

    def revoke(self):
        self.stop()
        self._authorization = None
        # Retire both grants and drive proposals already stamped by the source.
        self.generation += 1
        self._sequence = -1

    def authorize(self, authorization):
        now = self._clock()
        self.advance(now)
        if (
            self.mode != 'autonomous'
            or self._switch is not None
            or self._fault is not None
            or self._state not in ('stopped', 'forwarding')
            or not self._valid_authority(authorization, now)
        ):
            return False
        current = self._authorization
        if current is not None and (current.session_id, current.authorization_id) != (
            authorization.session_id,
            authorization.authorization_id,
        ):
            return False
        self._authorization = authorization
        return True

    def _valid_authority(self, authorization, now):
        return (
            isinstance(authorization.session_id, str)
            and bool(authorization.session_id)
            and isinstance(authorization.authorization_id, str)
            and bool(authorization.authorization_id)
            and authorization.gate_epoch == self.epoch
            and type(authorization.mode_generation) is int
            and authorization.mode_generation == self.generation
            and authorization.localization_valid is True
            and type(authorization.valid_until_ns) is int
            and authorization.valid_until_ns > now
            and self.observations.required_fresh(now)
        )

    def output(self):
        self.advance()
        return self._drive

    def own_deadline(self, now):
        self.advance(now)
        if self._state != 'forwarding':
            return None
        if self.mode == 'manual':
            return self._drive_deadline_ns
        return min(self._drive_deadline_ns, self._authorization.valid_until_ns, self.observations.deadline(now))

    def advance(self, now=None):
        now = self._clock() if now is None else now
        if self._switch is not None and now >= self._switch[1] + SWITCH_TIMEOUT_NS:
            self._switch = None
            self._state = 'switch_failed'
        if self.mode == 'autonomous':
            self._check_inputs(now)
        if self._authorization is not None and now >= self._authorization.valid_until_ns:
            if self.mode == 'autonomous' and self._state == 'forwarding':
                self._inhibit('unexpected authorization expiry', now)
            else:
                self.revoke()
        if self._state == 'forwarding' and now >= self._drive_deadline_ns:
            if self.mode == 'autonomous':
                self._inhibit('unexpected control loss', now)
            else:
                self.stop()

    def _check_inputs(self, now):
        if self._defer_startup_inhibit:
            self._ever_ready = self._ever_ready or self.observations.required_fresh(now)
            if not self._ever_ready:
                return
        invalid = ', '.join(
            name + ' ' + health.status
            for name, health in self.observations.health(now).items()
            if health.status != 'fresh'
        )
        if invalid and invalid != self._input_problem:
            self._inhibit(f'required input unavailable: {invalid}', now)
        self._input_problem = invalid

    def _inhibit(self, cause, now):
        if self._fault is None:
            self._last_fault_id += 1
            session_id = self._authorization.session_id if self._authorization else None
            self._fault = FaultEvent(self.epoch, self._last_fault_id, 0, cause, now, session_id)
            self._pending = self._fault
        else:
            self._fault = replace(self._fault, revision=self._fault.revision + 1, cause=cause)
        self.revoke()
        self._switch = None
        self._state = 'inhibited'

    def acknowledge(self, epoch, fault_id):
        self.advance()
        if self._fault is None or epoch != self.epoch or fault_id != self._fault.fault_id:
            return False
        self._pending = None
        return True

    def resume(self, request):
        now = self._clock()
        self.advance(now)
        if request.gate_epoch != self.epoch or request.mode_generation != self.generation:
            return 'stale'
        prior = self._results.get(request.request_id)
        if prior is not None:
            return prior[1] if prior[0] == request else 'stale'
        disposition = self._resume_disposition(request, now)
        self._results[request.request_id] = (request, disposition)
        if len(self._results) > 128:
            self._results.popitem(last=False)
        if disposition == 'accepted':
            self._fault = None
            self._authorization = request
            self._state = 'stopped'
        return disposition

    def _resume_disposition(self, request, now):
        if not request.request_id or not request.session_id or not request.authorization_id:
            return 'unauthorized'
        if self._fault is None or (request.fault_id, request.fault_revision) != (
            self._fault.fault_id,
            self._fault.revision,
        ):
            return 'stale'
        if (
            self.mode != 'autonomous'
            or self._switch is not None
            or self._pending is not None
            or not self._valid_authority(request, now)
        ):
            return 'ineligible'
        return 'accepted'
