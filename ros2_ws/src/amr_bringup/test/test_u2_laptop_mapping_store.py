"""TDD unit tests for U2 durable file-backed map store (Step 5)."""

import json
from pathlib import Path
import subprocess
import sys

import pytest


def _grid(map_id: str, cells=(0, 0, 100, -1)):
    from amr_bringup.laptop_mapping_models import OccupancyGrid

    return OccupancyGrid(map_id, 'map', 2, 2, 0.05, (0.0, 0.0), tuple(cells))


def _resume(map_id: str, capture_id: str, extra=None):
    from amr_bringup.laptop_mapping_models import ResumeState

    payload = {'nodes': 3, 'capture': capture_id}
    if extra:
        payload.update(extra)
    return ResumeState(map_id, capture_id, 1, payload)


def test_map_store_name_isolation_and_duplicate_rejection(tmp_path):
    from amr_bringup.laptop_mapping_store import MapStore, MapStoreError

    with MapStore(tmp_path / 'maps') as store:
        office = store.create_map('Office')
        lab = store.create_map('Lab')
        assert office.mapId != lab.mapId
        assert office.currentVersionId is None

        with pytest.raises(MapStoreError):
            store.create_map('Office')

        assert store.select_map('Office').mapId == office.mapId
        with pytest.raises(MapStoreError):
            store.select_map('Unknown')


def test_map_store_checkpoint_terminal_ordering_and_stale_writer_rejection(tmp_path):
    from amr_bringup.laptop_mapping_store import MapStore, MapStoreError

    with MapStore(tmp_path / 'maps') as store:
        named = store.create_map('Floor1')
        v1 = store.commit_version(
            named.mapId,
            capture_id='cap-1',
            covered_through_ns=10_000_000_000,
            committed_at_ns=11_000_000_000,
            occupancy=_grid(named.mapId, (0, 0, 100, -1)),
            resume_state=_resume(named.mapId, 'cap-1'),
        )
        v2 = store.commit_version(
            named.mapId,
            capture_id='cap-2',
            covered_through_ns=30_000_000_000,
            committed_at_ns=31_000_000_000,
            occupancy=_grid(named.mapId, (0, 0, 0, 100)),
            resume_state=_resume(named.mapId, 'cap-2'),
            terminal=True,
        )
        assert store.select_map('Floor1').currentVersionId == v2.versionId

        with pytest.raises(MapStoreError):
            store.commit_version(
                named.mapId,
                capture_id='cap-stale',
                covered_through_ns=20_000_000_000,
                committed_at_ns=32_000_000_000,
                occupancy=_grid(named.mapId),
                resume_state=_resume(named.mapId, 'cap-stale'),
            )

        loaded = store.load_current(named.mapId)
        assert loaded.versionId == v2.versionId
        assert loaded.coveredThrough == 30_000_000_000
        assert store.load_version(named.mapId, v1.versionId).versionId == v1.versionId


def test_map_store_exclusive_cross_process_owner_lock(tmp_path):
    from amr_bringup.laptop_mapping_store import MapStore

    root = tmp_path / 'maps'
    with MapStore(root) as store:
        store.create_map('LockedMap')
        script = (
            'import sys\n'
            'from amr_bringup.laptop_mapping_store import MapStore, MapStoreLockError\n'
            'try:\n'
            '    MapStore(sys.argv[1])\n'
            'except MapStoreLockError:\n'
            '    sys.exit(0)\n'
            'sys.exit(2)\n'
        )
        proc = subprocess.run(
            [sys.executable, '-c', script, str(root)],
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr

    # After release, another owner can open and read the map cleanly.
    with MapStore(root) as reopened:
        assert reopened.select_map('LockedMap').displayName == 'LockedMap'


def test_map_store_aborted_publication_unflushed_writes_and_malformed_pairs(tmp_path):
    from amr_bringup.laptop_mapping_store import MapStore, MapStoreError

    root = tmp_path / 'maps'
    with MapStore(root) as store:
        named = store.create_map('Warehouse')
        v1 = store.commit_version(
            named.mapId,
            capture_id='cap-1',
            covered_through_ns=10_000_000_000,
            committed_at_ns=12_000_000_000,
            occupancy=_grid(named.mapId, (0, 0, 100, -1)),
            resume_state=_resume(named.mapId, 'cap-1'),
        )

        # Reject mismatched map pair before touching committed generation.
        with pytest.raises(MapStoreError):
            store.commit_version(
                named.mapId,
                capture_id='cap-bad',
                covered_through_ns=20_000_000_000,
                committed_at_ns=21_000_000_000,
                occupancy=_grid('other-map'),
                resume_state=_resume(named.mapId, 'cap-bad'),
            )

        # Inject fault during publication boundary: prior generation stays intact.
        with pytest.raises(MapStoreError):
            store.commit_version(
                named.mapId,
                capture_id='cap-2',
                covered_through_ns=25_000_000_000,
                committed_at_ns=26_000_000_000,
                occupancy=_grid(named.mapId, (0, 0, 0, 0)),
                resume_state=_resume(named.mapId, 'cap-2'),
                fail_at='publish',
            )
        assert store.load_current(named.mapId).versionId == v1.versionId

        # Leave an uncommitted staging directory (simulates unflushed write loss on crash).
        stale_stage = Path(root) / 'maps' / named.mapId / 'staging' / 'aborted-ver'
        stale_stage.mkdir(parents=True, exist_ok=True)
        (stale_stage / 'occupancy.json').write_text('{corrupt', encoding='utf-8')

    with MapStore(root) as restarted:
        recovered = restarted.load_current(named.mapId)
        assert recovered.versionId == v1.versionId
        assert recovered.coveredThrough == 10_000_000_000
        assert not (Path(root) / 'maps' / named.mapId / 'staging' / 'aborted-ver').exists()

        # Corrupt current version file and verify load_current fails while older version can be listed.
        ver_file = Path(root) / 'maps' / named.mapId / 'versions' / v1.versionId / 'resume_state.json'
        ver_file.write_text(json.dumps({'corrupt': True}), encoding='utf-8')
        with pytest.raises(MapStoreError):
            restarted.load_current(named.mapId)


def test_map_store_checkpoint_budget_cutoff_and_stopped_retry(tmp_path):
    from amr_bringup.laptop_mapping_store import (
        CAPTURE_CADENCE_NS,
        PROGRESS_ADMISSION_CUTOFF_NS,
        PROGRESS_LOSS_BOUND_NS,
        CheckpointBudgetTracker,
        MapStore,
    )

    assert CAPTURE_CADENCE_NS == 20_000_000_000
    assert PROGRESS_ADMISSION_CUTOFF_NS == 45_000_000_000
    assert PROGRESS_LOSS_BOUND_NS == 60_000_000_000

    tracker = CheckpointBudgetTracker(baseline_watermark_ns=10_000_000_000)
    assert tracker.can_admit_progress(54_000_000_000)
    assert tracker.should_schedule_capture(30_000_000_000)
    assert not tracker.can_admit_progress(55_000_000_000)

    with MapStore(tmp_path / 'maps') as store:
        named = store.create_map('RetryMap')
        with pytest.raises(Exception):
            store.commit_version(
                named.mapId,
                capture_id='cap-retry',
                covered_through_ns=50_000_000_000,
                committed_at_ns=51_000_000_000,
                occupancy=_grid(named.mapId),
                resume_state=_resume(named.mapId, 'cap-retry'),
                fail_at='flush',
            )
        # Stopped retry succeeds using the same capture payload and clears lag.
        committed = store.commit_version(
            named.mapId,
            capture_id='cap-retry',
            covered_through_ns=50_000_000_000,
            committed_at_ns=52_000_000_000,
            occupancy=_grid(named.mapId),
            resume_state=_resume(named.mapId, 'cap-retry'),
            terminal=True,
        )
        tracker.record_durable_commit(committed.coveredThrough)
        assert tracker.can_admit_progress(90_000_000_000)

        # Stage failure, empty map load, unknown version, and list_maps.
        empty = store.create_map('EmptyMap')
        assert len(store.list_maps()) == 2
        with pytest.raises(Exception):
            store.load_current(empty.mapId)
        with pytest.raises(Exception):
            store.load_version(empty.mapId, 'missing-ver')
        with pytest.raises(Exception):
            store.commit_version(
                empty.mapId,
                capture_id='cap-stage-fail',
                covered_through_ns=10,
                committed_at_ns=11,
                occupancy=_grid(empty.mapId),
                resume_state=_resume(empty.mapId, 'cap-stage-fail'),
                fail_at='stage',
            )
