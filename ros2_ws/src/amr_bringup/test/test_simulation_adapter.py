from dataclasses import replace
from importlib.util import find_spec

import pytest


@pytest.fixture
def fixture():
    assert find_spec('amr_bringup.simulation_fixture'), 'U1 fixture is not installed'
    from amr_bringup.simulation_fixture import SimulationFixture

    return SimulationFixture()


def test_simulation_adapter_accepts_typed_streams(fixture):
    assert fixture.adapter.health()['lidar'].status == 'missing'
    samples = fixture.refresh()
    assert fixture.adapter.required_fresh()
    assert fixture.adapter.health()['lidar'].sample == samples[0]
    assert samples[0].payload.ranges == (1.0, None, 3.0)
    assert samples[1].payload.left_position == 0.0
    assert samples[2].payload.angular_velocity == (0.0, 0.0, 0.0)


def test_simulation_adapter_malformed_sample_does_not_refresh(fixture):
    accepted = fixture.refresh()[0]
    invalid = replace(fixture.observation('lidar'), frame_id='wrong_frame')
    assert not fixture.adapter.accept(invalid)
    health = fixture.adapter.health()['lidar']
    assert health.status == 'invalid'
    assert health.sample == accepted


def test_simulation_adapter_ignores_duplicate_and_older_feedback(fixture):
    accepted = fixture.refresh()[0]
    fixture.advance(0.1)
    delayed = replace(accepted, capture_ns=fixture.now_ns, sequence=0)
    assert not fixture.adapter.accept(delayed)
    assert not fixture.adapter.accept(accepted)
    assert fixture.adapter.health()['lidar'].sample == accepted
    fixture.advance(0.4)
    assert fixture.adapter.health()['lidar'].status == 'stale'


def test_simulation_adapter_reset_rejects_old_epoch(fixture):
    old = fixture.refresh()[0]
    fixture.reset()
    assert not fixture.adapter.required_fresh()
    assert not fixture.adapter.accept(old)
    fixture.refresh()
    assert fixture.adapter.required_fresh()


def test_simulation_adapter_uses_capture_age_through_pause(fixture):
    sample = fixture.observation('lidar', sampled_at_ns=12)
    fixture.advance(0.4)
    assert fixture.adapter.accept(sample)
    fixture.advance(0.099)
    assert fixture.adapter.health()['lidar'].status == 'fresh'
    fixture.advance(0.001)
    assert fixture.adapter.health()['lidar'].status == 'stale'


def test_simulation_adapter_rejects_at_expiry_and_unknown_capture(fixture):
    sample = fixture.observation('lidar')
    fixture.advance(0.5)
    assert not fixture.adapter.accept(sample)
    assert not fixture.adapter.accept(replace(sample, capture_ns=None))
    assert fixture.adapter.health()['lidar'].sample is None


def test_simulation_adapter_marks_nonfinite_payload_invalid(fixture):
    sample = fixture.observation('imu')
    invalid = replace(sample, payload=replace(
        sample.payload, angular_velocity=(0.0, float('inf'), 0.0)))
    assert not fixture.adapter.accept(invalid)
    assert fixture.adapter.health()['imu'].status == 'invalid'
