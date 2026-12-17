"""TDD tests for U2 LiveMapTelemetryProjector and RLE occupancy encoding."""

import base64
import struct
import time
import zlib

import pytest

from amr_bringup.web_control.projector import (
    LiveMapTelemetryProjector,
    classify_map,
    encode_rle_occupancy,
)


def _zlib_b64(values: bytes) -> str:
    return base64.b64encode(zlib.compress(values, level=1)).decode('ascii')


def _decode_rle(rle_b64: str) -> bytes:
    raw = base64.b64decode(rle_b64)
    assert len(raw) % 3 == 0
    out = bytearray()
    for i in range(0, len(raw), 3):
        count, val = struct.unpack_from('<HB', raw, i)
        assert count >= 1
        out.extend(bytes([val]) * count)
    return bytes(out)


def test_classify_map_is_total_and_ordered():
    assert classify_map(False, 'm1', 'created', 'running') == 'none'
    assert classify_map(True, 'none', 'created', 'running') == 'none'
    assert classify_map(True, '', 'selected', 'paused') == 'none'
    assert classify_map(True, 'm1', 'created', 'paused') == 'discovering'
    assert classify_map(True, 'm1', 'selected', 'running') == 'discovering'
    assert classify_map(True, 'm1', 'selected', 'recovering') == 'discovering'
    for phase in ('ready', 'paused', 'stopped', 'saving', 'faulted'):
        assert classify_map(True, 'm1', 'selected', phase) == 'known'
    assert classify_map(True, 'm1', 'none', 'paused') == 'none'
    assert classify_map(True, 'm1', 'selected', 'none') == 'none'


def test_encode_rle_splits_runs_over_65535_and_meets_400x400_latency_budget():
    big_run = bytes([0]) * 70000 + bytes([100]) * 5 + bytes([255]) * 3
    rle = encode_rle_occupancy(big_run)
    raw = base64.b64decode(rle)
    first_count, first_val = struct.unpack_from('<HB', raw, 0)
    second_count, second_val = struct.unpack_from('<HB', raw, 3)
    assert first_count == 65535 and first_val == 0
    assert second_count == 4465 and second_val == 0
    assert _decode_rle(rle) == big_run

    with pytest.raises(ValueError, match='occupancy'):
        encode_rle_occupancy(bytes([50]))

    # 400x400 grid benchmark <= 25 ms (NFR2.2)
    grid = bytes([255] * 80000 + [0] * 60000 + [100] * 20000)
    t0 = time.perf_counter()
    encoded = encode_rle_occupancy(grid)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms <= 25.0, f'400x400 RLE took {elapsed_ms:.2f} ms'
    assert _decode_rle(encoded) == grid


def test_projector_map_updates_corrupt_retention_and_none_reset():
    now = [5_000_000_000]
    proj = LiveMapTelemetryProjector(profile='simulation', clock_ns=lambda: now[0])

    cells = bytes([0, 0, 100, 255])
    changed, snap = proj.update_map_snapshot(
        {
            'ok': True,
            'hasMap': True,
            'mapRevision': 3,
            'mapId': 'lab',
            'frameId': 'map',
            'width': 2,
            'height': 2,
            'resolution': 0.05,
            'origin': {'x': -1.0, 'y': -2.0, 'yaw': 0.5},
            'encoding': 'zlib-i8-base64',
            'occupancyZlibBase64': _zlib_b64(cells),
        },
        map_classification='known',
    )
    assert changed is True
    assert snap is not None
    assert snap.map_revision == 3
    wire = snap.to_wire('known')
    assert wire['encoding'] == 'rle-u16le-i8-base64'
    assert _decode_rle(wire['occupancyRleBase64']) == cells

    # Unchanged revision does not re-encode
    changed_u, snap_u = proj.update_map_snapshot(
        {'ok': True, 'hasMap': True, 'unchanged': True, 'mapRevision': 3},
        'known',
    )
    assert changed_u is False
    assert snap_u is snap

    # Corrupt map payload is dropped and retains last valid MapViewSnapshot
    changed_bad, snap_bad = proj.update_map_snapshot(
        {
            'ok': True,
            'hasMap': True,
            'mapRevision': 4,
            'mapId': 'lab',
            'frameId': 'map',
            'width': 2,
            'height': 2,
            'resolution': 0.05,
            'origin': {'x': float('nan'), 'y': 0.0, 'yaw': 0.0},
            'encoding': 'zlib-i8-base64',
            'occupancyZlibBase64': _zlib_b64(cells),
        },
        map_classification='known',
    )
    assert changed_bad is False
    assert snap_bad is snap

    # hasMap=False clears cache cleanly
    changed_none, snap_none = proj.update_map_snapshot({'ok': True, 'hasMap': False, 'mapRevision': 0}, 'none')
    assert changed_none is True
    assert snap_none is None


def test_projector_status_ages_pose_validity_inhibit_precedence_and_ownership():
    now = [10_000_000_000]
    proj = LiveMapTelemetryProjector(profile='physical', clock_ns=lambda: now[0])

    mapping_ok = {
        'ok': True,
        'sessionId': 's1',
        'mapId': 'm1',
        'sessionOrigin': 'created',
        'phase': 'running',
        'canResume': False,
        'mapRevision': 2,
        'mapMonotonicNs': 9_500_000_000,
        'pose': {'x': 1.5, 'y': -0.5, 'yaw': 0.25},
        'poseValid': True,
        'poseMonotonicNs': 9_800_000_000,
        'faultReason': None,
    }
    gate_ok = {
        'ok': True,
        'profile': 'physical',
        'mode': 'autonomous',
        'gateEpoch': 'uuid-1',
        'modeGeneration': 1,
        'transitionState': 'idle',
        'stationary': False,
        'linearVelocityMps': 0.1,
        'angularVelocityRadps': 0.0,
        'hardwareInhibited': False,
        'faultReason': None,
    }

    s_ctrl = proj.build_status_snapshot(
        mapping_status=mapping_ok,
        gate_state=gate_ok,
        holder_session_id='tab-1',
        control_epoch=4,
        speed_preset='slow',
        for_session_id='tab-1',
    )
    assert s_ctrl['ownershipState'] == 'controlling'
    assert s_ctrl['mapClassification'] == 'discovering'
    assert s_ctrl['poseAgeMs'] == 200
    assert s_ctrl['mapAgeMs'] == 500
    assert s_ctrl['activeInhibitCode'] == 'MAPPING_RUNNING'
    assert s_ctrl['driveInhibited'] is False

    # HTTP snapshot NEVER claims ownershipState == 'controlling'
    s_http = proj.build_status_snapshot(
        mapping_status=mapping_ok,
        gate_state=gate_ok,
        holder_session_id='tab-1',
        control_epoch=4,
        speed_preset='slow',
        for_session_id='tab-1',
        is_http_snapshot=True,
    )
    assert s_http['ownershipState'] == 'controlled_elsewhere'

    # Non-finite pose normalizes poseValid=False, pose=None, poseAgeMs=None
    bad_pose = dict(mapping_ok, pose={'x': float('nan'), 'y': 0.0, 'yaw': 0.0}, poseValid=True)
    hw_inhibit = dict(gate_ok, hardwareInhibited=True, faultReason='stale wheel feedback')
    s_inh = proj.build_status_snapshot(
        mapping_status=bad_pose,
        gate_state=hw_inhibit,
        holder_session_id=None,
        control_epoch=0,
        speed_preset='slow',
        for_session_id='tab-2',
    )
    assert s_inh['pose'] is None
    assert s_inh['poseValid'] is False
    assert s_inh['poseAgeMs'] is None
    assert s_inh['driveInhibited'] is True
    assert s_inh['activeInhibitCode'] == 'HARDWARE_INHIBITED'
    assert s_inh['ownershipState'] == 'no_controller'

    # Backend unavailable takes highest inhibit precedence
    s_down = proj.build_status_snapshot(
        mapping_status={'ok': False},
        gate_state={'ok': False},
        holder_session_id=None,
        control_epoch=0,
        speed_preset='slow',
    )
    assert s_down['activeInhibitCode'] == 'BACKEND_UNAVAILABLE'
    assert s_down['driveInhibited'] is True
    assert s_down['mapClassification'] == 'none'
    assert s_down['mapAgeMs'] is None


def test_empty_map_wire_and_personalize_helpers():
    from amr_bringup.web_control.projector import (
        classify_mapping_status,
        empty_map_wire,
        personalize_status_snapshot,
    )

    cleared = empty_map_wire(-3)
    assert cleared['mapRevision'] == 0 and cleared['mapClassification'] == 'none'
    assert cleared['occupancyRleBase64'] == ''

    assert classify_mapping_status({'ok': False}) == 'none'
    assert classify_mapping_status({'ok': True, 'mapId': 'm1', 'sessionOrigin': 'created', 'phase': 'running'}) == (
        'discovering'
    )
    assert classify_mapping_status({'ok': True, 'mapId': 'm1', 'sessionOrigin': 'selected', 'phase': 'paused'}) == (
        'known'
    )
    assert classify_mapping_status({'ok': True, 'mapId': 'm1', 'sessionOrigin': 'selected', 'phase': 'bad'}) == 'none'

    base = {'ownershipState': 'no_controller', 'snapshotSeq': 7}
    assert personalize_status_snapshot(base, holder_session_id=None) is base
    ctrl = personalize_status_snapshot(base, holder_session_id='t1', for_session_id='t1')
    assert ctrl['ownershipState'] == 'controlling' and ctrl['snapshotSeq'] == 7
    viewer = personalize_status_snapshot(base, holder_session_id='t1', for_session_id='t2')
    assert viewer['ownershipState'] == 'controlled_elsewhere'
    http = personalize_status_snapshot(base, holder_session_id='t1', for_session_id='t1', is_http_snapshot=True)
    assert http['ownershipState'] == 'controlled_elsewhere'
