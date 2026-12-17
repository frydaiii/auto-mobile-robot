"""TDD unit tests for U2 laptop mapping domain models (Step 2)."""

from dataclasses import FrozenInstanceError

import pytest


def test_named_map_and_map_version_enforce_identity_and_immutability():
    from amr_bringup.laptop_mapping_models import (
        MapVersion,
        NamedMap,
        OccupancyGrid,
        ResumeState,
    )

    grid = OccupancyGrid('map-1', 'map', 2, 2, 0.05, (0.0, 0.0), (0, -1, 100, 0))
    state = ResumeState('map-1', 'cap-1', 1, {'nodes': 2})
    version = MapVersion(
        versionId='ver-1',
        mapId='map-1',
        committedAt=100,
        coveredThrough=90,
        occupancySnapshot=grid,
        resumeState=state,
    )
    named = NamedMap(mapId='map-1', displayName='Office', currentVersionId='ver-1')
    assert named.displayName == 'Office'
    assert version.mapId == 'map-1'

    with pytest.raises(FrozenInstanceError):
        version.versionId = 'ver-2'  # type: ignore[misc]

    with pytest.raises(ValueError):
        NamedMap(mapId='map-1', displayName='   ')

    with pytest.raises(ValueError):
        MapVersion(
            versionId='ver-bad',
            mapId='map-1',
            committedAt=100,
            coveredThrough=90,
            occupancySnapshot=OccupancyGrid('map-2', 'map', 2, 2, 0.05, (0.0, 0.0), (0, 0, 0, 0)),
            resumeState=state,
        )

    with pytest.raises(ValueError):
        MapVersion(
            versionId='ver-bad-2',
            mapId='map-1',
            committedAt=100,
            coveredThrough=90,
            occupancySnapshot=grid,
            resumeState=ResumeState('map-2', 'cap-1', 1, {}),
        )


def test_live_map_and_session_reject_cross_map_and_invalid_phases():
    from amr_bringup.laptop_mapping_models import (
        LiveMap,
        MappingSession,
        OccupancyGrid,
        PoseEstimate,
        validate_matching_context,
    )

    grid = OccupancyGrid('map-1', 'map', 2, 2, 0.05, (0.0, 0.0), (-1, 0, 0, 100))
    pose = PoseEstimate('map', 1.0, 2.0, 0.5, True, 500)
    live = LiveMap(
        liveMapId='live-1',
        mapId='map-1',
        occupancy=grid,
        mappingState={'nodes': 1},
        poseEstimate=pose,
        observationTime=500,
    )
    session = MappingSession(
        sessionId='sess-1',
        mapId='map-1',
        phase='ready',
        resumeRequired=False,
        faultReason=None,
        lastCommittedVersionId=None,
    )
    validate_matching_context(session, live_map=live)

    with pytest.raises(ValueError):
        LiveMap('live-bad', 'map-2', grid, {}, pose, 500)

    with pytest.raises(ValueError):
        MappingSession('sess-bad', 'map-1', 'unknown-phase')

    other_session = MappingSession('sess-2', 'map-2', 'ready')
    with pytest.raises(ValueError):
        validate_matching_context(other_session, live_map=live)


def test_recovery_attempt_deadline_and_single_transition():
    from amr_bringup.laptop_mapping_models import (
        RECOVERY_DEADLINE_NS,
        MappingSession,
        PoseEstimate,
        RecoveryAttempt,
        validate_matching_context,
    )

    session = MappingSession('sess-1', 'map-1', 'recovering')
    attempt = RecoveryAttempt.start('att-1', 'sess-1', 'map-1', started_at=1_000)
    assert attempt.deadline == 1_000 + RECOVERY_DEADLINE_NS
    assert attempt.outcome == 'active'
    validate_matching_context(session, recovery=attempt)

    pose = PoseEstimate('map', 0.2, -0.3, 0.1, True, 2_000)
    succeeded = attempt.finish('succeeded', candidate_pose=pose)
    assert succeeded.outcome == 'succeeded'
    assert succeeded.candidatePose == pose

    with pytest.raises(ValueError):
        succeeded.finish('cancelled')

    with pytest.raises(ValueError):
        attempt.finish('succeeded', candidate_pose=PoseEstimate('map', 0.0, 0.0, 0.0, False, 2_000))

    with pytest.raises(ValueError):
        RecoveryAttempt('att-bad', 'sess-1', 'map-1', 1_000, 1_000 + 10, 'active')

    wrong_map = RecoveryAttempt.start('att-2', 'sess-1', 'map-2', started_at=1_000)
    with pytest.raises(ValueError):
        validate_matching_context(session, recovery=wrong_map)


def test_motion_authorization_ordering_expiry_and_no_reactivation():
    from amr_bringup.laptop_mapping_models import (
        MappingSession,
        MotionAuthorization,
        validate_matching_context,
    )

    session = MappingSession('sess-1', 'map-1', 'running')
    auth = MotionAuthorization(
        authorizationId='auth-1',
        sessionId='sess-1',
        issuedAt=1_000,
        expiresAt=2_000,
        authorizationState='active',
    )
    validate_matching_context(session, authorization=auth)
    assert auth.is_active(1_999)
    assert not auth.is_active(2_000)

    expired = auth.expire(2_000)
    assert expired.authorizationState == 'expired'
    with pytest.raises(ValueError):
        expired.revoke()

    revoked = auth.revoke()
    assert revoked.authorizationState == 'revoked'
    with pytest.raises(ValueError):
        revoked.expire(2_000)

    with pytest.raises(ValueError):
        MotionAuthorization('auth-bad', 'sess-1', 2_000, 2_000, 'active')


def test_command_idempotency_and_conflicting_payload_rejection():
    from amr_bringup.laptop_mapping_models import (
        CommandAcknowledgement,
        CommandRequest,
        RequestIdempotencyLog,
    )

    log = RequestIdempotencyLog(max_entries=4)
    req = CommandRequest(requestId='req-1', command='create-map', mapSelector='Office')
    ack = CommandAcknowledgement(requestId='req-1', disposition='accepted', reason='created')
    assert log.lookup(req) is None
    log.record(req, ack)
    assert log.lookup(req) == ack

    conflict = CommandRequest(requestId='req-1', command='create-map', mapSelector='Lab')
    conflict_ack = log.lookup(conflict)
    assert conflict_ack is not None
    assert conflict_ack.disposition == 'rejected'
    assert 'conflict' in conflict_ack.reason

    with pytest.raises(ValueError):
        CommandRequest(requestId='req-2', command='invalid-command')

    # Verify bounded eviction in RequestIdempotencyLog.
    for i in range(5):
        r = CommandRequest(requestId=f'evict-{i}', command='status')
        log.record(r, CommandAcknowledgement(requestId=f'evict-{i}', disposition='accepted'))
    assert log.lookup(req) is None


def test_occupancy_grid_and_context_edge_validations():
    from amr_bringup.laptop_mapping_models import (
        MappingSession,
        MotionAuthorization,
        OccupancyGrid,
        PoseEstimate,
        validate_matching_context,
    )

    with pytest.raises(ValueError):
        OccupancyGrid('m1', 'map', 2, 2, 0.0, (0.0, 0.0), (0, 0, 0, 0))
    with pytest.raises(ValueError):
        OccupancyGrid('m1', 'map', 2, 2, 0.05, (0.0,), (0, 0, 0, 0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        OccupancyGrid('m1', 'map', 2, 2, 0.05, (0.0, 0.0), (0, 0))
    with pytest.raises(ValueError):
        OccupancyGrid('m1', 'map', 2, 2, 0.05, (0.0, 0.0), (0, 50, 0, 0))
    with pytest.raises(ValueError):
        PoseEstimate('map', float('nan'), 0.0, 0.0, True, 1)

    sess = MappingSession('sess-1', 'map-1', 'running')
    wrong_auth = MotionAuthorization('auth-1', 'sess-2', 10, 20)
    with pytest.raises(ValueError):
        validate_matching_context(sess, authorization=wrong_auth)
