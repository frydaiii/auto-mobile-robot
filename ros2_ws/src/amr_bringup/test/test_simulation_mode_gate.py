from dataclasses import replace

import pytest


@pytest.fixture
def unit():
    from amr_bringup.simulation_fixture import SimulationFixture
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    fixture = SimulationFixture()
    fixture.refresh()
    gate = SimulationModeGate(fixture.adapter, clock=lambda: fixture.now_ns, epoch='gate-1')
    return fixture, gate


def move(fixture, gate, sequence=1):
    from amr_bringup.simulation_mode_gate import ModeDriveAdmission

    return ModeDriveAdmission(gate.epoch, gate.generation, gate.mode, sequence, fixture.now_ns + 300_000_000, 0.1, 0.0)


def switch(fixture, gate, mode):
    assert gate.request_mode(mode)
    assert gate.output() == (0.0, 0.0)
    fixture.advance(0.01)
    report = fixture.refresh()[1]
    assert gate.confirm_stationary(report)


def resume(fixture, gate, identifier='test-resume'):
    from amr_bringup.simulation_mode_gate import ResumeRequest

    fault = gate.snapshot().fault
    assert gate.acknowledge(gate.epoch, fault.fault_id)
    request = ResumeRequest(
        identifier,
        'session',
        gate.epoch,
        gate.generation,
        fault.fault_id,
        fault.revision,
        'authorization',
        True,
        fixture.now_ns + 2_000_000_000,
    )
    return request, gate.resume(request)


def test_simulation_mode_gate_admits_only_selected_scoped_source(unit):
    fixture, gate = unit
    command = move(fixture, gate)
    assert not gate.admit(command, 'autonomous')
    assert gate.admit(command, 'manual')
    assert gate.output() == (0.1, 0.0)
    assert not gate.admit(command, 'manual')
    assert not gate.admit(replace(command, sequence=2, linear=float('nan')), 'manual')


def test_simulation_mode_gate_rejects_delayed_previous_generation(unit):
    fixture, gate = unit
    delayed = move(fixture, gate)
    switch(fixture, gate, 'autonomous')
    switch(fixture, gate, 'manual')
    assert not gate.admit(delayed, 'manual')
    assert gate.output() == (0.0, 0.0)
    assert gate.admit(move(fixture, gate), 'manual')


def test_simulation_mode_gate_stationary_confirmation_deadline(unit):
    fixture, gate = unit
    old = fixture.adapter.health()['wheel_feedback'].sample
    assert gate.request_mode('autonomous')
    assert not gate.request_mode('manual')
    assert not gate.confirm_stationary(old)
    fixture.advance(2.0)
    assert not gate.confirm_stationary(fixture.refresh()[1])
    assert gate.snapshot().state == 'switch_failed'
    assert gate.mode == 'manual'
    switch(fixture, gate, 'autonomous')
    assert gate.mode == 'autonomous'


def test_simulation_mode_gate_control_expiry_latches_until_explicit_resume(unit):
    fixture, gate = unit
    switch(fixture, gate, 'autonomous')
    first, disposition = resume(fixture, gate)
    assert disposition == 'accepted'
    command = replace(move(fixture, gate), session_id='session', authorization_id='authorization')
    assert gate.admit(command, 'autonomous')
    fixture.advance(0.3)
    assert gate.output() == (0.0, 0.0)
    assert gate.snapshot().fault.cause == 'unexpected control loss'
    fixture.refresh()
    assert not gate.admit(replace(command, sequence=2, valid_until_ns=fixture.now_ns + 1), 'autonomous')
    assert gate.resume(first) == 'stale'
    assert gate.snapshot().fault is not None


def test_simulation_mode_gate_intentional_stop_does_not_latch_fault(unit):
    fixture, gate = unit
    switch(fixture, gate, 'autonomous')
    assert resume(fixture, gate)[1] == 'accepted'
    assert gate.admit(
        replace(move(fixture, gate), session_id='session', authorization_id='authorization'), 'autonomous'
    )
    gate.stop()
    fixture.advance(0.3)
    fixture.refresh()
    assert gate.output() == (0.0, 0.0)
    assert gate.snapshot().fault is None


def test_simulation_mode_gate_rejects_same_id_changed_fault_on_resume(unit):
    from amr_bringup.simulation_mode_gate import ResumeRequest

    fixture, gate = unit
    switch(fixture, gate, 'autonomous')
    fault = gate.snapshot().fault
    stale = ResumeRequest(
        'delayed',
        'session',
        gate.epoch,
        gate.generation,
        fault.fault_id,
        fault.revision,
        'permission',
        True,
        fixture.now_ns + 2_000_000_000,
    )
    assert not gate.acknowledge('earlier-epoch', fault.fault_id)
    fixture.advance(0.5)
    assert gate.output() == (0.0, 0.0)
    changed = gate.snapshot().fault
    assert changed.fault_id == fault.fault_id
    assert changed.revision > fault.revision
    assert gate.snapshot().pending == fault
    fixture.refresh()
    assert gate.acknowledge(gate.epoch, fault.fault_id)
    assert gate.resume(replace(stale, mode_generation=gate.generation)) == 'stale'
    assert gate.output() == (0.0, 0.0)


def test_simulation_mode_gate_restart_rejects_old_epoch(unit):
    from amr_bringup.simulation_mode_gate import SimulationModeGate

    fixture, gate = unit
    delayed = move(fixture, gate)
    replacement = SimulationModeGate(fixture.adapter, clock=lambda: fixture.now_ns, epoch='new')
    assert replacement.output() == (0.0, 0.0)
    assert not replacement.admit(delayed, 'manual')
    assert replacement.snapshot().fault.cause == 'gate restart'


def test_simulation_mode_gate_renewal_and_new_session_cannot_bypass_faults(unit):
    from amr_bringup.simulation_mode_gate import MotionAuthorization

    fixture, gate = unit
    switch(fixture, gate, 'autonomous')
    first = MotionAuthorization('session', 'permit', gate.epoch, gate.generation, True, fixture.now_ns + 100_000_000)
    assert not gate.authorize(first)
    assert resume(fixture, gate)[1] == 'accepted'
    gate.revoke()
    assert not gate.authorize(first)
    first = replace(first, mode_generation=gate.generation)
    assert not gate.authorize(replace(first, localization_valid=False))
    assert gate.authorize(first)
    command = replace(move(fixture, gate), session_id='session', authorization_id='permit')
    assert gate.admit(command, 'autonomous')
    renewed = replace(first, valid_until_ns=fixture.now_ns + 200_000_000)
    assert gate.authorize(renewed)
    assert gate.output() == (0.1, 0.0)
    following = replace(renewed, session_id='following', authorization_id='next')
    assert not gate.authorize(following)
    gate.revoke()
    assert not gate.authorize(renewed)
    assert not gate.admit(replace(command, sequence=2), 'autonomous')
    following = replace(following, mode_generation=gate.generation)
    assert gate.authorize(following)
    assert gate.output() == (0.0, 0.0)
    assert not gate.admit(replace(command, sequence=2), 'autonomous')
    next_drive = replace(move(fixture, gate), session_id='following', authorization_id='next')
    assert gate.admit(next_drive, 'autonomous')


def test_simulation_mode_gate_revoke_retires_manual_drive_generation(unit):
    fixture, gate = unit
    original = move(fixture, gate)
    assert gate.admit(original, 'manual')
    delayed = replace(original, sequence=2)
    gate.revoke()
    assert not gate.admit(delayed, 'manual')
    assert gate.output() == (0.0, 0.0)
    assert gate.admit(move(fixture, gate), 'manual')


def test_simulation_mode_gate_unexpected_authorization_expiry_latches_before_replacement(unit):
    from amr_bringup.simulation_mode_gate import MotionAuthorization

    fixture, gate = unit
    switch(fixture, gate, 'autonomous')
    assert resume(fixture, gate)[1] == 'accepted'
    gate.revoke()
    short_auth = MotionAuthorization(
        'session',
        'short-auth',
        gate.epoch,
        gate.generation,
        True,
        fixture.now_ns + 100_000_000,
    )
    assert gate.authorize(short_auth)
    # Drive command remains valid beyond the authorization deadline.
    command = replace(
        move(fixture, gate),
        valid_until_ns=fixture.now_ns + 400_000_000,
        session_id='session',
        authorization_id='short-auth',
    )
    assert gate.admit(command, 'autonomous')
    fixture.advance(0.12)
    fixture.refresh()
    assert gate.output() == (0.0, 0.0)
    snap = gate.snapshot()
    assert snap.state == 'inhibited'
    assert snap.fault is not None
    assert 'authorization' in snap.fault.cause
    # Replacement authorization must be rejected until explicit resume.
    replacement = MotionAuthorization(
        'session',
        'new-auth',
        gate.epoch,
        gate.generation,
        True,
        fixture.now_ns + 1_000_000_000,
    )
    assert not gate.authorize(replacement)
