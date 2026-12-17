"""Single-owner session coordinator for U2 laptop mapping, charging return, and gate handoff."""
from dataclasses import dataclass, replace
from time import monotonic_ns
from typing import Callable
from uuid import uuid4

from .laptop_mapping_backend import SlamToolboxBackendAdapter
from .laptop_mapping_models import (
    CommandAcknowledgement,
    CommandRequest,
    MappingSession,
    OccupancyGrid,
    PoseEstimate,
    RequestIdempotencyLog,
    ResumeState,
)
from .laptop_mapping_planner import ExplorationProposal
from .laptop_mapping_recovery import RecoveryController, RecoveryScanEvidence
from .laptop_mapping_store import CheckpointBudgetTracker, MapStore, MapStoreError
from .simulation_mode_gate import ModeDriveAdmission
from .simulation_mode_gate import MotionAuthorization as GateAuthorization
from .simulation_mode_gate import ResumeRequest, SimulationModeGate


SUPPORT_MAX_AGE_NS = 250_000_000
GRANT_WINDOW_NS = 2_000_000_000
AUTH_RENEW_LEAD_NS = 500_000_000
DRIVE_COMMAND_TTL_NS = 400_000_000


@dataclass(frozen=True)
class ChargingInterruptionToken:
    profileEpoch: str
    sessionId: str
    mapId: str
    transitionGeneration: int


@dataclass(frozen=True)
class SupportObservation:
    supportRevision: int
    sequence: int
    sampledAt: int
    receivedAt: int
    supported: bool
    stationary: bool


@dataclass(frozen=True)
class PendingTerminalSave:
    map_id: str
    capture_id: str
    covered_through_ns: int
    occupancy: OccupancyGrid
    resume_state: ResumeState
    target_phase: str
    charging_intent: bool
    generation: int


class SessionCoordinator:
    """Serializes operator commands, charging tokens, recovery, and gate authorization."""

    def __init__(
        self,
        *,
        store: MapStore,
        backend: SlamToolboxBackendAdapter,
        gate: SimulationModeGate,
        recovery: RecoveryController,
        clock: Callable[[], int] = monotonic_ns,
        profile_epoch: str = 'profile-default',
        charging_return_supported: bool = False,
        support_max_age_ns: int = SUPPORT_MAX_AGE_NS,
    ):
        self._store = store
        self._backend = backend
        self._gate = gate
        self._recovery = recovery
        self._clock = clock
        self._profile_epoch = profile_epoch
        self._charging_return_supported = charging_return_supported
        self._support_max_age_ns = support_max_age_ns

        self._idempotency = RequestIdempotencyLog()
        self._session: MappingSession | None = None
        self._session_origin: str = 'none'
        self._transition_generation = 0
        self._charging_token: ChargingInterruptionToken | None = None
        self._charging_intent_accepted = False
        self._charging_ready = False
        self._saw_lift_after_token = False

        self._support_revision = 0
        self._support: SupportObservation | None = None
        self._pose_valid = True
        self._budget: CheckpointBudgetTracker | None = None
        self._pending_save: PendingTerminalSave | None = None
        self._recovery_origin: str = 'explicit_resume'
        self._recovery_support_revision: int = 0
        self._recovery_generation: int = 0
        self._active_authorization_id: str | None = None
        self._active_auth_expires_ns: int = 0
        self._drive_sequence: int = 0

    @property
    def transition_generation(self) -> int:
        return self._transition_generation

    @property
    def charging_token(self) -> ChargingInterruptionToken | None:
        return self._charging_token

    @property
    def charging_intent_accepted(self) -> bool:
        return self._charging_intent_accepted

    @property
    def charging_ready(self) -> bool:
        return self._charging_ready

    @property
    def saw_lift_after_token(self) -> bool:
        return self._saw_lift_after_token

    @property
    def support_revision(self) -> int:
        return self._support_revision

    @property
    def has_pending_save(self) -> bool:
        return self._pending_save is not None

    @property
    def session_origin(self) -> str:
        return self._session_origin

    @property
    def pose_valid(self) -> bool:
        return self._pose_valid

    @property
    def can_resume(self) -> bool:
        return (
            self._session is not None
            and self._session.mapId != 'none'
            and self._session.phase == 'paused'
            and self._session.faultReason is None
            and self._pending_save is None
        )

    def status(self) -> MappingSession:
        if self._session is None:
            return MappingSession(
                sessionId='none',
                mapId='none',
                phase='stopped',
                resumeRequired=False,
                faultReason=None,
                lastCommittedVersionId=None,
            )
        return self._session

    def invalidate_pose(self) -> None:
        self._pose_valid = False

    def _invalidate_charging(self) -> None:
        self._charging_token = None
        self._charging_intent_accepted = False
        self._charging_ready = False
        self._saw_lift_after_token = False

    def _rotate_generation(self) -> int:
        self._transition_generation += 1
        self._invalidate_charging()
        self._recovery.cancel()
        self._gate.revoke()
        self._active_authorization_id = None
        self._active_auth_expires_ns = 0
        self._drive_sequence = 0
        return self._transition_generation

    def support_is_fresh(self, now_ns: int | None = None) -> bool:
        now = self._clock() if now_ns is None else now_ns
        obs = self._support
        if obs is None or not obs.supported:
            return False
        source_age = now - obs.sampledAt
        receive_age = now - obs.receivedAt
        if source_age < 0 or receive_age < 0:
            return False
        return max(source_age, receive_age) < self._support_max_age_ns

    def update_support(
        self,
        *,
        supported: bool,
        stationary: bool,
        sequence: int,
        sampled_at_ns: int,
    ) -> bool:
        now = self._clock()
        if self._support is not None and sequence <= self._support.sequence:
            return False
        if sampled_at_ns > now or (now - sampled_at_ns) >= self._support_max_age_ns:
            self._support_revision += 1
            self._support = SupportObservation(
                self._support_revision, sequence, sampled_at_ns, now, False, False
            )
            self._handle_support_loss('support observation stale')
            return False

        prev_supported = self._support.supported if self._support is not None else False
        if not supported:
            self._support_revision += 1
            if self._charging_token is not None:
                self._saw_lift_after_token = True
        elif not prev_supported:
            self._support_revision += 1

        self._support = SupportObservation(
            self._support_revision, sequence, sampled_at_ns, now, supported, stationary
        )
        if not supported:
            self._handle_support_loss('robot support lost')
        return True

    def _handle_support_loss(self, reason: str) -> None:
        if self._session is None:
            return
        if self._session.phase in ('running', 'recovering'):
            self._recovery.cancel()
            self._gate.revoke()
            self._active_authorization_id = None
            self._active_auth_expires_ns = 0
            self._drive_sequence = 0
            self._session = replace(
                self._session,
                phase='faulted',
                resumeRequired=True,
                faultReason=reason,
            )

    def handle_command(self, request: CommandRequest) -> CommandAcknowledgement:
        prior = self._idempotency.lookup(request)
        if prior is not None:
            return prior

        ack = self._dispatch_command(request)
        return self._idempotency.record(request, ack)

    def _dispatch_command(self, request: CommandRequest) -> CommandAcknowledgement:
        cmd = request.command
        if cmd == 'status':
            return CommandAcknowledgement(request.requestId, 'accepted', self.status().phase)
        if cmd == 'inspect-map':
            if self._session is None:
                return CommandAcknowledgement(request.requestId, 'rejected', 'no map selected')
            return CommandAcknowledgement(request.requestId, 'accepted', self._session.mapId)
        if cmd == 'create-map':
            return self._cmd_create_map(request)
        if cmd == 'select-map':
            return self._cmd_select_map(request)
        if cmd in ('start', 'resume'):
            return self._cmd_start_or_resume(request)
        if cmd in ('pause', 'stop'):
            return self._cmd_pause_or_stop(request)
        return CommandAcknowledgement(request.requestId, 'rejected', 'unsupported command')

    def _cmd_create_map(self, request: CommandRequest) -> CommandAcknowledgement:
        if self._session is not None and self._session.phase in ('running', 'recovering', 'saving'):
            return CommandAcknowledgement(request.requestId, 'rejected', 'session active')
        try:
            named = self._store.create_map(request.mapSelector or '')
        except MapStoreError as exc:
            return CommandAcknowledgement(request.requestId, 'rejected', str(exc))
        preserved_latch = bool(self._session and self._session.resumeRequired)
        self._rotate_generation()
        self._pending_save = None
        now_ns = self._clock()
        self._backend.select_new_map(named.mapId, observed_at_ns=now_ns)
        self._pose_valid = True
        self._budget = CheckpointBudgetTracker(baseline_watermark_ns=now_ns)
        self._session_origin = 'created'
        self._session = MappingSession(
            sessionId=f'sess-{uuid4().hex[:10]}',
            mapId=named.mapId,
            phase='ready',
            resumeRequired=preserved_latch,
            faultReason=None,
            lastCommittedVersionId=None,
        )
        return CommandAcknowledgement(request.requestId, 'accepted', named.mapId)

    def _cmd_select_map(self, request: CommandRequest) -> CommandAcknowledgement:
        if self._session is not None and self._session.phase in ('running', 'recovering', 'saving'):
            return CommandAcknowledgement(request.requestId, 'rejected', 'session active')
        try:
            named = self._store.select_map(request.mapSelector or '')
            now_ns = self._clock()
            if named.currentVersionId is not None:
                version = self._store.load_current(named.mapId)
                self._backend.restore(
                    named.mapId,
                    version.occupancySnapshot,
                    version.resumeState,
                    observed_at_ns=now_ns,
                )
                watermark = version.coveredThrough
            else:
                self._backend.select_new_map(named.mapId, observed_at_ns=now_ns)
                watermark = now_ns
        except (MapStoreError, ValueError) as exc:
            return CommandAcknowledgement(request.requestId, 'rejected', f'load-failed: {exc}')
        preserved_latch = bool(self._session and self._session.resumeRequired)
        self._rotate_generation()
        self._pending_save = None
        self._pose_valid = named.currentVersionId is None
        self._budget = CheckpointBudgetTracker(baseline_watermark_ns=watermark)
        self._session_origin = 'selected'
        self._session = MappingSession(
            sessionId=f'sess-{uuid4().hex[:10]}',
            mapId=named.mapId,
            phase='ready',
            resumeRequired=preserved_latch,
            faultReason=None,
            lastCommittedVersionId=named.currentVersionId,
        )
        return CommandAcknowledgement(request.requestId, 'accepted', named.mapId)

    def _arm_gate(self, *, explicit_resume: bool) -> bool:
        now = self._clock()
        snap = self._gate.snapshot()
        auth_id = f'auth-{uuid4().hex[:10]}'
        valid_until = now + GRANT_WINDOW_NS
        if snap.fault is not None:
            if not explicit_resume:
                return False
            if not self._gate.acknowledge(snap.gate_epoch, snap.fault.fault_id):
                return False
            snap = self._gate.snapshot()
            req = ResumeRequest(
                request_id=f'res-{uuid4().hex[:10]}',
                session_id=self._session.sessionId,
                gate_epoch=snap.gate_epoch,
                mode_generation=snap.generation,
                fault_id=snap.fault.fault_id,
                fault_revision=snap.fault.revision,
                authorization_id=auth_id,
                localization_valid=True,
                valid_until_ns=valid_until,
            )
            ok = self._gate.resume(req) == 'accepted'
        else:
            auth = GateAuthorization(
                session_id=self._session.sessionId,
                authorization_id=auth_id,
                gate_epoch=snap.gate_epoch,
                mode_generation=snap.generation,
                localization_valid=True,
                valid_until_ns=valid_until,
            )
            ok = self._gate.authorize(auth)
        if ok:
            self._active_authorization_id = auth_id
            self._active_auth_expires_ns = valid_until
            self._drive_sequence = 0
        return ok

    def _renew_authorization_if_needed(self, now: int) -> bool:
        if self._session is None or self._session.phase != 'running' or self._active_authorization_id is None:
            return False
        if now + AUTH_RENEW_LEAD_NS < self._active_auth_expires_ns:
            return True
        if self._recovery_origin == 'charging_return' and not self.support_is_fresh(now):
            self._handle_support_loss('support observation stale')
            return False
        snap = self._gate.snapshot()
        if snap.fault is not None:
            return False
        new_until = now + GRANT_WINDOW_NS
        auth = GateAuthorization(
            session_id=self._session.sessionId,
            authorization_id=self._active_authorization_id,
            gate_epoch=snap.gate_epoch,
            mode_generation=snap.generation,
            localization_valid=self._pose_valid,
            valid_until_ns=new_until,
        )
        if self._gate.authorize(auth):
            self._active_auth_expires_ns = new_until
            return True
        return False

    def can_admit_progress(self, now_ns: int | None = None) -> bool:
        if self._budget is None:
            return True
        now = self._clock() if now_ns is None else now_ns
        return self._budget.can_admit_progress(now)

    def maybe_checkpoint(self, *, fail_at: str | None = None) -> bool:
        """Schedules and commits a non-terminal periodic checkpoint within the 20s/45s/60s budget."""
        if self._session is None or self._session.phase != 'running' or self._budget is None:
            return True
        now = self._clock()
        if not self._budget.can_admit_progress(now):
            self._gate.revoke()
            self._active_authorization_id = None
            self._session = replace(
                self._session,
                phase='faulted',
                resumeRequired=True,
                faultReason='checkpoint progress budget cutoff reached',
            )
            return False
        if not self._budget.should_schedule_capture(now):
            return True
        try:
            capture_id = f'ckpt-{uuid4().hex[:10]}'
            grid, resume_state = self._backend.capture(self._session.mapId, capture_id=capture_id)
            version = self._store.commit_version(
                self._session.mapId,
                capture_id=capture_id,
                covered_through_ns=now,
                committed_at_ns=now,
                occupancy=grid,
                resume_state=resume_state,
                terminal=False,
                fail_at=fail_at,
            )
            self._budget.record_durable_commit(version.coveredThrough)
            self._session = replace(self._session, lastCommittedVersionId=version.versionId)
            return True
        except (MapStoreError, ValueError) as exc:
            self._gate.revoke()
            self._active_authorization_id = None
            self._session = replace(
                self._session,
                phase='faulted',
                resumeRequired=True,
                faultReason=f'save-failed: {exc}',
            )
            return False

    def submit_drive_proposal(self, proposal: ExplorationProposal) -> bool:
        """Forwards exploring proposals through gate authority or stops forwarding while waiting."""
        if self._session is None or self._session.phase != 'running' or self._active_authorization_id is None:
            return False
        now = self._clock()
        self._gate.advance(now)
        snap = self._gate.snapshot()
        if snap.fault is not None:
            self._active_authorization_id = None
            self._session = replace(
                self._session,
                phase='faulted',
                resumeRequired=True,
                faultReason=snap.fault.cause,
            )
            return False
        if self._recovery_origin == 'charging_return' and not self.support_is_fresh(now):
            self._handle_support_loss('support observation stale')
            return False
        if not self._renew_authorization_if_needed(now):
            return False
        if proposal.status != 'exploring':
            self._gate.stop()
            return True
        snap = self._gate.snapshot()
        self._drive_sequence += 1
        cmd = ModeDriveAdmission(
            gate_epoch=snap.gate_epoch,
            mode_generation=snap.generation,
            source_mode='autonomous',
            sequence=self._drive_sequence,
            valid_until_ns=now + DRIVE_COMMAND_TTL_NS,
            linear=proposal.linear_mps,
            angular=proposal.angular_radps,
            session_id=self._session.sessionId,
            authorization_id=self._active_authorization_id,
        )
        return self._gate.admit(cmd, 'autonomous')

    def complete_exploration(self) -> bool:
        """Revokes motion before capture and initiates durable completion save on exhaustion."""
        if self._session is None or self._session.phase != 'running':
            return False
        gen = self._rotate_generation()
        now = self._clock()
        capture_id = f'cap-{uuid4().hex[:10]}'
        grid, resume_state = self._backend.capture(self._session.mapId, capture_id=capture_id)
        self._pending_save = PendingTerminalSave(
            map_id=self._session.mapId,
            capture_id=capture_id,
            covered_through_ns=now,
            occupancy=grid,
            resume_state=resume_state,
            target_phase='completed',
            charging_intent=False,
            generation=gen,
        )
        self._session = replace(self._session, phase='saving')
        return True

    def _cmd_start_or_resume(self, request: CommandRequest) -> CommandAcknowledgement:
        if self._session is None:
            return CommandAcknowledgement(request.requestId, 'rejected', 'no map selected')
        if self._session.phase == 'running':
            return CommandAcknowledgement(request.requestId, 'accepted', 'already running')
        if self._pending_save is not None:
            return CommandAcknowledgement(request.requestId, 'rejected', 'pending save unresolved')
        is_explicit_resume = request.command == 'resume'
        if not is_explicit_resume and (
            self._session.phase == 'faulted' or self._session.resumeRequired
        ):
            return CommandAcknowledgement(request.requestId, 'rejected', 'explicit resume required')
        if not self._gate.observations.required_fresh(self._clock()):
            return CommandAcknowledgement(request.requestId, 'rejected', 'required inputs not fresh')

        gen = self._rotate_generation()
        if not self._pose_valid:
            attempt_id = f'att-{uuid4().hex[:10]}'
            self._recovery.start_attempt(attempt_id, self._session.sessionId, self._session.mapId, self._clock())
            self._recovery_origin = 'explicit_resume' if is_explicit_resume else 'start'
            self._recovery_support_revision = self._support_revision
            self._recovery_generation = gen
            self._session = replace(
                self._session,
                phase='recovering',
                resumeRequired=False if is_explicit_resume else self._session.resumeRequired,
                faultReason=None,
            )
            return CommandAcknowledgement(request.requestId, 'accepted', 'recovering')

        # Initial start on a fresh gate restart is allowed; subsequent fault latches require explicit resume.
        gate_fault = self._gate.snapshot().fault
        allow_clear = is_explicit_resume or (
            gate_fault is not None and gate_fault.cause == 'gate restart' and not self._session.resumeRequired
        )
        if not self._arm_gate(explicit_resume=allow_clear):
            self._session = replace(self._session, phase='faulted', resumeRequired=True, faultReason='gate ineligible')
            return CommandAcknowledgement(request.requestId, 'rejected', 'gate ineligible')
        self._session = replace(self._session, phase='running', resumeRequired=False, faultReason=None)
        return CommandAcknowledgement(request.requestId, 'accepted', 'running')

    def _cmd_pause_or_stop(self, request: CommandRequest) -> CommandAcknowledgement:
        if self._session is None:
            return CommandAcknowledgement(request.requestId, 'rejected', 'no map selected')
        if request.chargingIntent and not self._charging_return_supported:
            return CommandAcknowledgement(request.requestId, 'rejected', 'charging return unsupported')
        if request.command == 'pause' and not request.chargingIntent:
            if self._session.phase in ('paused', 'saving', 'stopped', 'completed'):
                return CommandAcknowledgement(request.requestId, 'accepted', self._session.phase)
            if self._session.phase == 'faulted' and self._pending_save is None:
                return CommandAcknowledgement(
                    request.requestId,
                    'rejected',
                    self._session.faultReason or 'session faulted',
                )

        # Revoke motion and rotate generation on the control path before any storage work.
        gen = self._rotate_generation()
        target_phase = 'paused' if request.command == 'pause' else 'stopped'
        now = self._clock()

        if request.chargingIntent:
            self._charging_intent_accepted = True

        # Reuse retained failed capture on stopped retry, or freeze a fresh capture.
        if self._pending_save is not None and self._pending_save.map_id == self._session.mapId:
            self._pending_save = replace(
                self._pending_save,
                target_phase=target_phase,
                charging_intent=request.chargingIntent,
                generation=gen,
            )
        else:
            capture_id = f'cap-{uuid4().hex[:10]}'
            grid, resume_state = self._backend.capture(self._session.mapId, capture_id=capture_id)
            self._pending_save = PendingTerminalSave(
                map_id=self._session.mapId,
                capture_id=capture_id,
                covered_through_ns=now,
                occupancy=grid,
                resume_state=resume_state,
                target_phase=target_phase,
                charging_intent=request.chargingIntent,
                generation=gen,
            )

        self._session = replace(self._session, phase='saving')
        return CommandAcknowledgement(request.requestId, 'accepted', 'saving')

    def flush_pending_save(self, *, fail_at: str | None = None) -> MappingSession:
        """Executes queued terminal persistence off the operator request admission path."""
        if self._session is None or self._pending_save is None:
            return self.status()
        pending = self._pending_save
        now = self._clock()
        try:
            version = self._store.commit_version(
                pending.map_id,
                capture_id=pending.capture_id,
                covered_through_ns=pending.covered_through_ns,
                committed_at_ns=now,
                occupancy=pending.occupancy,
                resume_state=pending.resume_state,
                terminal=True,
                fail_at=fail_at,
            )
            if self._budget is not None:
                self._budget.record_durable_commit(version.coveredThrough)
        except (MapStoreError, ValueError) as exc:
            self._invalidate_charging()
            self._session = replace(
                self._session,
                phase='faulted',
                faultReason=f'save-failed: {exc}',
            )
            return self._session

        self._pending_save = None
        preserved_fault = self._session.faultReason if self._session.resumeRequired else None
        self._session = replace(
            self._session,
            phase=pending.target_phase,
            lastCommittedVersionId=version.versionId,
            faultReason=preserved_fault,
        )
        if pending.charging_intent:
            self._pose_valid = False
            if self.support_is_fresh(now) and self._support is not None and self._support.stationary:
                self._charging_token = ChargingInterruptionToken(
                    profileEpoch=self._profile_epoch,
                    sessionId=self._session.sessionId,
                    mapId=self._session.mapId,
                    transitionGeneration=pending.generation,
                )
                self._charging_ready = True
        return self._session

    def submit_return_evidence(
        self,
        token: ChargingInterruptionToken,
        *,
        sequence: int,
        sampled_at_ns: int,
    ) -> bool:
        now = self._clock()
        if (
            self._session is None
            or not self._charging_return_supported
            or self._charging_token is None
            or token != self._charging_token
            or not self._saw_lift_after_token
            or not self._gate.observations.required_fresh(now)
        ):
            return False
        if not self.update_support(supported=True, stationary=True, sequence=sequence, sampled_at_ns=sampled_at_ns):
            return False
        # Single-use token: consume immediately.
        self._invalidate_charging()
        attempt_id = f'att-{uuid4().hex[:10]}'
        self._recovery.start_attempt(attempt_id, self._session.sessionId, self._session.mapId, now)
        self._recovery_origin = 'charging_return'
        self._recovery_support_revision = self._support_revision
        self._recovery_generation = self._transition_generation
        self._session = replace(self._session, phase='recovering', faultReason=None)
        return True

    def submit_recovery_scan(
        self,
        evidence: RecoveryScanEvidence,
        *,
        attempt_id: str | None = None,
        profile_epoch: str | None = None,
        transition_generation: int | None = None,
        support_revision: int | None = None,
    ) -> MappingSession:
        now = self._clock()
        if self._session is None or self._session.phase != 'recovering':
            return self.status()
        active = self._recovery.active_attempt
        if active is None or active.sessionId != self._session.sessionId or active.mapId != self._session.mapId:
            return self._session
        if (
            (attempt_id is not None and attempt_id != active.attemptId)
            or (profile_epoch is not None and profile_epoch != self._profile_epoch)
            or (transition_generation is not None and transition_generation != self._transition_generation)
            or (support_revision is not None and support_revision != self._support_revision)
            or self._recovery_generation != self._transition_generation
            or self._recovery_support_revision != self._support_revision
        ):
            return self._session
        if not self._gate.observations.required_fresh(now) or not self.support_is_fresh(now):
            self._recovery.cancel()
            self._gate.revoke()
            self._session = replace(
                self._session,
                phase='faulted',
                resumeRequired=True,
                faultReason='input or support stale during recovery',
            )
            return self._session

        attempt = self._recovery.evaluate_scan(evidence, now_ns=now)
        if attempt is None:
            return self._session
        if attempt.outcome == 'failed':
            self._session = replace(self._session, phase='faulted', faultReason='localization-failed')
            return self._session
        if attempt.outcome == 'succeeded' and attempt.candidatePose is not None:
            pose: PoseEstimate = attempt.candidatePose
            self._backend.apply_observation(
                map_id=self._session.mapId,
                pose=pose,
                free_cells=[],
                occupied_cells=[],
                observed_at_ns=now,
            )
            self._pose_valid = True
            if self._session.resumeRequired:
                self._session = replace(self._session, phase='stopped')
                return self._session
            explicit_resume = self._recovery_origin == 'explicit_resume'
            if self._arm_gate(explicit_resume=explicit_resume):
                self._session = replace(self._session, phase='running', faultReason=None)
            else:
                self._session = replace(
                    self._session, phase='faulted', resumeRequired=True, faultReason='gate arm failed'
                )
        return self._session

    def tick(self) -> MappingSession:
        now = self._clock()
        self._gate.advance(now)
        if self._session is None:
            return self.status()
        if self._session.phase == 'saving' and self._pending_save is not None:
            self.flush_pending_save()
        if self._session.phase == 'recovering':
            attempt = self._recovery.check_deadline(now)
            if attempt is not None and attempt.outcome == 'failed':
                self._session = replace(self._session, phase='faulted', faultReason='localization-failed')
        if self._session.phase == 'running':
            snap = self._gate.snapshot()
            if snap.fault is not None:
                self._active_authorization_id = None
                self._session = replace(
                    self._session,
                    phase='faulted',
                    resumeRequired=True,
                    faultReason=snap.fault.cause,
                )
            else:
                self._renew_authorization_if_needed(now)
                self.maybe_checkpoint()
        return self._session
