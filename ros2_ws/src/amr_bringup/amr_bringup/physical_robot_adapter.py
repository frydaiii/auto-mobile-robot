"""C1 observations, fault retention and drive admission over the C3 link."""

import hashlib
import json
import logging
import logging.handlers
from collections import deque
from dataclasses import dataclass
from math import pi
from struct import Struct, error as StructError
from time import monotonic_ns

from .command_gate import CommandGate
from .physical_link import (
    ACK,
    DRIVE,
    DRIVE_PERMISSION,
    HEALTH,
    OBSERVATION,
    STOP,
    ClientHandshake,
    Kind,
    ProtocolError,
    ZERO_ID,
    decode,
    encode,
    inspect,
)
from .simulation_adapter import (
    REQUIRED_FRAMES,
    Imu,
    Lidar,
    Observation,
    RobotObservations,
    StreamHealth,
    WheelFeedback,
    finite,
)
from .simulation_mode_gate import (
    FaultEvent,
    ModeDriveAdmission,
    MotionAuthorization,
    STATIONARY_RAD_S,
    SimulationModeGate,
    ZERO,
)

MS = 1_000_000
STARTUP_NS = 5000 * MS
RETRY_NS = 250 * MS
HEARTBEAT_NS = 300 * MS
WINDOW_NS = 2000 * MS
RENEWAL_NS = 500 * MS
DRIVE_NS = 250 * MS
MANUAL_LOCAL_LEASE_NS = 180 * MS
STREAMS = tuple(REQUIRED_FRAMES)
FRESH_NS = dict(zip(STREAMS, (500 * MS, 200 * MS, 200 * MS)))
PAYLOADS = (Struct('!IBB180H'), Struct('!4f'), Struct('!6f'))
CONTROLLER_OUTPUT_FAULT = 'controller output fault'
FAULTS = (
    'none',
    'required input unavailable',
    'controller watchdog expired',
    'controller drive window expired',
    CONTROLLER_OUTPUT_FAULT,
)


@dataclass
class PendingControl:
    wire: bytes
    sequence: int
    first_ns: int
    retry_ns: int
    limit: int
    attempts: int = 0


def _wire_id(text):
    return hashlib.sha256(text.encode('utf-8')).digest()[:16]


class PhysicalRobotAdapter(RobotObservations):
    """Non-blocking C3 client. A fresh epoch never restores local motion authority."""

    def __init__(self, key, identity, transport, *, clock=monotonic_ns, random_bytes=None, log_path=None):
        super().__init__('physical-unbound', clock=clock)
        self.transport = transport
        kwargs = {} if random_bytes is None else {'random_bytes': random_bytes}
        self._handshake = ClientHandshake(key, identity, **kwargs)
        self._handshake_wire = b''
        self._candidate = self._session = None
        self._hello_deadline = self._hello_at = self._sent_at = 0
        self._last_health = self._last_health_sequence = 0
        self._backoff = RETRY_NS
        self._offset = None
        self._scan_id = -1
        self._sectors = {}
        self._accepted_source_time = {}
        self._reported = (0, 0, 0)
        self._fault_cause = ''
        self._tx_seq = 0
        self._permission = self._stop = None
        self._last_stop_ns = 0
        self._window = ZERO_ID
        self._window_until = 0
        self._authority = None
        self.last_error = None
        self._last_warning = -1000 * MS
        self._handler = None
        self._logger = logging.getLogger('amr.physical')
        if log_path is not None:
            self._logger = logging.Logger('amr.physical')
            # Two backups plus the active file, 30 MiB total.
            self._handler = logging.handlers.RotatingFileHandler(
                log_path,
                maxBytes=10 * 1024 * 1024,
                backupCount=2,
                encoding='utf-8',
            )
            self._logger.addHandler(self._handler)

    @property
    def connected(self):
        return self._session is not None

    @property
    def controller_fault(self):
        return self._fault_cause

    @property
    def waiting_for_permission(self):
        return self._permission is not None and self._window == ZERO_ID

    def _warning(self, cause, now):
        if now - self._last_warning < 1000 * MS:
            return
        self._last_warning = now
        self.event(cause, now)

    def event(self, cause, now, **context):
        controller = self._session.controller_epoch.hex() if self._session else None
        self._logger.warning(
            '%s',
            json.dumps(
                {
                    'cause': cause,
                    'time_ns': now,
                    'connectionEpoch': self.epoch,
                    'controllerEpoch': controller,
                    **context,
                },
                separators=(',', ':'),
            ),
        )

    def poll(self):
        now = self._clock()
        control, telemetry = self._recv_queues(now)
        for packet in control:
            self._process(packet, now)
        for packet in telemetry:
            self._process(packet, now)
        if self.connected and now - self._last_health >= HEARTBEAT_NS:
            self._lost('controller heartbeat missing', now)
        if self.connected:
            self._send_retries(now)
        else:
            self._send_handshake(now)

    def _recv_queues(self, now):
        control = []
        telemetry = deque(maxlen=64)
        for _ in range(80):
            try:
                packet = self.transport.recv()
            except OSError:
                self._lost('local UDP receive error', now)
                break
            if packet is None:
                break
            try:
                kind = inspect(packet)
            except ProtocolError:
                self._warning('discarded malformed C3 datagram', now)
                continue
            if kind == Kind.OBSERVATION:
                telemetry.append(packet)
            elif len(control) < 16:
                control.append(packet)
            else:
                self._warning('discarded excess C3 control datagrams', now)
        return control, telemetry

    def _send(self, wire, now):
        try:
            self.transport.send(wire)
            return True
        except OSError:
            self._warning('local UDP send error', now)
            return False

    def _send_handshake(self, now):
        if self._hello_deadline and now >= self._hello_deadline:
            self._lost('adapter-unavailable', now)
        if now < self._hello_at:
            return
        if not self._hello_deadline:
            self._handshake_wire = self._handshake.start()
            self._hello_deadline = now + STARTUP_NS
        self._sent_at = now
        self._send(self._handshake_wire, now)
        self._hello_at = now + RETRY_NS

    def _lost(self, reason, now):
        was_connected = self.connected
        self.revoke()
        self._session = self._candidate = None
        self._hello_at = now + self._backoff
        self._backoff = min(2000 * MS, self._backoff * 2)
        self._hello_deadline = 0
        self._permission = self._stop = None
        self._fault_cause = reason
        self.last_error = reason
        if was_connected:
            self.event(reason, now)

    def _process(self, packet, now):
        try:
            kind = inspect(packet)
            if not self.connected:
                return self._process_handshake(packet, kind, now)
            if kind not in (Kind.HEALTH, Kind.OBSERVATION, Kind.ACK):
                return
            frame = decode(packet, self._session.key)
            if frame.epoch != self._session.connection_epoch:
                return
            if kind == Kind.OBSERVATION:
                self._observation(frame, now)
            elif kind == Kind.HEALTH:
                self._update_health(frame, now)
            else:
                self._accept_ack(frame, now)
        except (ProtocolError, StructError):
            self._warning('discarded invalid C3 frame', now)

    def _process_handshake(self, packet, kind, now):
        if kind == Kind.HELLO_CHALLENGE and self._hello_deadline and self._candidate is None:
            self._handshake_wire, self._candidate = self._handshake.accept_challenge(packet)
            self._hello_at = now
        elif kind == Kind.HEALTH and self._candidate is not None:
            frame = decode(packet, self._candidate.key)
            if (
                frame.epoch == self._candidate.connection_epoch
                and self._health_values(frame, self._candidate.controller_epoch) is not None
            ):
                self._activate(self._candidate, frame, now)

    def _activate(self, session, frame, now):
        self.reset(session.connection_epoch.hex())
        self._scan_id = -1
        self._sectors.clear()
        self._accepted_source_time.clear()
        self._session = session
        self._candidate = None
        self._tx_seq = self._last_health_sequence = 0
        self._backoff = RETRY_NS
        self._hello_deadline = 0
        timestamp = HEALTH.unpack(frame.payload)[0]
        self._offset = now - timestamp - min(100 * MS, max(0, now - self._sent_at)) // 2
        self.last_error = None
        self._update_health(frame, now)

    @staticmethod
    def _health_values(frame, epoch):
        timestamp, controller, lidar, wheel, imu, state, cause = HEALTH.unpack(frame.payload)
        if controller != epoch or max(lidar, wheel, imu) > 3 or state > 2 or cause >= len(FAULTS):
            return None
        return timestamp, (lidar, wheel, imu), state, cause

    def _update_health(self, frame, now):
        if frame.sequence <= self._last_health_sequence:
            return
        values = self._health_values(frame, self._session.controller_epoch)
        if values is None:
            return
        timestamp, self._reported, state, cause = values
        self._last_health = now
        self._last_health_sequence = frame.sequence
        # A queued heartbeat may underestimate transit freshness. Keep the
        # smaller observed offset rather than moving old samples into the future.
        self._offset = min(self._offset, now - timestamp)
        self._fault_cause = FAULTS[cause] if state == 2 and cause else ''

    def _observation(self, frame, now):
        stream_code, timestamp = OBSERVATION.unpack_from(frame.payload)
        if not 1 <= stream_code <= len(STREAMS):
            return
        stream = STREAMS[stream_code - 1]
        prior = self._samples.get(stream)
        if prior is not None and frame.sequence <= prior.sequence:
            return
        if timestamp < self._accepted_source_time.get(stream, 0):
            self.reject(self.epoch, stream, frame.sequence, 'controller timestamp moved backward')
            return
        if timestamp + self._offset > now + 20 * MS:
            self.reject(self.epoch, stream, frame.sequence, 'controller sample time is in the future')
            return
        capture = min(now, timestamp + self._offset)
        if now - capture >= FRESH_NS[stream]:
            self.reject(self.epoch, stream, frame.sequence, 'capture deadline elapsed')
            return
        try:
            values = PAYLOADS[stream_code - 1].unpack_from(frame.payload, OBSERVATION.size)
            if len(frame.payload) != OBSERVATION.size + PAYLOADS[stream_code - 1].size:
                raise ProtocolError('unexpected observation payload length')
            payload = self._payload(stream_code, timestamp, values)
        except (StructError, ProtocolError):
            self.reject(self.epoch, stream, frame.sequence, 'malformed sensor payload')
            return
        if payload is not None and self.accept(
            Observation(self.epoch, stream, frame.sequence, timestamp, REQUIRED_FRAMES[stream], payload, capture)
        ):
            self._accepted_source_time[stream] = timestamp

    def _payload(self, code, timestamp, values):
        if code == 1:
            return self._lidar(values, timestamp)
        if code == 2:
            return WheelFeedback(*values)
        return Imu(tuple(values[:3]), tuple(values[3:]))

    def _lidar(self, values, timestamp):
        scan_id, sector, count, *bins = values
        if count != 2 or sector not in (0, 1) or any(value and not 150 <= value <= 8000 for value in bins):
            raise ProtocolError('invalid LiDAR sector')
        if scan_id < self._scan_id:
            return None
        if scan_id > self._scan_id:
            self._sectors.clear()
            self._scan_id = scan_id
            self._scan_timestamp = timestamp
        if timestamp != self._scan_timestamp:
            raise ProtocolError('inconsistent timestamps in LiDAR scan')
        self._sectors.setdefault(sector, bins)
        if len(self._sectors) != 2:
            return None
        ranges = tuple(value / 1000 if value else None for value in self._sectors[0] + self._sectors[1])
        return Lidar(0.0, pi / 180, 0.15, 8.0, ranges)

    def _health_for(self, stream, now):
        if not self.connected:
            return StreamHealth('missing', reason=self.last_error or 'waiting for authenticated controller')
        health = super()._health_for(stream, now)
        if health.status == 'fresh' and now >= health.sample.capture_ns + FRESH_NS[stream]:
            return StreamHealth('stale', health.sample, 'capture deadline elapsed')
        if health.status == 'fresh' and self._reported[STREAMS.index(stream)] != 1:
            status = ('missing', 'fresh', 'stale', 'invalid')[self._reported[STREAMS.index(stream)]]
            return StreamHealth(status, health.sample, 'controller reports required input unavailable')
        return health

    def deadline(self, now_ns=None):
        now = self._clock() if now_ns is None else now_ns
        health = self.health(now)
        if any(value.status != 'fresh' for value in health.values()):
            return None
        return min(value.sample.capture_ns + FRESH_NS[stream] for stream, value in health.items())

    def request_authority(self, authorization):
        authority = (_wire_id(authorization.session_id), _wire_id(authorization.authorization_id))
        if not self.connected:
            return False
        if self._authority != authority:
            self._authority = authority
            self._window = ZERO_ID
            self._permission = self._new_pending(Kind.DRIVE_PERMISSION, DRIVE_PERMISSION.pack(*authority))
        return True

    def maintain_authority(self, now):
        if self._authority is not None and self._window != ZERO_ID and self._permission is None:
            if now >= self._window_until:
                self._fault_cause = 'controller drive window expired'
            elif now >= self._window_until - RENEWAL_NS:
                self._permission = self._new_pending(Kind.DRIVE_PERMISSION, DRIVE_PERMISSION.pack(*self._authority))

    def _new_pending(self, kind, payload):
        now = self._clock()
        wire = self._wire(kind, payload)
        delay, limit = (50, 6) if kind == Kind.DRIVE_PERMISSION else (20, 5)
        pending = PendingControl(wire, self._tx_seq, now, delay * MS, limit, 1)
        self._send(wire, now)
        return pending

    def _wire(self, kind, payload):
        if not self.connected or self._tx_seq >= 0xFFFFFFFF:
            raise ProtocolError('C3 connection cannot allocate another sequence')
        self._tx_seq += 1
        return encode(kind, self._session.connection_epoch, self._tx_seq, payload, self._session.key)

    def _send_retries(self, now):
        self._stop = self._retry(self._stop, now)
        self._permission = self._retry(self._permission, now, permission=True)

    def _retry(self, pending, now, permission=False):
        if pending is None or now - pending.first_ns < pending.retry_ns * pending.attempts:
            return pending
        if pending.attempts >= pending.limit:
            if permission:
                self._fault_cause = 'controller permission not acknowledged'
            return None
        self._send(pending.wire, now)
        pending.attempts += 1
        return pending

    def _accept_ack(self, frame, now):
        seq, window, controller_expiry = ACK.unpack(frame.payload)
        if self._stop and seq == self._stop.sequence and window == ZERO_ID:
            self._stop = None
        if self._permission and seq == self._permission.sequence and window != ZERO_ID:
            local_expiry = controller_expiry + self._offset
            if not now < local_expiry <= now + WINDOW_NS + 100 * MS:
                return
            self._window = window
            self._window_until = local_expiry
            self._permission = None
            if frame.sequence > self._last_health_sequence:
                self._fault_cause = ''

    def drive(self, command, now):
        if self._window == ZERO_ID or self._authority is None or now >= self._window_until or not self.connected:
            return False
        try:
            controller_deadline = min(command.valid_until_ns, now + DRIVE_NS) - self._offset
            if not 0 < controller_deadline < 1 << 64:
                return False
            payload = DRIVE.pack(*self._authority, self._window, command.linear, command.angular, controller_deadline)
            return self._send(self._wire(Kind.DRIVE, payload), now)
        except (ProtocolError, OverflowError):
            return False

    def revoke(self):
        authority, self._authority = self._authority, None
        self._window = ZERO_ID
        self._permission = None
        if self.connected and authority is not None:
            try:
                self._stop = self._new_pending(Kind.STOP, STOP.pack(*authority))
            except ProtocolError:
                self._warning('controller reconnect required for stop', self._clock())

    def close(self):
        self.revoke()
        self.transport.close()
        if self._handler is not None:
            self._handler.close()


class PhysicalMotionGate(SimulationModeGate):
    """Reuse the local C1 authorization/latch policy, with one physical actuator path."""

    def __init__(self, adapter, clock=monotonic_ns):
        super().__init__(adapter, clock=clock)
        self.mode = 'autonomous'
        self._ever_ready = False
        self._manual_limiter = CommandGate(require_bumpers=False)
        self._manual_auth_counter = 0
        self._manual_local_deadline_ns = 0
        self._manual_waiting = False

    def _blocking_controller_fault(self, now: int) -> str:
        """Allow clearing transient link/input faults once all required sensors are fresh again.

        CONTROLLER_OUTPUT_FAULT (motor driver error) remains permanently blocking.
        """
        fault = self.observations.controller_fault
        if fault in FAULTS[1:4] and self.observations.required_fresh(now):
            return ''
        return fault

    def request_mode(self, mode):
        now = self._clock()
        self.advance(now)
        if mode not in ('autonomous', 'manual'):
            return False
        if mode == self.mode and self._state != 'switch_failed':
            return True
        if (
            not self.observations.connected
            or not self.observations.required_fresh(now)
            or self.observations.waiting_for_permission
            or bool(self._blocking_controller_fault(now))
            or self._state == 'inhibited'
            or (self._fault is not None and not self._is_benign_startup_fault())
        ):
            return False
        accepted = super().request_mode(mode)
        if accepted:
            self.observations.event('mode switch requested', now, targetMode=mode, gateEpoch=self.epoch)
        return accepted

    def confirm_stationary(self, sample):
        accepted = super().confirm_stationary(sample)
        if accepted:
            if self.mode == 'manual' and self._is_benign_startup_fault():
                self._fault = None
                self._pending = None
            self._manual_local_deadline_ns = 0
            self._manual_waiting = False
            self.observations.event(
                'mode switch confirmed',
                self._clock(),
                mode=self.mode,
                gateEpoch=self.epoch,
                generation=self.generation,
            )
        return accepted

    def clear_inhibit(self) -> bool:
        """Explicit stationary recovery from transient physical inhibit (never auto-clears)."""
        now = self._clock()
        if (
            not self.observations.connected
            or bool(self._blocking_controller_fault(now))
            or not self.observations.required_fresh(now)
        ):
            return False
        if self._state not in ('inhibited', 'switch_failed') and self._fault is None and self._input_problem is None:
            return True
        wheel_h = self.observations.health(now)['wheel_feedback']
        if wheel_h.status != 'fresh' or wheel_h.sample is None:
            return False
        if (
            max(abs(wheel_h.sample.payload.left_velocity), abs(wheel_h.sample.payload.right_velocity))
            > STATIONARY_RAD_S
        ):
            return False
        self.stop()
        self._fault = None
        self._pending = None
        self._input_problem = None
        self._switch = None
        self.generation += 1
        self._sequence = -1
        self._state = 'stopped'
        self.observations.event(
            'inhibit cleared',
            now,
            mode=self.mode,
            gateEpoch=self.epoch,
            generation=self.generation,
        )
        return True

    def admit_manual_drive(
        self,
        *,
        seq: int,
        linear_mps: float,
        angular_radps: float,
        lease_duration_ms: int = 180,
        session_id: str | None = None,
        gate_epoch: str | None = None,
        mode_generation: int | None = None,
    ) -> dict:
        """Clamps manual velocity via CommandGate and drives C3 with 250ms DRIVE / <=180ms local STOP."""
        now = self._clock()
        self.advance(now)
        if self.mode != 'manual':
            return {
                'ok': True,
                'accepted': False,
                'clampedLinearMps': 0.0,
                'clampedAngularRadps': 0.0,
                'reason': 'not in manual mode',
            }
        if (
            self._state not in ('stopped', 'forwarding')
            or self._fault is not None
            or not self.observations.connected
            or not self.observations.required_fresh(now)
        ):
            return {
                'ok': True,
                'accepted': False,
                'clampedLinearMps': 0.0,
                'clampedAngularRadps': 0.0,
                'reason': self._fault.cause if self._fault is not None else 'hardware inhibited',
            }
        if (
            (gate_epoch is not None and gate_epoch != self.epoch)
            or (
                mode_generation is not None and (type(mode_generation) is not int or mode_generation != self.generation)
            )
            or type(seq) is not int
            or seq <= self._sequence
            or type(lease_duration_ms) is not int
            or not (50 <= lease_duration_ms <= 300)
            or not finite(linear_mps)
            or not finite(angular_radps)
        ):
            return {
                'ok': True,
                'accepted': False,
                'clampedLinearMps': 0.0,
                'clampedAngularRadps': 0.0,
                'reason': 'invalid drive parameters or stale fencing',
            }
        now_sec = now / 1e9
        self._manual_limiter.receive(float(linear_mps), float(angular_radps), now_sec)
        clamped_lin, clamped_ang = self._manual_limiter.output(now_sec)
        if clamped_lin == 0.0 and clamped_ang == 0.0:
            self._sequence = seq
            self.stop()
            return {
                'ok': True,
                'accepted': True,
                'clampedLinearMps': 0.0,
                'clampedAngularRadps': 0.0,
                'reason': None,
            }

        local_expiry = now + min(lease_duration_ms * MS, MANUAL_LOCAL_LEASE_NS)
        if self._authorization is None:
            self._manual_auth_counter += 1
            sid = (
                session_id
                if (isinstance(session_id, str) and session_id and session_id != 'none')
                else 'manual-operator'
            )
            auth_id = f'manual-{self.generation}-{self._manual_auth_counter}'
            auth = MotionAuthorization(sid, auth_id, self.epoch, self.generation, True, now + WINDOW_NS)
            if not self.observations.request_authority(auth):
                return {
                    'ok': True,
                    'accepted': False,
                    'clampedLinearMps': 0.0,
                    'clampedAngularRadps': 0.0,
                    'reason': 'controller disconnected',
                }
            self._authorization = auth
            self._manual_local_deadline_ns = local_expiry
            self._manual_waiting = True
            self._sequence = seq
            return {
                'ok': True,
                'accepted': True,
                'clampedLinearMps': clamped_lin,
                'clampedAngularRadps': clamped_ang,
                'reason': 'waiting_for_permission',
            }

        if self.observations.waiting_for_permission:
            self._manual_local_deadline_ns = local_expiry
            self._manual_waiting = True
            self._sequence = seq
            return {
                'ok': True,
                'accepted': True,
                'clampedLinearMps': clamped_lin,
                'clampedAngularRadps': clamped_ang,
                'reason': 'waiting_for_permission',
            }

        # Renew local authorization timestamp so advance() does not expire a healthy manual hold.
        self._authorization = MotionAuthorization(
            self._authorization.session_id,
            self._authorization.authorization_id,
            self.epoch,
            self.generation,
            True,
            now + WINDOW_NS,
        )
        wire_cmd = ModeDriveAdmission(
            gate_epoch=self.epoch,
            mode_generation=self.generation,
            source_mode='manual',
            sequence=seq,
            valid_until_ns=now + DRIVE_NS,
            linear=clamped_lin,
            angular=clamped_ang,
            session_id=self._authorization.session_id,
            authorization_id=self._authorization.authorization_id,
        )
        if not self.observations.drive(wire_cmd, now):
            return {
                'ok': True,
                'accepted': False,
                'clampedLinearMps': 0.0,
                'clampedAngularRadps': 0.0,
                'reason': 'controller drive rejected',
            }
        self._sequence = seq
        self._drive = (clamped_lin, clamped_ang)
        self._drive_deadline_ns = local_expiry
        self._manual_local_deadline_ns = local_expiry
        self._manual_waiting = False
        self._state = 'forwarding'
        return {
            'ok': True,
            'accepted': True,
            'clampedLinearMps': clamped_lin,
            'clampedAngularRadps': clamped_ang,
            'reason': None,
        }

    def _check_inputs(self, now):
        self._ever_ready = self._ever_ready or self.observations.required_fresh(now)
        if not self._ever_ready:
            return
        controller_fault = self.observations.controller_fault
        if controller_fault == CONTROLLER_OUTPUT_FAULT:
            if self._fault is None or self._fault.cause != controller_fault:
                self._inhibit(controller_fault, now)
        elif controller_fault and self._authorization is not None and not self.observations.waiting_for_permission:
            self._inhibit(controller_fault, now)
        if self.observations.connected or self._input_problem != 'link lost':
            super()._check_inputs(now)
        if not self.observations.connected:
            self._input_problem = 'link lost'

    def _valid_authority(self, authorization, now):
        return (
            self.observations.connected
            and self.observations.controller_fault != CONTROLLER_OUTPUT_FAULT
            and super()._valid_authority(authorization, now)
        )

    def authorize(self, authorization):
        accepted = super().authorize(authorization)
        return accepted and self.observations.request_authority(authorization)

    def resume(self, request):
        result = super().resume(request)
        if result == 'accepted':
            self.observations.request_authority(request)
        return result

    def admit(self, command, channel):
        now = self._clock()
        self.advance(now)
        if (
            self._state not in ('stopped', 'forwarding')
            or self._fault is not None
            or not self._valid_drive(command, channel, now)
            or not self._authorized_drive(command, now)
            or not self.observations.drive(command, now)
        ):
            return False
        self._sequence = command.sequence
        self._drive = (command.linear, command.angular)
        self._drive_deadline_ns = min(command.valid_until_ns, now + DRIVE_NS)
        self._state = 'stopped' if self._drive == ZERO else 'forwarding'
        return True

    def advance(self, now=None):
        now = self._clock() if now is None else now
        if self.mode == 'manual' and self._manual_local_deadline_ns > 0 and now >= self._manual_local_deadline_ns:
            self.observations.event(
                'manual drive lease expired',
                now,
                gateEpoch=self.epoch,
                generation=self.generation,
            )
            self.stop()
        super().advance(now)
        if self.mode == 'manual':
            self._check_inputs(now)
        if self._authorization is not None:
            self.observations.maintain_authority(now)

    def stop(self):
        self._manual_local_deadline_ns = 0
        self._manual_waiting = False
        if self.mode == 'manual':
            self._authorization = None
        super().stop()
        self.observations.revoke()

    def _inhibit(self, cause, now):
        previous = self._fault
        auth = self._authorization
        needs_new_event = previous is not None and self._pending is None and cause != previous.cause
        super()._inhibit(cause, now)
        if needs_new_event:
            self._last_fault_id += 1
            self._fault = self._pending = FaultEvent(
                self.epoch,
                self._last_fault_id,
                0,
                cause,
                now,
                auth.session_id if auth else None,
            )
        if self._fault != previous:
            self.observations.event(
                cause,
                now,
                gateEpoch=self.epoch,
                faultId=self._fault.fault_id,
                sessionId=auth.session_id if auth else None,
                authorizationId=auth.authorization_id if auth else None,
            )
