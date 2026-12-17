"""Integrated U2 acceptance tests covering US1.1–US4.2, C1, C2, C5, C7 (Steps 17–18)."""

from math import hypot, radians, sin
from pathlib import Path
import yaml


FIXTURE_CONFIG = Path(__file__).resolve().parents[1] / 'config' / 'laptop_mapping_fixtures.yaml'


def _make_integrated_service(tmp_path, *, map_root=None, with_provider=True):
    from amr_bringup.laptop_mapping_node import DeterministicReturnProvider, LaptopMappingService
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    runtime_dir = tmp_path / 'rt'
    runtime_dir.mkdir(parents=True, exist_ok=True)
    runtime_dir.chmod(0o700)
    fixture = SimulationFixture()
    fixture.refresh()
    gate = SimulationModeGate(fixture.adapter, clock=lambda: fixture.now_ns, epoch='gate-int')
    assert gate.request_mode('autonomous')
    fixture.advance(0.01)
    assert gate.confirm_stationary(fixture.refresh()[1])

    provider = DeterministicReturnProvider(supported=True, stationary=True) if with_provider else None
    svc = LaptopMappingService(
        profile_id='simulation',
        robot_interface_version='1.0.0',
        adapter=fixture.adapter,
        runtime_dir=runtime_dir,
        map_root=map_root or (tmp_path / 'maps'),
        return_provider=provider,
        clock=lambda: fixture.now_ns,
        gate=gate,
    )
    return fixture, provider, svc


def test_fixture_clearance_budget_and_three_save_restart_resume_cycles(tmp_path):
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.laptop_mapping_recovery import PoseClusterHypothesis, RecoveryScanEvidence

    cfg = yaml.safe_load(FIXTURE_CONFIG.read_text(encoding='utf-8'))
    r = cfg['robot_footprint_radius_m']
    u = cfg['uncertainty_budget_m']
    t_lim = cfg['frozen_limits']['translation_error_max_m']
    h_lim = radians(cfg['frozen_limits']['heading_error_max_deg'])
    margin = t_lim + 2.0 * r * sin(h_lim / 2.0) + u
    for key in ('open_distinctive', 'tight_clearance_distinctive'):
        assert margin < cfg['scenarios'][key]['minimum_clearance_m']

    map_root = tmp_path / 'persistent_maps'
    free_counts = []
    for cycle in range(3):
        fixture, provider, svc = _make_integrated_service(tmp_path / f'c{cycle}', map_root=map_root)
        with svc:
            if cycle == 0:
                assert (
                    svc.handle_operator_payload(
                        {'requestId': f'create-{cycle}', 'command': 'create-map', 'mapSelector': 'BuildingA'}
                    )['disposition']
                    == 'accepted'
                )
                assert (
                    svc.handle_operator_payload({'requestId': f'start-{cycle}', 'command': 'start'})['disposition']
                    == 'accepted'
                )
            else:
                assert (
                    svc.handle_operator_payload(
                        {'requestId': f'sel-{cycle}', 'command': 'select-map', 'mapSelector': 'BuildingA'}
                    )['disposition']
                    == 'accepted'
                )
                # Public restart recovery path: resume -> 3 stationary distinctive scans -> running.
                provider.set_state(supported=True, stationary=True, sampled_at_ns=fixture.now_ns)
                svc.poll_return_provider()
                assert (
                    svc.handle_operator_payload({'requestId': f'res-{cycle}', 'command': 'resume'})['disposition']
                    == 'accepted'
                )
                assert svc.status_snapshot()['phase'] == 'recovering'
                for seq in range(2, 5):
                    fixture.advance(0.05)
                    fixture.refresh()
                    svc.coordinator.update_support(
                        supported=True, stationary=True, sequence=seq, sampled_at_ns=fixture.now_ns
                    )
                    svc.coordinator.submit_recovery_scan(
                        RecoveryScanEvidence(
                            stationary=True,
                            nonparallel_wall_segments=2,
                            clusters=(
                                PoseClusterHypothesis(0.15, 0.15, 0.0, 0.92),
                                PoseClusterHypothesis(0.95, 0.95, 1.5, 0.55),
                            ),
                        )
                    )
                assert svc.status_snapshot()['phase'] == 'running'

            map_id = svc.status_snapshot()['mapId']
            pose = PoseEstimate('map', 0.15, 0.15, 0.0, True, fixture.now_ns)
            svc.backend.apply_observation(
                map_id=map_id,
                pose=pose,
                free_cells=[(1 + cycle, 1), (1 + cycle, 2)],
                occupied_cells=[(0, 0), (1, 0), (0, 1)],
                observed_at_ns=fixture.now_ns,
            )
            assert (
                svc.handle_operator_payload({'requestId': f'stop-{cycle}', 'command': 'stop'})['disposition']
                == 'accepted'
            )
            svc.step_once()
            assert svc.status_snapshot()['phase'] == 'stopped'
            free_counts.append(svc.backend.live_map(map_id).occupancy.cells.count(0))

    assert free_counts[0] < free_counts[1] < free_counts[2]


def test_integrated_distinctive_open_and_tight_recovery_and_ambiguous_stopped(tmp_path):
    from amr_bringup.laptop_mapping_models import PoseEstimate
    from amr_bringup.laptop_mapping_recovery import (
        PoseClusterHypothesis,
        RecoveryScanEvidence,
        wrapped_heading_error_rad,
    )

    cfg = yaml.safe_load(FIXTURE_CONFIG.read_text(encoding='utf-8'))
    t_lim = cfg['frozen_limits']['translation_error_max_m']
    h_lim = radians(cfg['frozen_limits']['heading_error_max_deg'])

    # Both open and tight-clearance distinctive placements meet frozen pose limits within 60s.
    for idx, case in enumerate(('open_distinctive', 'tight_clearance_distinctive')):
        gt = cfg['scenarios'][case]['ground_truth_pose']
        fixture, provider, svc = _make_integrated_service(tmp_path / f's{idx}')
        with svc:
            svc.handle_operator_payload({'requestId': 'm1', 'command': 'create-map', 'mapSelector': case})
            map_id = svc.status_snapshot()['mapId']
            svc.backend.apply_observation(
                map_id=map_id,
                pose=PoseEstimate('map', gt['x'], gt['y'], gt['yaw'], True, fixture.now_ns),
                free_cells=[(1, 1), (2, 1)],
                occupied_cells=[(0, 0), (1, 0), (0, 1)],
                observed_at_ns=fixture.now_ns,
            )
            svc.handle_operator_payload({'requestId': 'm2', 'command': 'start'})
            provider.set_state(supported=True, stationary=True, sampled_at_ns=fixture.now_ns)
            svc.poll_return_provider()
            svc.handle_operator_payload({'requestId': 'm3', 'command': 'pause', 'chargingIntent': True})
            svc.step_once()
            token = svc.coordinator.charging_token
            assert svc.status_snapshot()['chargingReady'] is True

            fixture.advance(0.05)
            fixture.refresh()
            provider.set_state(supported=False, stationary=False, sampled_at_ns=fixture.now_ns)
            svc.poll_return_provider()
            fixture.advance(0.05)
            fixture.refresh()
            started_ns = fixture.now_ns
            assert svc.coordinator.submit_return_evidence(token, sequence=10, sampled_at_ns=fixture.now_ns)

            for seq in range(11, 14):
                fixture.advance(0.05)
                fixture.refresh()
                svc.coordinator.update_support(
                    supported=True, stationary=True, sequence=seq, sampled_at_ns=fixture.now_ns
                )
                svc.coordinator.submit_recovery_scan(
                    RecoveryScanEvidence(
                        stationary=True,
                        nonparallel_wall_segments=2,
                        clusters=(
                            PoseClusterHypothesis(gt['x'] + 0.03, gt['y'] - 0.02, gt['yaw'] + 0.02, 0.91),
                            PoseClusterHypothesis(gt['x'] + 1.2, gt['y'] + 1.2, gt['yaw'] + 1.5, 0.55),
                        ),
                    )
                )
            elapsed_s = (fixture.now_ns - started_ns) / 1e9
            assert elapsed_s < 60.0
            assert svc.status_snapshot()['phase'] == 'running'
            est = svc.backend.live_map(map_id).poseEstimate
            assert est is not None
            assert hypot(est.x - gt['x'], est.y - gt['y']) <= t_lim
            assert wrapped_heading_error_rad(est.yaw, gt['yaw']) <= h_lim

    # Ambiguous symmetric scenario stays stopped and fails at the 60s monotonic deadline.
    amb_gt = cfg['scenarios']['ambiguous_symmetric']['ground_truth_pose']
    fixture, provider, svc = _make_integrated_service(tmp_path / 'amb')
    with svc:
        svc.handle_operator_payload({'requestId': 'a1', 'command': 'create-map', 'mapSelector': 'ambiguous_symmetric'})
        map_id = svc.status_snapshot()['mapId']
        svc.backend.apply_observation(
            map_id=map_id,
            pose=PoseEstimate('map', amb_gt['x'], amb_gt['y'], amb_gt['yaw'], True, fixture.now_ns),
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (0, 1)],
            observed_at_ns=fixture.now_ns,
        )
        svc.handle_operator_payload({'requestId': 'a2', 'command': 'start'})
        provider.set_state(supported=True, stationary=True, sampled_at_ns=fixture.now_ns)
        svc.poll_return_provider()
        svc.handle_operator_payload({'requestId': 'a3', 'command': 'pause', 'chargingIntent': True})
        svc.step_once()
        token = svc.coordinator.charging_token
        fixture.advance(0.05)
        fixture.refresh()
        provider.set_state(supported=False, stationary=False, sampled_at_ns=fixture.now_ns)
        svc.poll_return_provider()
        fixture.advance(0.05)
        fixture.refresh()
        assert svc.coordinator.submit_return_evidence(token, sequence=10, sampled_at_ns=fixture.now_ns)
        for seq in range(11, 14):
            fixture.advance(0.05)
            fixture.refresh()
            svc.coordinator.update_support(supported=True, stationary=True, sequence=seq, sampled_at_ns=fixture.now_ns)
            svc.coordinator.submit_recovery_scan(
                RecoveryScanEvidence(
                    stationary=True,
                    nonparallel_wall_segments=2,
                    clusters=(
                        PoseClusterHypothesis(amb_gt['x'], amb_gt['y'], 0.0, 0.89),
                        PoseClusterHypothesis(amb_gt['x'] + 0.5, amb_gt['y'] + 0.5, 3.14, 0.84),
                    ),
                )
            )
        assert svc.status_snapshot()['phase'] == 'recovering'
        fixture.advance(60.0)
        svc.step_once()
        assert svc.status_snapshot()['phase'] == 'faulted'
        assert svc.status_snapshot()['faultReason'] == 'localization-failed'


def test_integrated_obstacle_avoidance_and_persistent_clearing_separately(tmp_path):
    from amr_bringup.laptop_mapping_backend import FIXED_WALL_TOLERANCE_M, max_wall_edge_deviation_m
    from amr_bringup.laptop_mapping_models import PoseEstimate

    fixture, _, svc = _make_integrated_service(tmp_path / 'obs')
    with svc:
        svc.handle_operator_payload({'requestId': 'o1', 'command': 'create-map', 'mapSelector': 'ObsRoom'})
        map_id = svc.status_snapshot()['mapId']
        pose = PoseEstimate('map', 0.075, 0.075, 0.0, True, fixture.now_ns)
        # Capture clean fixed-wall baseline BEFORE introducing the temporary obstacle.
        svc.backend.apply_observation(
            map_id=map_id,
            pose=pose,
            free_cells=[(1, 1), (2, 1), (3, 1)],
            occupied_cells=[(0, 0), (1, 0), (2, 0)],
            observed_at_ns=fixture.now_ns,
        )
        baseline = svc.backend.live_map(map_id).occupancy

        # Introduce temporary obstacle at (3, 1) and verify live avoidance withdraws route.
        svc.backend.apply_observation(
            map_id=map_id,
            pose=pose,
            free_cells=[(1, 1), (2, 1)],
            occupied_cells=[(0, 0), (1, 0), (2, 0), (3, 1)],
            observed_at_ns=fixture.now_ns + 500,
        )
        with_obs = svc.backend.live_map(map_id).occupancy
        live_decision = svc.planner.propose(with_obs, pose, live_obstacles={(2, 1), (1, 2), (0, 1)})
        assert live_decision.linear_mps == 0.0

        # Check 2 (persistent clearing): clear (3, 1), save, reload, confirm clear and symmetric walls <= 0.15m.
        svc.backend.apply_observation(
            map_id=map_id,
            pose=pose,
            free_cells=[(3, 1)],
            occupied_cells=[(0, 0), (1, 0), (2, 0)],
            observed_at_ns=fixture.now_ns + 1_000,
        )
        assert svc.handle_operator_payload({'requestId': 'o2', 'command': 'stop'})['disposition'] == 'accepted'
        svc.step_once()
        reloaded = svc.store.load_current(map_id)
        assert reloaded.occupancySnapshot.cells[1 * reloaded.occupancySnapshot.width + 3] == 0
        assert max_wall_edge_deviation_m(baseline, reloaded.occupancySnapshot) <= FIXED_WALL_TOLERANCE_M
