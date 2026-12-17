"""TDD tests for U2 OperatorControlCoordinator and redacted AuditLogger."""

import json

import pytest

from amr_bringup.web_control.coordinator import (
    AuditLogger,
    CONTROL_LEASE_TIMEOUT_NS,
    OperatorControlCoordinator,
    redact_sensitive,
)


def _gate(
    *,
    mode='autonomous',
    stationary=True,
    transition='idle',
    hw_inhibited=False,
    epoch='gate-uuid-1',
    gen=1,
):
    return {
        'ok': True,
        'profile': 'simulation',
        'mode': mode,
        'gateEpoch': epoch,
        'modeGeneration': gen,
        'transitionState': transition,
        'stationary': stationary,
        'linearVelocityMps': 0.0 if stationary else 0.1,
        'angularVelocityRadps': 0.0,
        'hardwareInhibited': hw_inhibited,
        'faultReason': 'hw fault' if hw_inhibited else None,
    }


def _mapping(*, phase='paused', can_resume=True):
    return {
        'ok': True,
        'sessionId': 's1',
        'mapId': 'm1',
        'sessionOrigin': 'created',
        'phase': phase,
        'canResume': can_resume,
        'mapRevision': 1,
        'poseValid': True,
        'pose': {'x': 0.0, 'y': 0.0, 'yaw': 0.0},
    }


def test_audit_logger_redacts_secrets_recursively():
    lines = []
    logger = AuditLogger(profile='physical', clock_ns=lambda: 42, sink=lines.append)
    logger.log(
        'startup',
        control_epoch=1,
        client_session_id='t1',
        details={'robot.psk': 'deadbeef', 'nested': {'api_token': 'abc', 'safe': 123}},
    )
    record = json.loads(lines[0])
    assert record['monotonicNs'] == 42
    assert record['details']['robot.psk'] == '[REDACTED]'
    assert record['details']['nested']['api_token'] == '[REDACTED]'
    assert record['details']['nested']['safe'] == 123
    assert redact_sensitive({'hmacKey': 'xyz'})['hmacKey'] == '[REDACTED]'


def test_control_lease_takeover_release_and_3s_stale_expiry():
    now = [1_000_000_000]
    coord = OperatorControlCoordinator(profile='simulation', clock_ns=lambda: now[0])

    # Tab 1 takes control immediately when idle
    o1 = coord.handle_command('tab-1', {'type': 'take_control', 'requestId': 'r1'}, _gate(), _mapping())
    assert o1.result['accepted'] is True
    assert o1.result['controlEpoch'] == 1
    assert coord.holder_session_id == 'tab-1'

    # Idempotent take_control by same tab keeps epoch
    o1_dup = coord.handle_command('tab-1', {'type': 'take_control', 'requestId': 'r1b'}, _gate(), _mapping())
    assert o1_dup.result['accepted'] is True
    assert o1_dup.result['controlEpoch'] == 1

    # Tab 2 takeover rejected while moving
    o2_mov = coord.handle_command(
        'tab-2', {'type': 'take_control', 'requestId': 'r2'}, _gate(stationary=False), _mapping()
    )
    assert o2_mov.result['accepted'] is False
    assert o2_mov.result['code'] == 'ROBOT_MOVING'

    # Tab 2 takeover succeeds when stationary and demotes Tab 1
    o2_ok = coord.handle_command(
        'tab-2', {'type': 'take_control', 'requestId': 'r3'}, _gate(stationary=True), _mapping()
    )
    assert o2_ok.result['accepted'] is True
    assert o2_ok.result['controlEpoch'] == 2
    assert o2_ok.demotions == (
        ('tab-1', {'type': 'control_demoted', 'previousEpoch': 1, 'newEpoch': 2, 'reason': 'taken_over'}),
    )

    # Wrong epoch release rejected; valid release dispatches stop
    bad_rel = coord.handle_command(
        'tab-1', {'type': 'release_control', 'requestId': 'r4', 'controlEpoch': 1}, _gate(), _mapping()
    )
    assert bad_rel.result['accepted'] is False and bad_rel.result['code'] == 'NOT_CONTROLLER'

    ok_rel = coord.handle_command(
        'tab-2', {'type': 'release_control', 'requestId': 'r5', 'controlEpoch': 2}, _gate(), _mapping()
    )
    assert ok_rel.result['accepted'] is True
    assert ok_rel.ipc_action == {'op': 'stop', 'reason': 'released'}
    assert coord.holder_session_id is None

    # Re-acquire and verify 3.0 s stale-tab expiry emits stop + control_demoted
    coord.handle_command('tab-3', {'type': 'take_control', 'requestId': 'r6'}, _gate(), _mapping())
    now[0] += 1_000_000_000
    hb = coord.handle_command(
        'tab-3', {'type': 'session_heartbeat', 'controlEpoch': coord.control_epoch}, _gate(), _mapping()
    )
    assert hb.result is None
    now[0] += CONTROL_LEASE_TIMEOUT_NS
    exp = coord.tick()
    assert exp.ipc_action == {'op': 'stop', 'reason': 'expired'}
    assert exp.demotions[0][0] == 'tab-3'
    assert exp.demotions[0][1]['reason'] == 'expired'
    assert coord.holder_session_id is None


def test_stop_resume_mapping_and_stationary_mode_switching_and_speed_preset():
    now = [2_000_000_000]
    coord = OperatorControlCoordinator(profile='physical', clock_ns=lambda: now[0])
    coord.handle_command('t1', {'type': 'take_control', 'requestId': 'r0'}, _gate(), _mapping())
    ep = coord.control_epoch

    # Stop mapping while running
    s1 = coord.handle_command(
        't1', {'type': 'stop_mapping', 'requestId': 'r1', 'controlEpoch': ep}, _gate(), _mapping(phase='running')
    )
    assert s1.ipc_action == {'op': 'pause'}

    # Switch to manual rejected while mapping running or saving or moving or hardware inhibited
    assert (
        coord.handle_command(
            't1',
            {'type': 'switch_mode', 'requestId': 'r2', 'controlEpoch': ep, 'targetMode': 'manual'},
            _gate(),
            _mapping(phase='running'),
        ).result['code']
        == 'MAPPING_RUNNING'
    )
    assert (
        coord.handle_command(
            't1',
            {'type': 'switch_mode', 'requestId': 'r3', 'controlEpoch': ep, 'targetMode': 'manual'},
            _gate(),
            _mapping(phase='saving'),
        ).result['code']
        == 'MAPPING_SAVING'
    )
    assert (
        coord.handle_command(
            't1',
            {'type': 'switch_mode', 'requestId': 'r4', 'controlEpoch': ep, 'targetMode': 'manual'},
            _gate(stationary=False),
            _mapping(phase='paused'),
        ).result['code']
        == 'ROBOT_MOVING'
    )
    assert (
        coord.handle_command(
            't1',
            {'type': 'switch_mode', 'requestId': 'r5', 'controlEpoch': ep, 'targetMode': 'manual'},
            _gate(hw_inhibited=True),
            _mapping(phase='paused'),
        ).result['code']
        == 'HARDWARE_INHIBITED'
    )

    # Resume mapping rejected when not resumable or in manual mode
    assert (
        coord.handle_command(
            't1',
            {'type': 'resume_mapping', 'requestId': 'r6', 'controlEpoch': ep},
            _gate(mode='manual'),
            _mapping(phase='paused', can_resume=True),
        ).result['code']
        == 'NOT_RESUMABLE'
    )
    assert (
        coord.handle_command(
            't1',
            {'type': 'resume_mapping', 'requestId': 'r7', 'controlEpoch': ep},
            _gate(mode='autonomous'),
            _mapping(phase='stopped', can_resume=False),
        ).result['code']
        == 'NOT_RESUMABLE'
    )
    assert coord.handle_command(
        't1',
        {'type': 'resume_mapping', 'requestId': 'r8', 'controlEpoch': ep},
        _gate(mode='autonomous'),
        _mapping(phase='paused', can_resume=True),
    ).ipc_action == {'op': 'resume'}

    # Switch to manual succeeds and resets speed preset to slow
    sw = coord.handle_command(
        't1',
        {'type': 'switch_mode', 'requestId': 'r9', 'controlEpoch': ep, 'targetMode': 'manual'},
        _gate(mode='autonomous', stationary=True),
        _mapping(phase='paused'),
    )
    assert sw.ipc_action == {'op': 'mode', 'targetMode': 'manual', 'requestId': 'r9'}
    fin = coord.finish_mode_switch('r9', 'manual', accepted=True)
    assert fin.result['accepted'] is True
    assert coord.speed_preset == 'slow'

    # Set speed preset to normal in manual mode
    sp = coord.handle_command(
        't1',
        {'type': 'set_speed_preset', 'requestId': 'r10', 'controlEpoch': ep, 'preset': 'normal'},
        _gate(mode='manual'),
        _mapping(phase='paused'),
    )
    assert sp.result['accepted'] is True
    assert coord.speed_preset == 'normal'


def test_manual_drive_clamping_dual_seq_deadman_cutoff_and_unconditional_stop():
    now = [5_000_000_000]
    coord = OperatorControlCoordinator(profile='physical', clock_ns=lambda: now[0])
    coord.handle_command('t1', {'type': 'take_control', 'requestId': 'a'}, _gate(mode='manual'), _mapping())
    ep1 = coord.control_epoch

    # Slow preset clamps (0.15, 0.0) -> (0.075, 0.0) without double-scaling
    d1 = coord.handle_command(
        't1',
        {'type': 'drive_hold', 'controlEpoch': ep1, 'seq': 1, 'linearMps': 0.15, 'angularRadps': 0.0},
        _gate(mode='manual', epoch='g1', gen=3),
        _mapping(),
    )
    assert d1.ipc_action['op'] == 'drive'
    assert d1.ipc_action['linearMps'] == pytest.approx(0.075)
    assert d1.ipc_action['leaseDurationMs'] == 180
    assert d1.ipc_action['seq'] == 1

    # Takeover blocked while drive lease active even if wheel feedback says stationary!
    tk_block = coord.handle_command(
        't2', {'type': 'take_control', 'requestId': 'b'}, _gate(mode='manual', stationary=True), _mapping()
    )
    assert tk_block.result['accepted'] is False and tk_block.result['code'] == 'ROBOT_MOVING'

    # Stale client seq rejected
    stale = coord.handle_command(
        't1',
        {'type': 'drive_hold', 'controlEpoch': ep1, 'seq': 1, 'linearMps': 0.05, 'angularRadps': 0.0},
        _gate(mode='manual', epoch='g1', gen=3),
        _mapping(),
    )
    assert stale.result['accepted'] is False and stale.result['code'] == 'INVALID_PAYLOAD'
    assert stale.result['requestId'] == ''

    # Unconditional drive_stop executes EVEN when hw_inhibited=True and seq <= last_client_seq
    stop1 = coord.handle_command(
        't1',
        {'type': 'drive_stop', 'controlEpoch': ep1, 'seq': 1, 'reason': 'stop_button'},
        _gate(mode='manual', hw_inhibited=True, epoch='g1', gen=3),
        _mapping(),
    )
    assert stop1.ipc_action == {'op': 'stop', 'reason': 'stop_button'}

    # Tab 2 takes over -> browser client seq resets to 1, but host ipc_drive_seq keeps advancing to 2!
    coord.handle_command(
        't2', {'type': 'take_control', 'requestId': 'c'}, _gate(mode='manual', stationary=True), _mapping()
    )
    ep2 = coord.control_epoch
    d2 = coord.handle_command(
        't2',
        {'type': 'drive_hold', 'controlEpoch': ep2, 'seq': 1, 'linearMps': 0.075, 'angularRadps': 0.0},
        _gate(mode='manual', epoch='g1', gen=3),
        _mapping(),
    )
    assert d2.ipc_action['op'] == 'drive'
    assert d2.ipc_action['seq'] == 2

    # Host physical deadman expires at 180 ms -> emits op=stop(lease_expired)
    now[0] += 180_000_000
    exp = coord.tick()
    assert exp.ipc_action == {'op': 'stop', 'reason': 'lease_expired'}

    # Controller disconnect issues immediate stop + releases lease
    disc = coord.on_client_disconnect('t2')
    assert disc.ipc_action == {'op': 'stop', 'reason': 'disconnect'}
    assert coord.holder_session_id is None
    assert coord.on_client_disconnect('viewer').ipc_action is None


def test_coordinator_error_and_edge_branches():
    with pytest.raises(ValueError, match='profile'):
        OperatorControlCoordinator(profile='bad')

    now = [1_000_000_000]
    coord = OperatorControlCoordinator(profile='simulation', clock_ns=lambda: now[0])
    assert coord.tick().ipc_action is None

    def run(sid, payload, gate=None, mapping=None):
        return coord.handle_command(
            sid, payload, _gate() if gate is None else gate, _mapping() if mapping is None else mapping
        )

    assert run('t1', 'not-a-dict').result['code'] == 'INVALID_PAYLOAD'
    assert run('t1', {'type': 'unknown', 'requestId': 'u1'}).result['code'] == 'INVALID_PAYLOAD'

    run('t1', {'type': 'take_control', 'requestId': 'r0'})
    ep = coord.control_epoch

    assert run('t1', {'type': 'session_heartbeat', 'controlEpoch': 99}).result['code'] == 'NOT_CONTROLLER'

    # set_speed_preset error branches
    assert (
        run('t2', {'type': 'set_speed_preset', 'requestId': 's0', 'controlEpoch': ep, 'preset': 'slow'}).result['code']
        == 'NOT_CONTROLLER'
    )
    assert (
        run('t1', {'type': 'set_speed_preset', 'requestId': 's1', 'controlEpoch': ep, 'preset': 'turbo'}).result['code']
        == 'INVALID_PAYLOAD'
    )
    assert (
        run(
            't1',
            {'type': 'set_speed_preset', 'requestId': 's2', 'controlEpoch': ep, 'preset': 'normal'},
            gate={'ok': False},
        ).result['code']
        == 'BACKEND_UNAVAILABLE'
    )
    assert (
        run(
            't1',
            {'type': 'set_speed_preset', 'requestId': 's3', 'controlEpoch': ep, 'preset': 'normal'},
            gate=_gate(mode='autonomous'),
        ).result['code']
        == 'INVALID_PAYLOAD'
    )

    # stop_mapping / resume_mapping error branches
    assert (
        run('t1', {'type': 'stop_mapping', 'requestId': 'm1', 'controlEpoch': ep}, mapping={'ok': False}).result['code']
        == 'BACKEND_UNAVAILABLE'
    )
    assert (
        run(
            't1', {'type': 'stop_mapping', 'requestId': 'm2', 'controlEpoch': ep}, mapping=_mapping(phase='faulted')
        ).result['code']
        == 'HARDWARE_INHIBITED'
    )
    assert (
        run('t1', {'type': 'resume_mapping', 'requestId': 'm3', 'controlEpoch': ep}, gate={'ok': False}).result['code']
        == 'BACKEND_UNAVAILABLE'
    )
    assert (
        run(
            't1', {'type': 'resume_mapping', 'requestId': 'm4', 'controlEpoch': ep}, mapping=_mapping(phase='saving')
        ).result['code']
        == 'MAPPING_SAVING'
    )

    # switch_mode error & idempotent branches
    assert (
        run('t1', {'type': 'switch_mode', 'requestId': 'w1', 'controlEpoch': ep, 'targetMode': 'fly'}).result['code']
        == 'INVALID_PAYLOAD'
    )
    assert (
        run(
            't1',
            {'type': 'switch_mode', 'requestId': 'w2', 'controlEpoch': ep, 'targetMode': 'manual'},
            gate={'ok': False},
        ).result['code']
        == 'BACKEND_UNAVAILABLE'
    )
    assert (
        run(
            't1',
            {'type': 'switch_mode', 'requestId': 'w3', 'controlEpoch': ep, 'targetMode': 'manual'},
            gate=_gate(mode='manual'),
        ).result['accepted']
        is True
    )
    assert (
        run(
            't1',
            {'type': 'switch_mode', 'requestId': 'w4', 'controlEpoch': ep, 'targetMode': 'autonomous'},
            gate=_gate(mode='manual', transition='faulted'),
        ).result['code']
        == 'HARDWARE_INHIBITED'
    )
    sw_ok = run('t1', {'type': 'switch_mode', 'requestId': 'w5', 'controlEpoch': ep, 'targetMode': 'manual'})
    assert sw_ok.ipc_action['op'] == 'mode' and coord.in_flight_mode_target == 'manual'
    assert (
        run('t1', {'type': 'switch_mode', 'requestId': 'w6', 'controlEpoch': ep, 'targetMode': 'autonomous'}).result[
            'code'
        ]
        == 'MAPPING_SAVING'
    )
    coord.finish_mode_switch('w5', 'manual', accepted=False, code='BACKEND_UNAVAILABLE')

    # drive_hold / drive_stop error paths
    assert (
        run(
            't1',
            {'type': 'drive_hold', 'controlEpoch': ep, 'seq': 1, 'linearMps': 0.1, 'angularRadps': 0.0},
            gate={'ok': False},
        ).result['code']
        == 'BACKEND_UNAVAILABLE'
    )
    assert (
        run(
            't1',
            {'type': 'drive_hold', 'controlEpoch': ep, 'seq': 1, 'linearMps': 0.1, 'angularRadps': 0.0},
            gate=_gate(mode='autonomous'),
        ).result['code']
        == 'HARDWARE_INHIBITED'
    )
    assert (
        run(
            't1',
            {'type': 'drive_stop', 'controlEpoch': ep, 'seq': 1, 'reason': 'bad_reason'},
            gate=_gate(mode='manual'),
        ).result['code']
        == 'INVALID_PAYLOAD'
    )
    assert redact_sensitive([{'secret_val': 'x'}]) == [{'secret_val': '[REDACTED]'}]


def test_lease_post_init_validation_and_drive_ipc_result():
    from amr_bringup.web_control.coordinator import ControlLease, ManualDriveLease

    with pytest.raises(ValueError):
        ControlLease('t1', -1, 0, 0, 0)
    with pytest.raises(ValueError):
        ManualDriveLease('t1', 1, -1, 0.0, 0.0, 'slow', 0, True)
    with pytest.raises(ValueError):
        ManualDriveLease('t1', 1, 1, 0.0, 0.0, 'turbo', 0, True)
    with pytest.raises(ValueError):
        ManualDriveLease('t1', 1, 1, float('nan'), 0.0, 'slow', 0, True)

    clock = [1_000_000_000]
    events = []
    coord = OperatorControlCoordinator(
        'physical', clock_ns=lambda: clock[0], audit=AuditLogger('physical', sink=events.append)
    )
    ep = coord.handle_command(
        't1', {'type': 'take_control', 'requestId': 'c1'}, _gate(mode='manual'), _mapping()
    ).result['controlEpoch']
    out = coord.handle_command(
        't1',
        {'type': 'drive_hold', 'controlEpoch': ep, 'seq': 1, 'linearMps': 0.05, 'angularRadps': 0.0},
        _gate(mode='manual'),
        _mapping(),
    )
    assert out.ipc_action['op'] == 'drive'
    # Physical waiting_for_permission is non-error and tracked on ManualDriveLease
    res_wait = coord.on_drive_ipc_result('t1', {'ok': True, 'accepted': True, 'reason': 'waiting_for_permission'})
    assert res_wait.result is None
    assert coord.drive_lease.active is True and coord.drive_lease.waiting_for_permission is True

    # Hardware inhibit rejection clears ManualDriveLease and emits command_result
    res_inh = coord.on_drive_ipc_result('t1', {'ok': True, 'accepted': False, 'reason': 'inhibited'})
    assert res_inh.result['accepted'] is False and res_inh.result['code'] == 'HARDWARE_INHIBITED'
    assert coord.drive_lease.active is False

    # Backend unavailable failure emits BACKEND_UNAVAILABLE
    res_down = coord.on_drive_ipc_result('t1', {'ok': False, 'unavailable': True})
    assert res_down.result['accepted'] is False and res_down.result['code'] == 'BACKEND_UNAVAILABLE'
    assert any('drive_ipc_rejected' in e for e in events)
