"""Pure-Python operator control coordinator and redacted audit logger (`BR1.1`–`BR1.6`, `BR1.12`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import sys
import threading
import time
from typing import Callable

from amr_bringup.command_gate import CommandGate

CONTROL_LEASE_TIMEOUT_NS = 3_000_000_000
PHYSICAL_DRIVE_LEASE_MS = 180
SIM_DRIVE_LEASE_MS = 280
PHYSICAL_WELCOME_LEASE_MS = 200
SIM_WELCOME_LEASE_MS = 300

SPEED_PRESET_BOUNDS = {
    'slow': (0.075, 0.30),
    'normal': (0.15, 0.60),
}
VALID_DRIVE_STOP_REASONS = frozenset(
    (
        'release',
        'stop_button',
        'spacebar',
        'blur',
        'visibility',
        'pagehide',
        'demoted',
        'conflict',
    )
)
CANONICAL_MESSAGES = {
    'NOT_CONTROLLER': 'This tab does not hold control.',
    'ROBOT_MOVING': 'Stop the robot before switching modes or taking control.',
    'MAPPING_RUNNING': 'Stop active mapping before switching to Manual.',
    'MAPPING_SAVING': 'Wait for the mapping pause checkpoint to finish saving.',
    'NOT_RESUMABLE': 'No paused mapping session is available to resume.',
    'HARDWARE_INHIBITED': 'Robot motion is inhibited — check hardware status.',
    'INVALID_PAYLOAD': 'Invalid command format ignored.',
    'BACKEND_UNAVAILABLE': 'Robot host runtime is temporarily unavailable.',
}
SENSITIVE_TOKENS = ('psk', 'key', 'secret', 'token')


def _is_finite(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def redact_sensitive(obj: object) -> object:
    """Recursively mask any dictionary values whose key indicates secret material."""
    if isinstance(obj, dict):
        sanitized = {}
        for key, value in obj.items():
            key_str = str(key).lower()
            if any(tok in key_str for tok in SENSITIVE_TOKENS):
                sanitized[key] = '[REDACTED]'
            else:
                sanitized[key] = redact_sensitive(value)
        return sanitized
    if isinstance(obj, (list, tuple)):
        return [redact_sensitive(item) for item in obj]
    return obj


class AuditLogger:
    """Structured single-line JSON audit emitter with ISO 8601 UTC + monotonicNs."""

    def __init__(
        self,
        profile: str,
        clock_ns: Callable[[], int] = time.monotonic_ns,
        sink: Callable[[str], None] | None = None,
    ) -> None:
        self.profile = profile
        self._clock_ns = clock_ns
        self._sink = sink or self._default_sink

    @staticmethod
    def _default_sink(line: str) -> None:
        sys.stderr.write(f'{line}\n')
        sys.stderr.flush()

    def log(
        self,
        event: str,
        *,
        level: str = 'INFO',
        control_epoch: int = 0,
        client_session_id: str | None = None,
        details: dict | None = None,
    ) -> None:
        record = {
            'ts': datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
            'monotonicNs': int(self._clock_ns()),
            'event': str(event),
            'level': str(level),
            'profile': self.profile,
            'controlEpoch': int(control_epoch),
            'clientSessionId': client_session_id,
            'details': redact_sensitive(details or {}),
        }
        self._sink(json.dumps(record, allow_nan=False, separators=(',', ':')))


@dataclass(frozen=True)
class ControlLease:
    holder_session_id: str | None
    control_epoch: int
    acquired_ns: int
    last_heartbeat_ns: int
    expires_at_ns: int

    def __post_init__(self) -> None:
        if self.control_epoch < 0 or self.acquired_ns < 0 or self.last_heartbeat_ns < 0 or self.expires_at_ns < 0:
            raise ValueError('ControlLease epoch and timestamps must be non-negative')


@dataclass(frozen=True)
class ManualDriveLease:
    holder_session_id: str | None
    control_epoch: int
    last_applied_seq: int
    linear_mps: float
    angular_radps: float
    speed_preset: str
    expires_at_ns: int
    active: bool
    waiting_for_permission: bool = False

    def __post_init__(self) -> None:
        if self.control_epoch < 0 or self.last_applied_seq < 0 or self.expires_at_ns < 0:
            raise ValueError('ManualDriveLease epoch, seq, and expires_at_ns must be non-negative')
        if self.speed_preset not in SPEED_PRESET_BOUNDS:
            raise ValueError(f'Invalid speed_preset: {self.speed_preset}')
        if not (_is_finite(self.linear_mps) and _is_finite(self.angular_radps)):
            raise ValueError('ManualDriveLease velocities must be finite')


@dataclass(frozen=True)
class CommandOutcome:
    result: dict | None = None
    demotions: tuple[tuple[str, dict], ...] = ()
    ipc_action: dict | None = None
    broadcast_status: bool = False


def make_command_result(
    *,
    request_id: str,
    action: str,
    accepted: bool,
    control_epoch: int = 0,
    code: str | None = None,
    message: str | None = None,
) -> dict:
    return {
        'type': 'command_result',
        'requestId': str(request_id),
        'action': str(action),
        'accepted': bool(accepted),
        'controlEpoch': max(0, int(control_epoch)),
        'code': code,
        'message': message if message is not None else (CANONICAL_MESSAGES.get(code) if code else None),
    }


class OperatorControlCoordinator:
    """Pure-Python state machine owning exclusive control lease, deadman drive, and mode gating."""

    def __init__(
        self,
        profile: str,
        clock_ns: Callable[[], int] = time.monotonic_ns,
        audit: AuditLogger | None = None,
    ) -> None:
        if profile not in ('simulation', 'physical'):
            raise ValueError(f'unsupported profile: {profile}')
        self.profile = profile
        self._clock_ns = clock_ns
        self._audit = audit or AuditLogger(profile=profile, clock_ns=clock_ns, sink=lambda _: None)
        self._lock = threading.RLock()
        self._command_gate = CommandGate(require_bumpers=False)
        self._drive_lease_ms = PHYSICAL_DRIVE_LEASE_MS if profile == 'physical' else SIM_DRIVE_LEASE_MS
        self.welcome_drive_lease_ms = PHYSICAL_WELCOME_LEASE_MS if profile == 'physical' else SIM_WELCOME_LEASE_MS

        self._control_lease = ControlLease(None, 0, 0, 0, 0)
        self._drive_lease = ManualDriveLease(None, 0, 0, 0.0, 0.0, 'slow', 0, False)
        self._speed_preset = 'slow'
        self._last_client_seq = 0
        self._ipc_drive_seq = 0
        self._ipc_gate_key: tuple[str, int] | None = None
        self._in_flight_mode_target: str | None = None

    @property
    def holder_session_id(self) -> str | None:
        with self._lock:
            return self._control_lease.holder_session_id

    @property
    def control_epoch(self) -> int:
        with self._lock:
            return self._control_lease.control_epoch

    @property
    def speed_preset(self) -> str:
        with self._lock:
            return self._speed_preset

    @property
    def in_flight_mode_target(self) -> str | None:
        with self._lock:
            return self._in_flight_mode_target

    @property
    def drive_lease(self) -> ManualDriveLease:
        with self._lock:
            return self._drive_lease

    def clear_in_flight_mode_switch(self) -> None:
        with self._lock:
            self._in_flight_mode_target = None

    def on_drive_ipc_result(self, session_id: str, resp: dict) -> CommandOutcome:
        """Process the motion-gate IPC reply for a forwarded drive_hold command."""
        with self._lock:
            ok = isinstance(resp, dict) and bool(resp.get('ok'))
            accepted = ok and bool(resp.get('accepted'))
            if accepted:
                waiting = resp.get('reason') == 'waiting_for_permission'
                if self._drive_lease.active and self._drive_lease.holder_session_id == session_id:
                    cur = self._drive_lease
                    self._drive_lease = ManualDriveLease(
                        holder_session_id=cur.holder_session_id,
                        control_epoch=cur.control_epoch,
                        last_applied_seq=cur.last_applied_seq,
                        linear_mps=cur.linear_mps,
                        angular_radps=cur.angular_radps,
                        speed_preset=cur.speed_preset,
                        expires_at_ns=cur.expires_at_ns,
                        active=True,
                        waiting_for_permission=waiting,
                    )
                return CommandOutcome()
            self._clear_drive_lease()
            code = 'BACKEND_UNAVAILABLE' if (not ok or resp.get('unavailable')) else 'HARDWARE_INHIBITED'
            self._audit.log(
                'drive_ipc_rejected',
                level='ERROR' if code == 'BACKEND_UNAVAILABLE' else 'WARN',
                control_epoch=self._control_lease.control_epoch,
                client_session_id=session_id or None,
                details={'code': code, 'reason': resp.get('reason') if isinstance(resp, dict) else None},
            )
            return self._reject('', 'drive_hold', code)

    def _clear_drive_lease(self) -> None:
        self._drive_lease = ManualDriveLease(
            None, self._control_lease.control_epoch, self._last_client_seq, 0.0, 0.0, self._speed_preset, 0, False
        )

    def _reject(self, request_id: str, action: str, code: str, message: str | None = None) -> CommandOutcome:
        return CommandOutcome(
            result=make_command_result(
                request_id=request_id,
                action=action,
                accepted=False,
                control_epoch=self._control_lease.control_epoch,
                code=code,
                message=message,
            ),
        )

    def _check_controller(self, session_id: str, payload: dict, request_id: str, action: str) -> CommandOutcome | None:
        epoch = payload.get('controlEpoch')
        if (
            self._control_lease.holder_session_id != session_id
            or not isinstance(epoch, int)
            or isinstance(epoch, bool)
            or epoch != self._control_lease.control_epoch
        ):
            return self._reject(request_id, action, 'NOT_CONTROLLER')
        return None

    def handle_command(
        self,
        session_id: str,
        payload: dict,
        gate_state: dict,
        mapping_status: dict,
    ) -> CommandOutcome:
        if not isinstance(payload, dict) or not isinstance(payload.get('type'), str):
            return self._reject('', 'invalid_frame', 'INVALID_PAYLOAD')
        action = payload['type']
        req_id = payload.get('requestId')
        request_id = req_id if isinstance(req_id, str) else ''

        with self._lock:
            if action == 'take_control':
                return self._handle_take_control(session_id, request_id, gate_state)
            if action == 'release_control':
                return self._handle_release_control(session_id, payload, request_id)
            if action == 'session_heartbeat':
                return self._handle_session_heartbeat(session_id, payload)
            if action == 'set_speed_preset':
                return self._handle_set_speed_preset(session_id, payload, request_id, gate_state)
            if action == 'stop_mapping':
                return self._handle_stop_mapping(session_id, payload, request_id, mapping_status)
            if action == 'resume_mapping':
                return self._handle_resume_mapping(session_id, payload, request_id, gate_state, mapping_status)
            if action == 'switch_mode':
                return self._handle_switch_mode(session_id, payload, request_id, gate_state, mapping_status)
            if action == 'clear_inhibit':
                return self._handle_clear_inhibit(session_id, request_id)
            if action == 'drive_hold':
                return self._handle_drive_hold(session_id, payload, gate_state)
            if action == 'drive_stop':
                return self._handle_drive_stop(session_id, payload)
            return self._reject(request_id, action, 'INVALID_PAYLOAD')

    def _handle_take_control(self, session_id: str, request_id: str, gate_state: dict) -> CommandOutcome:
        now_ns = self._clock_ns()
        cur = self._control_lease
        if cur.holder_session_id == session_id:
            self._control_lease = ControlLease(
                session_id, cur.control_epoch, cur.acquired_ns, now_ns, now_ns + CONTROL_LEASE_TIMEOUT_NS
            )
            return CommandOutcome(
                result=make_command_result(
                    request_id=request_id, action='take_control', accepted=True, control_epoch=cur.control_epoch
                ),
            )

        demotions: tuple[tuple[str, dict], ...] = ()
        if cur.holder_session_id is not None:
            gate_ok = isinstance(gate_state, dict) and bool(gate_state.get('ok'))
            stationary = bool(gate_state.get('stationary', False)) if gate_ok else False
            if not stationary or self._drive_lease.active:
                self._audit.log(
                    'take_control_rejected',
                    level='WARN',
                    control_epoch=cur.control_epoch,
                    client_session_id=session_id,
                    details={'code': 'ROBOT_MOVING'},
                )
                return self._reject(request_id, 'take_control', 'ROBOT_MOVING')
            prev_holder = cur.holder_session_id
            prev_epoch = cur.control_epoch
            new_epoch = prev_epoch + 1
            demotions = (
                (
                    prev_holder,
                    {
                        'type': 'control_demoted',
                        'previousEpoch': prev_epoch,
                        'newEpoch': new_epoch,
                        'reason': 'taken_over',
                    },
                ),
            )
        else:
            new_epoch = cur.control_epoch + 1

        self._control_lease = ControlLease(session_id, new_epoch, now_ns, now_ns, now_ns + CONTROL_LEASE_TIMEOUT_NS)
        self._last_client_seq = 0
        self._clear_drive_lease()
        self._audit.log('control_acquired', control_epoch=new_epoch, client_session_id=session_id)
        return CommandOutcome(
            result=make_command_result(
                request_id=request_id, action='take_control', accepted=True, control_epoch=new_epoch
            ),
            demotions=demotions,
            broadcast_status=True,
        )

    def _handle_release_control(self, session_id: str, payload: dict, request_id: str) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, request_id, 'release_control')
        if denied is not None:
            return denied
        new_epoch = self._control_lease.control_epoch + 1
        self._control_lease = ControlLease(None, new_epoch, 0, 0, 0)
        self._last_client_seq = 0
        self._clear_drive_lease()
        self._audit.log('control_released', control_epoch=new_epoch, client_session_id=session_id)
        return CommandOutcome(
            result=make_command_result(
                request_id=request_id, action='release_control', accepted=True, control_epoch=new_epoch
            ),
            ipc_action={'op': 'stop', 'reason': 'released'},
            broadcast_status=True,
        )

    def _handle_session_heartbeat(self, session_id: str, payload: dict) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, '', 'session_heartbeat')
        if denied is not None:
            return denied
        now_ns = self._clock_ns()
        cur = self._control_lease
        self._control_lease = ControlLease(
            cur.holder_session_id, cur.control_epoch, cur.acquired_ns, now_ns, now_ns + CONTROL_LEASE_TIMEOUT_NS
        )
        return CommandOutcome()

    def _handle_set_speed_preset(
        self, session_id: str, payload: dict, request_id: str, gate_state: dict
    ) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, request_id, 'set_speed_preset')
        if denied is not None:
            return denied
        preset = payload.get('preset')
        if preset not in SPEED_PRESET_BOUNDS:
            return self._reject(request_id, 'set_speed_preset', 'INVALID_PAYLOAD')
        if not gate_state.get('ok'):
            return self._reject(request_id, 'set_speed_preset', 'BACKEND_UNAVAILABLE')
        if gate_state.get('mode') != 'manual' or gate_state.get('transitionState') != 'idle':
            return self._reject(request_id, 'set_speed_preset', 'INVALID_PAYLOAD', 'Speed preset requires Manual mode.')
        self._speed_preset = preset
        return CommandOutcome(
            result=make_command_result(
                request_id=request_id,
                action='set_speed_preset',
                accepted=True,
                control_epoch=self._control_lease.control_epoch,
            ),
            broadcast_status=True,
        )

    def _handle_clear_inhibit(self, session_id: str, request_id: str) -> CommandOutcome:
        cur = self._control_lease
        if cur.holder_session_id is not None and cur.holder_session_id != session_id:
            return self._reject(request_id, 'clear_inhibit', 'NOT_CONTROLLER')
        self._audit.log('clear_inhibit', control_epoch=cur.control_epoch, client_session_id=session_id)
        return CommandOutcome(ipc_action={'op': 'clear_inhibit', 'requestId': request_id})

    def _handle_stop_mapping(
        self, session_id: str, payload: dict, request_id: str, mapping_status: dict
    ) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, request_id, 'stop_mapping')
        if denied is not None:
            return denied
        if not mapping_status.get('ok'):
            return self._reject(request_id, 'stop_mapping', 'BACKEND_UNAVAILABLE')
        if mapping_status.get('phase') == 'faulted':
            return self._reject(request_id, 'stop_mapping', 'HARDWARE_INHIBITED')
        self._audit.log('stop_mapping', control_epoch=self._control_lease.control_epoch, client_session_id=session_id)
        return CommandOutcome(ipc_action={'op': 'pause'}, broadcast_status=True)

    def _handle_resume_mapping(
        self, session_id: str, payload: dict, request_id: str, gate_state: dict, mapping_status: dict
    ) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, request_id, 'resume_mapping')
        if denied is not None:
            return denied
        if not mapping_status.get('ok') or not gate_state.get('ok'):
            return self._reject(request_id, 'resume_mapping', 'BACKEND_UNAVAILABLE')
        phase = mapping_status.get('phase')
        if phase == 'saving':
            return self._reject(request_id, 'resume_mapping', 'MAPPING_SAVING')
        if gate_state.get('mode') != 'autonomous' or not mapping_status.get('canResume'):
            return self._reject(request_id, 'resume_mapping', 'NOT_RESUMABLE')
        self._audit.log('resume_mapping', control_epoch=self._control_lease.control_epoch, client_session_id=session_id)
        return CommandOutcome(ipc_action={'op': 'resume'}, broadcast_status=True)

    def _handle_switch_mode(
        self, session_id: str, payload: dict, request_id: str, gate_state: dict, mapping_status: dict
    ) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, request_id, 'switch_mode')
        if denied is not None:
            return denied
        target = payload.get('targetMode')
        if target not in ('manual', 'autonomous'):
            return self._reject(request_id, 'switch_mode', 'INVALID_PAYLOAD')
        if not gate_state.get('ok') or not mapping_status.get('ok'):
            return self._reject(request_id, 'switch_mode', 'BACKEND_UNAVAILABLE')
        if self._in_flight_mode_target is not None or gate_state.get('transitionState') == 'transitioning':
            return self._reject(request_id, 'switch_mode', 'MAPPING_SAVING', 'A mode switch is already in progress.')
        if gate_state.get('mode') == target and gate_state.get('transitionState') == 'idle':
            if target == 'manual':
                self._speed_preset = 'slow'
            return CommandOutcome(
                result=make_command_result(
                    request_id=request_id,
                    action='switch_mode',
                    accepted=True,
                    control_epoch=self._control_lease.control_epoch,
                ),
                broadcast_status=True,
            )
        if not gate_state.get('stationary') or self._drive_lease.active:
            return self._reject(request_id, 'switch_mode', 'ROBOT_MOVING')
        phase = mapping_status.get('phase')
        if phase == 'saving':
            return self._reject(request_id, 'switch_mode', 'MAPPING_SAVING')
        if target == 'manual':
            if phase in ('running', 'recovering'):
                return self._reject(request_id, 'switch_mode', 'MAPPING_RUNNING')
            if (
                gate_state.get('hardwareInhibited')
                or gate_state.get('transitionState') == 'faulted'
                or phase == 'faulted'
            ):
                return self._reject(request_id, 'switch_mode', 'HARDWARE_INHIBITED')
        elif gate_state.get('transitionState') == 'faulted':
            return self._reject(request_id, 'switch_mode', 'HARDWARE_INHIBITED')

        self._in_flight_mode_target = target
        self._audit.log(
            'switch_mode_requested',
            control_epoch=self._control_lease.control_epoch,
            client_session_id=session_id,
            details={'targetMode': target},
        )
        return CommandOutcome(
            ipc_action={'op': 'mode', 'targetMode': target, 'requestId': request_id},
            broadcast_status=True,
        )

    def finish_mode_switch(
        self,
        request_id: str,
        target_mode: str,
        *,
        accepted: bool,
        code: str | None = None,
        message: str | None = None,
    ) -> CommandOutcome:
        with self._lock:
            self._in_flight_mode_target = None
            if accepted and target_mode == 'manual':
                self._speed_preset = 'slow'
            self._clear_drive_lease()
            self._audit.log(
                'switch_mode_completed',
                level='INFO' if accepted else 'WARN',
                control_epoch=self._control_lease.control_epoch,
                client_session_id=self._control_lease.holder_session_id,
                details={'targetMode': target_mode, 'accepted': accepted, 'code': code},
            )
            return CommandOutcome(
                result=make_command_result(
                    request_id=request_id,
                    action='switch_mode',
                    accepted=accepted,
                    control_epoch=self._control_lease.control_epoch,
                    code=code,
                    message=message,
                ),
                broadcast_status=True,
            )

    def _handle_drive_hold(self, session_id: str, payload: dict, gate_state: dict) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, '', 'drive_hold')
        if denied is not None:
            return denied
        seq = payload.get('seq')
        lin = payload.get('linearMps')
        ang = payload.get('angularRadps')
        if (
            not isinstance(seq, int)
            or isinstance(seq, bool)
            or seq <= self._last_client_seq
            or not _is_finite(lin)
            or not _is_finite(ang)
        ):
            return self._reject('', 'drive_hold', 'INVALID_PAYLOAD')
        if not gate_state.get('ok'):
            return self._reject('', 'drive_hold', 'BACKEND_UNAVAILABLE')
        if (
            gate_state.get('mode') != 'manual'
            or gate_state.get('transitionState') != 'idle'
            or gate_state.get('hardwareInhibited')
        ):
            return self._reject('', 'drive_hold', 'HARDWARE_INHIBITED')

        max_lin, max_ang = SPEED_PRESET_BOUNDS[self._speed_preset]
        clamped_lin = max(-max_lin, min(max_lin, float(lin)))
        clamped_ang = max(-max_ang, min(max_ang, float(ang)))
        now_ns = self._clock_ns()
        now_s = now_ns / 1e9
        self._command_gate.receive(clamped_lin, clamped_ang, now_s)
        safe_lin, safe_ang = self._command_gate.output(now_s)

        gate_epoch = str(gate_state.get('gateEpoch', ''))
        mode_gen = int(gate_state.get('modeGeneration', 0))
        gate_key = (gate_epoch, mode_gen)
        if self._ipc_gate_key != gate_key:
            self._ipc_gate_key = gate_key
            self._ipc_drive_seq = 0
        self._ipc_drive_seq += 1
        self._last_client_seq = seq
        self._drive_lease = ManualDriveLease(
            holder_session_id=session_id,
            control_epoch=self._control_lease.control_epoch,
            last_applied_seq=seq,
            linear_mps=safe_lin,
            angular_radps=safe_ang,
            speed_preset=self._speed_preset,
            expires_at_ns=now_ns + self._drive_lease_ms * 1_000_000,
            active=True,
        )
        return CommandOutcome(
            ipc_action={
                'op': 'drive',
                'seq': self._ipc_drive_seq,
                'linearMps': safe_lin,
                'angularRadps': safe_ang,
                'leaseDurationMs': self._drive_lease_ms,
                'gateEpoch': gate_epoch,
                'modeGeneration': mode_gen,
            },
        )

    def _handle_drive_stop(self, session_id: str, payload: dict) -> CommandOutcome:
        denied = self._check_controller(session_id, payload, '', 'drive_stop')
        if denied is not None:
            return denied
        reason = payload.get('reason')
        seq = payload.get('seq')
        if reason not in VALID_DRIVE_STOP_REASONS or not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            return self._reject('', 'drive_stop', 'INVALID_PAYLOAD')
        self._last_client_seq = max(self._last_client_seq, seq)
        self._clear_drive_lease()
        self._audit.log(
            'drive_stop',
            control_epoch=self._control_lease.control_epoch,
            client_session_id=session_id,
            details={'reason': reason},
        )
        return CommandOutcome(ipc_action={'op': 'stop', 'reason': reason})

    def on_client_disconnect(self, session_id: str) -> CommandOutcome:
        with self._lock:
            if self._control_lease.holder_session_id != session_id:
                return CommandOutcome()
            new_epoch = self._control_lease.control_epoch + 1
            self._control_lease = ControlLease(None, new_epoch, 0, 0, 0)
            self._last_client_seq = 0
            self._clear_drive_lease()
            self._audit.log(
                'controller_disconnected',
                level='WARN',
                control_epoch=new_epoch,
                client_session_id=session_id,
            )
            return CommandOutcome(
                ipc_action={'op': 'stop', 'reason': 'disconnect'},
                broadcast_status=True,
            )

    def tick(self) -> CommandOutcome:
        """Check monotonic 3.0 s control-lease and 180/280 ms manual drive-lease expiries."""
        with self._lock:
            now_ns = self._clock_ns()
            cur = self._control_lease
            if cur.holder_session_id is not None and now_ns >= cur.expires_at_ns:
                prev_holder = cur.holder_session_id
                prev_epoch = cur.control_epoch
                new_epoch = prev_epoch + 1
                self._control_lease = ControlLease(None, new_epoch, 0, 0, 0)
                self._last_client_seq = 0
                self._clear_drive_lease()
                self._audit.log(
                    'control_lease_expired',
                    level='WARN',
                    control_epoch=new_epoch,
                    client_session_id=prev_holder,
                )
                return CommandOutcome(
                    demotions=(
                        (
                            prev_holder,
                            {
                                'type': 'control_demoted',
                                'previousEpoch': prev_epoch,
                                'newEpoch': new_epoch,
                                'reason': 'expired',
                            },
                        ),
                    ),
                    ipc_action={'op': 'stop', 'reason': 'expired'},
                    broadcast_status=True,
                )

            if self._drive_lease.active and now_ns >= self._drive_lease.expires_at_ns:
                holder = self._drive_lease.holder_session_id
                self._clear_drive_lease()
                self._audit.log(
                    'drive_lease_expired',
                    level='WARN',
                    control_epoch=self._control_lease.control_epoch,
                    client_session_id=holder,
                )
                return CommandOutcome(ipc_action={'op': 'stop', 'reason': 'lease_expired'})

            return CommandOutcome()
