"""TDD unit tests for U2 session coordinator, recovery controller, and charging return (Step 11)."""


def _make_runtime(tmp_path):
    from amr_bringup.laptop_mapping_backend import SlamToolboxBackendAdapter
    from amr_bringup.laptop_mapping_recovery import RecoveryController
    from amr_bringup.laptop_mapping_session import SessionCoordinator
    from amr_bringup.laptop_mapping_store import MapStore
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    fixture = SimulationFixture()
    fixture.refresh()
    gate = SimulationModeGate(fixture.adapter, clock=lambda: fixture.now_ns, epoch='gate-u2')
    assert gate.request_mode('autonomous')
    fixture.advance(0.01)
    assert gate.confirm_stationary(fixture.refresh()[1])

    store = MapStore(tmp_path / 'maps')
    backend = SlamToolboxBackendAdapter(width=6, height=6, resolution=0.1)
    recovery = RecoveryController()
    coordinator = SessionCoordinator(
        store=store,
        backend=backend,
        gate=gate,
        recovery=recovery,
        clock=lambda: fixture.now_ns,
        profile_epoch='profile-1',
        charging_return_supported=True,
    )
    return fixture, gate, store, backend, recovery, coordinator


def _distinctive_scans(x=0.25, y=0.25, yaw=0.0):
    from amr_bringup.laptop_mapping_recovery import PoseClusterHypothesis, RecoveryScanEvidence

    return [
        RecoveryScanEvidence(
            stationary=True,
            nonparallel_wall_segments=2,
            clusters=(
                PoseClusterHypothesis(x=x, y=y, yaw=yaw, inlier_fraction=0.92),
                PoseClusterHypothesis(x=x + 0.8, y=y + 0.8, yaw=1.5, inlier_fraction=0.60),
            ),
        )
        for _ in range(3)
    ]


def test_ordinary_stop_never_issues_charging_token_and_separates_ack_from_save(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate

    fixture, gate, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        assert coord.handle_command(CommandRequest('r1', 'create-map', 'Office')).disposition == 'accepted'
        pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
        backend.apply_observation(
            map_id=coord.status().mapId,
            pose=pose,
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        assert coord.handle_command(CommandRequest('r2', 'start')).disposition == 'accepted'
        assert coord.status().phase == 'running'

        # Ordinary Stop: acknowledges immediately in 'saving' with gate revoked before disk commit.
        ack = coord.handle_command(CommandRequest('r3', 'stop'))
        assert ack.disposition == 'accepted'
        assert coord.status().phase == 'saving'
        assert coord.has_pending_save
        coord.flush_pending_save()
        assert coord.status().phase == 'stopped'
        assert coord.charging_token is None
        assert not coord.charging_ready

        # Restart and issue explicit charging-intent Pause with failed save then stopped retry.
        assert coord.handle_command(CommandRequest('r4', 'resume')).disposition == 'accepted'
        coord.update_support(supported=True, stationary=True, sequence=1, sampled_at_ns=fixture.now_ns)
        ack2 = coord.handle_command(CommandRequest('r5', 'pause', chargingIntent=True))
        assert ack2.disposition == 'accepted'
        coord.flush_pending_save(fail_at='flush')
        assert coord.status().phase == 'faulted'
        assert coord.has_pending_save
        # Stopped retry with a new requestId reuses retained capture and succeeds.
        assert coord.handle_command(CommandRequest('r6', 'pause', chargingIntent=True)).disposition == 'accepted'
        coord.flush_pending_save()
        assert coord.status().phase == 'paused'
        assert coord.charging_token is not None
        assert coord.charging_ready
    finally:
        store.close()


def test_charging_return_relocalizes_automatically_and_cancels_on_stop_or_second_lift(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate

    fixture, gate, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        coord.handle_command(CommandRequest('c1', 'create-map', 'Hall'))
        pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
        backend.apply_observation(
            map_id=coord.status().mapId,
            pose=pose,
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        coord.handle_command(CommandRequest('c2', 'start'))
        coord.update_support(supported=True, stationary=True, sequence=1, sampled_at_ns=fixture.now_ns)
        coord.handle_command(CommandRequest('c3', 'pause', chargingIntent=True))
        coord.flush_pending_save()
        token = coord.charging_token
        assert token is not None

        # Lift -> return sequence starts stationary recovery automatically.
        fixture.advance(0.05)
        fixture.refresh()
        coord.update_support(supported=False, stationary=False, sequence=2, sampled_at_ns=fixture.now_ns)
        fixture.advance(0.05)
        fixture.refresh()
        assert coord.submit_return_evidence(token, sequence=3, sampled_at_ns=fixture.now_ns)
        assert coord.status().phase == 'recovering'

        # Replay of the same token is rejected (single-use).
        assert not coord.submit_return_evidence(token, sequence=4, sampled_at_ns=fixture.now_ns)

        # Mismatched generation / support_revision scan is ignored.
        coord.submit_recovery_scan(_distinctive_scans()[0], transition_generation=coord.transition_generation + 9)
        assert coord.status().phase == 'recovering'

        # Second lift during matching cancels recovery and revokes eligibility.
        fixture.advance(0.05)
        fixture.refresh()
        coord.update_support(supported=False, stationary=False, sequence=5, sampled_at_ns=fixture.now_ns)
        assert coord.status().phase == 'faulted'
        assert coord.status().resumeRequired is True

        # Explicit resume after support & freshness return starts fresh recovery and succeeds on 3 scans.
        fixture.advance(0.05)
        fixture.refresh()
        coord.update_support(supported=True, stationary=True, sequence=6, sampled_at_ns=fixture.now_ns)
        assert coord.handle_command(CommandRequest('c4', 'resume')).disposition == 'accepted'
        assert coord.status().phase == 'recovering'
        for seq_idx, scan in enumerate(_distinctive_scans(), start=7):
            fixture.advance(0.05)
            fixture.refresh()
            coord.update_support(supported=True, stationary=True, sequence=seq_idx, sampled_at_ns=fixture.now_ns)
            coord.submit_recovery_scan(scan)
        assert coord.status().phase == 'running'
        assert gate.snapshot().fault is None
    finally:
        store.close()


def test_late_match_after_stop_and_delayed_support_heartbeat_source_expiry(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate

    fixture, gate, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        coord.handle_command(CommandRequest('s1', 'create-map', 'Corridor'))
        pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
        backend.apply_observation(
            map_id=coord.status().mapId,
            pose=pose,
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        coord.handle_command(CommandRequest('s2', 'start'))
        coord.update_support(supported=True, stationary=True, sequence=1, sampled_at_ns=fixture.now_ns)
        coord.handle_command(CommandRequest('s3', 'pause', chargingIntent=True))
        coord.flush_pending_save()
        token = coord.charging_token
        gen_before_stop = coord.transition_generation

        # Operator issues Stop before return completes -> rotates generation and cancels token.
        coord.handle_command(CommandRequest('s4', 'stop'))
        coord.flush_pending_save()
        assert coord.transition_generation > gen_before_stop
        assert not coord.submit_return_evidence(token, sequence=2, sampled_at_ns=fixture.now_ns)

        # Delayed support heartbeat: sampled 260ms ago (exceeds 250ms source age) even if just received.
        fixture.advance(0.30)
        fixture.refresh()
        stale_sampled_at = fixture.now_ns - 260_000_000
        assert not coord.update_support(
            supported=True,
            stationary=True,
            sequence=3,
            sampled_at_ns=stale_sampled_at,
        )
        assert not coord.support_is_fresh(fixture.now_ns)
    finally:
        store.close()


def test_ambiguous_recovery_stays_stopped_and_fails_at_deadline(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate
    from amr_bringup.laptop_mapping_recovery import PoseClusterHypothesis, RecoveryScanEvidence

    fixture, _, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        coord.handle_command(CommandRequest('a1', 'create-map', 'Symmetric'))
        pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
        backend.apply_observation(
            map_id=coord.status().mapId,
            pose=pose,
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        coord.handle_command(CommandRequest('a2', 'start'))
        coord.handle_command(CommandRequest('a3', 'pause'))
        coord.flush_pending_save()
        coord.invalidate_pose()
        coord.update_support(supported=True, stationary=True, sequence=1, sampled_at_ns=fixture.now_ns)
        assert coord.handle_command(CommandRequest('a4', 'resume')).disposition == 'accepted'
        assert coord.status().phase == 'recovering'

        # Competitor within 0.10 margin -> stays recovering, never arms.
        ambiguous = RecoveryScanEvidence(
            stationary=True,
            nonparallel_wall_segments=2,
            clusters=(
                PoseClusterHypothesis(x=0.2, y=0.2, yaw=0.0, inlier_fraction=0.88),
                PoseClusterHypothesis(x=0.9, y=0.9, yaw=3.1, inlier_fraction=0.82),
            ),
        )
        for seq in range(2, 5):
            fixture.advance(0.05)
            fixture.refresh()
            coord.update_support(supported=True, stationary=True, sequence=seq, sampled_at_ns=fixture.now_ns)
            coord.submit_recovery_scan(ambiguous)
        assert coord.status().phase == 'recovering'

        # Advance past 60s monotonic deadline -> fails localization, preserves selected map.
        fixture.advance(60.0)
        coord.tick()
        assert coord.status().phase == 'faulted'
        assert coord.status().faultReason == 'localization-failed'
        assert coord.status().mapId is not None
    finally:
        store.close()


def test_session_edge_guards_latch_preservation_and_checkpoint_cutoff(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest
    from amr_bringup.laptop_mapping_recovery import PoseClusterHypothesis, RecoveryScanEvidence

    fixture, gate, store, backend, recovery, coord = _make_runtime(tmp_path)
    try:
        assert coord.status().phase == 'stopped'
        assert coord.handle_command(CommandRequest('e0', 'inspect-map')).disposition == 'rejected'
        assert coord.handle_command(CommandRequest('e1', 'start')).disposition == 'rejected'
        assert coord.handle_command(CommandRequest('e2', 'pause')).disposition == 'rejected'
        assert coord.handle_command(CommandRequest('e3', 'select-map', 'Nope')).disposition == 'rejected'

        coord.handle_command(CommandRequest('e4', 'create-map', 'EdgeMap'))
        assert coord.handle_command(CommandRequest('e4', 'create-map', 'EdgeMap')).disposition == 'accepted'
        assert coord.handle_command(CommandRequest('e5', 'inspect-map')).disposition == 'accepted'
        assert coord.handle_command(CommandRequest('e6', 'status')).disposition == 'accepted'

        coord.handle_command(CommandRequest('e7', 'start'))
        assert coord.handle_command(CommandRequest('e8', 'start')).disposition == 'accepted'
        assert coord.handle_command(CommandRequest('e9', 'create-map', 'Other')).disposition == 'rejected'
        assert coord.handle_command(CommandRequest('e10', 'select-map', 'EdgeMap')).disposition == 'rejected'

        # Trigger checkpoint progress budget cutoff (> 45s without commit) via tick().
        fixture.advance(46.0)
        fixture.refresh()
        coord.tick()
        assert coord.status().phase == 'faulted'
        assert coord.status().resumeRequired is True
        # Start while faulted is rejected; map switch preserves resumeRequired latch.
        assert coord.handle_command(CommandRequest('e11', 'start')).disposition == 'rejected'
        assert coord.handle_command(CommandRequest('e11b', 'create-map', 'SecondMap')).disposition == 'accepted'
        assert coord.status().resumeRequired is True
        assert coord.handle_command(CommandRequest('e11c', 'start')).disposition == 'rejected'

        # Stale inputs reject resume.
        fixture.advance(0.6)
        assert coord.handle_command(CommandRequest('e12', 'resume')).disposition == 'rejected'
        fixture.refresh()

        # Non-increasing support sequence is ignored.
        coord.update_support(supported=True, stationary=True, sequence=5, sampled_at_ns=fixture.now_ns)
        assert not coord.update_support(supported=True, stationary=True, sequence=5, sampled_at_ns=fixture.now_ns)

        # Exercise recovery resets then stale input during recovery.
        coord.invalidate_pose()
        assert coord.handle_command(CommandRequest('e13', 'resume')).disposition == 'accepted'
        assert recovery.active_attempt is not None
        coord.submit_recovery_scan(RecoveryScanEvidence(False, 2, (PoseClusterHypothesis(0.1, 0.1, 0.0, 0.95),)))
        coord.submit_recovery_scan(RecoveryScanEvidence(True, 1, (PoseClusterHypothesis(0.1, 0.1, 0.0, 0.95),)))
        coord.submit_recovery_scan(RecoveryScanEvidence(True, 2, (PoseClusterHypothesis(0.1, 0.1, 0.0, 0.50),)))
        coord.submit_recovery_scan(RecoveryScanEvidence(True, 2, (PoseClusterHypothesis(0.1, 0.1, 0.0, 0.95),)))
        coord.submit_recovery_scan(RecoveryScanEvidence(True, 2, (PoseClusterHypothesis(0.9, 0.9, 1.0, 0.95),)))
        assert coord.status().phase == 'recovering'

        fixture.advance(0.6)
        coord.submit_recovery_scan(RecoveryScanEvidence(True, 2, (PoseClusterHypothesis(0.9, 0.9, 1.0, 0.95),)))
        assert coord.status().phase == 'faulted'
    finally:
        store.close()


def _simulate_room_scan(grid, x, y, yaw, num_beams=36):
    from math import cos, pi, sin
    from amr_bringup.simulation_adapter import Lidar

    angle_start = -pi
    angle_inc = (2.0 * pi) / num_beams
    range_min, range_max = 0.15, 3.0
    step = grid.resolution * 0.25
    ranges = []
    for idx in range(num_beams):
        ang = yaw + angle_start + idx * angle_inc
        ca, sa = cos(ang), sin(ang)
        hit = None
        dist = range_min
        while dist <= range_max:
            cx = int((x + dist * ca - grid.origin[0]) / grid.resolution)
            cy = int((y + dist * sa - grid.origin[1]) / grid.resolution)
            if not (0 <= cx < grid.width and 0 <= cy < grid.height):
                break
            if grid.cells[cy * grid.width + cx] == 100:
                hit = dist
                break
            dist += step
        ranges.append(hit)
    return Lidar(angle_start, angle_inc, range_min, range_max, tuple(ranges))


def _build_room_grid(map_id, *, asymmetric: bool):
    from amr_bringup.laptop_mapping_models import OccupancyGrid

    w, h, res = 24, 20, 0.10
    cells = [0] * (w * h)
    for x in range(w):
        cells[0 * w + x] = 100
        cells[(h - 1) * w + x] = 100
    for y in range(h):
        cells[y * w + 0] = 100
        cells[y * w + (w - 1)] = 100
    if asymmetric:
        # Distinctive interior L-partition breaking 180-deg and mirror symmetry.
        for y in range(1, 9):
            cells[y * w + 14] = 100
        for x in range(14, 21):
            cells[9 * w + x] = 100
        for y in range(12, 19):
            cells[y * w + 6] = 100
    else:
        # Perfectly square 20x20 room -> 4-way rotational symmetry.
        w, h = 20, 20
        cells = [0] * (w * h)
        for i in range(w):
            cells[0 * w + i] = 100
            cells[(h - 1) * w + i] = 100
            cells[i * w + 0] = 100
            cells[i * w + (w - 1)] = 100
    return OccupancyGrid(map_id, 'map', w, h, res, (0.0, 0.0), tuple(cells))


def test_scan_to_map_relocalization_recovers_distinctive_and_rejects_symmetric_without_ground_truth():
    from math import hypot, radians
    from amr_bringup.laptop_mapping_recovery import (
        FROZEN_TRANSLATION_TOL_M,
        RecoveryController,
        match_scan_to_map,
        wrapped_heading_error_rad,
    )

    distinctive = _build_room_grid('map-dist', asymmetric=True)
    true_x, true_y, true_yaw = 0.75, 0.75, 0.35
    scan = _simulate_room_scan(distinctive, true_x, true_y, true_yaw)

    evidence = match_scan_to_map(distinctive, scan, stationary=True)
    assert evidence.nonparallel_wall_segments >= 2
    assert len(evidence.clusters) >= 1

    rec = RecoveryController()
    rec.start_attempt('att-1', 'sess-1', 'map-dist', 1_000)
    for i in range(3):
        attempt = rec.evaluate_scan(
            match_scan_to_map(distinctive, scan, stationary=True),
            now_ns=1_000 + (i + 1) * 100_000_000,
        )
    assert attempt is not None and attempt.outcome == 'succeeded'
    assert attempt.candidatePose is not None
    assert hypot(attempt.candidatePose.x - true_x, attempt.candidatePose.y - true_y) <= FROZEN_TRANSLATION_TOL_M
    assert wrapped_heading_error_rad(attempt.candidatePose.yaw, true_yaw) <= radians(5.0)

    # Symmetric square room produces competing rotational hypotheses -> never arms.
    symmetric = _build_room_grid('map-sym', asymmetric=False)
    sym_scan = _simulate_room_scan(symmetric, 0.65, 0.65, 0.0)
    sym_rec = RecoveryController()
    sym_rec.start_attempt('att-2', 'sess-1', 'map-sym', 1_000)
    for i in range(3):
        sym_attempt = sym_rec.evaluate_scan(
            match_scan_to_map(symmetric, sym_scan, stationary=True),
            now_ns=1_000 + (i + 1) * 100_000_000,
        )
    assert sym_attempt is not None and sym_attempt.outcome == 'active'


def test_session_coordinator_drive_forwarding_renewal_waiting_and_exhaustion_completion(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate
    from amr_bringup.laptop_mapping_planner import ExplorationProposal

    fixture, gate, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        assert coord.handle_command(CommandRequest('d1', 'create-map', 'DriveMap')).disposition == 'accepted'
        pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
        backend.apply_observation(
            map_id=coord.status().mapId,
            pose=pose,
            free_cells=[(1, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        assert coord.handle_command(CommandRequest('d2', 'start')).disposition == 'accepted'

        # Exploring proposal forwards through gate.
        assert coord.submit_drive_proposal(ExplorationProposal('exploring', 0.12, 0.05, (2, 1)))
        assert gate.output() == (0.12, 0.05)
        assert gate.snapshot().state == 'forwarding'

        # Renew authorization before 2s expiry while healthy.
        for _ in range(10):
            fixture.advance(0.25)
            fixture.refresh()
            coord.tick()
            assert coord.submit_drive_proposal(ExplorationProposal('exploring', 0.10, 0.0, (2, 1)))
        assert coord.status().phase == 'running'
        assert gate.output() == (0.10, 0.0)

        # Waiting proposal withdraws drive cleanly without faulting.
        assert coord.submit_drive_proposal(ExplorationProposal('waiting', 0.0, 0.0, None))
        assert gate.output() == (0.0, 0.0)
        assert coord.status().phase == 'running'

        # Proven exhaustion revokes motion before capture and commits completed status.
        assert coord.complete_exploration()
        assert coord.status().phase == 'saving'
        assert gate.output() == (0.0, 0.0)
        coord.flush_pending_save()
        assert coord.status().phase == 'completed'
        assert coord.status().lastCommittedVersionId is not None

        # Drive proposals and completion when not running are rejected cleanly.
        assert not coord.submit_drive_proposal(ExplorationProposal('exploring', 0.10, 0.0, (2, 1)))
        assert not coord.complete_exploration()

        # Running session with stale gate input transitions to faulted on submit_drive_proposal.
        assert coord.handle_command(CommandRequest('d3', 'resume')).disposition == 'accepted'
        fixture.advance(0.6)
        assert not coord.submit_drive_proposal(ExplorationProposal('exploring', 0.10, 0.0, (2, 1)))
        assert coord.status().phase == 'faulted'
        assert coord.status().resumeRequired is True
    finally:
        store.close()


def test_session_coordinator_periodic_checkpoint_commits_at_20s_and_faults_on_store_error(tmp_path):
    from amr_bringup.laptop_mapping_models import CommandRequest, PoseEstimate

    fixture, gate, store, backend, _, coord = _make_runtime(tmp_path)
    try:
        coord.handle_command(CommandRequest('p1', 'create-map', 'CkptMap'))
        coord.handle_command(CommandRequest('p2', 'start'))
        map_id = coord.status().mapId

        # Advance in 0.4s steps across 21s -> periodic checkpoint commits at 20s automatically.
        for step in range(53):
            fixture.advance(0.4)
            fixture.refresh()
            backend.apply_observation(
                map_id=map_id,
                pose=PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns),
                free_cells=[(1, 1), (2, 1)],
                occupied_cells=[(0, 0), (1, 0), (0, 1)],
                observed_at_ns=fixture.now_ns,
            )
            coord.tick()
        first_ver = coord.status().lastCommittedVersionId
        assert first_ver is not None
        assert coord.status().phase == 'running'

        # Advancing another 25s (46s total) stays healthy because the 20s commit reset the watermark.
        for step in range(63):
            fixture.advance(0.4)
            fixture.refresh()
            coord.tick()
        assert coord.status().phase == 'running'
        assert coord.status().lastCommittedVersionId != first_ver

        # Inject a storage failure during periodic checkpoint -> revokes gate, faults, preserves prior commit.
        prior_ver = coord.status().lastCommittedVersionId
        fixture.advance(21.0)
        fixture.refresh()
        assert not coord.maybe_checkpoint(fail_at='flush')
        assert coord.status().phase == 'faulted'
        assert coord.status().resumeRequired is True
        assert coord.status().lastCommittedVersionId == prior_ver
        assert store.load_current(map_id).versionId == prior_ver
    finally:
        store.close()
