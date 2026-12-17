"""Durable file-backed named-map store and checkpoint budget tracker for U2."""

from fcntl import LOCK_EX, LOCK_NB, flock
import hashlib
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

from .laptop_mapping_models import MapVersion, NamedMap, OccupancyGrid, ResumeState


CAPTURE_CADENCE_NS = 20_000_000_000
PUBLICATION_TARGET_NS = 20_000_000_000
PROGRESS_ADMISSION_CUTOFF_NS = 45_000_000_000
PROGRESS_LOSS_BOUND_NS = 60_000_000_000
DEFAULT_MIN_FREE_BYTES = 4096


class MapStoreError(RuntimeError):
    """Raised on validation, isolation, durability, or load failures."""


class MapStoreLockError(MapStoreError):
    """Raised when another process already owns the canonical store root."""


def _fsync_dir(directory: Path) -> None:
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + f'.{uuid4().hex}.tmp')
    encoded = json.dumps(data, sort_keys=True, allow_nan=False).encode('utf-8')
    fd = os.open(tmp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(encoded)
        written = 0
        while written < len(view):
            written += os.write(fd, view[written:])
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    _fsync_dir(path.parent)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class CheckpointBudgetTracker:
    """Tracks durable capture watermarks against the 45s admission cutoff and 60s loss bound."""

    def __init__(
        self,
        baseline_watermark_ns: int,
        capture_cadence_ns: int = CAPTURE_CADENCE_NS,
        admission_cutoff_ns: int = PROGRESS_ADMISSION_CUTOFF_NS,
        loss_bound_ns: int = PROGRESS_LOSS_BOUND_NS,
    ):
        self.last_durable_watermark_ns = baseline_watermark_ns
        self.capture_cadence_ns = capture_cadence_ns
        self.admission_cutoff_ns = admission_cutoff_ns
        self.loss_bound_ns = loss_bound_ns

    def lag_ns(self, progress_ns: int) -> int:
        return max(0, progress_ns - self.last_durable_watermark_ns)

    def should_schedule_capture(self, progress_ns: int) -> bool:
        return self.lag_ns(progress_ns) >= self.capture_cadence_ns

    def can_admit_progress(self, progress_ns: int) -> bool:
        return self.lag_ns(progress_ns) < self.admission_cutoff_ns

    def record_durable_commit(self, covered_through_ns: int) -> None:
        if covered_through_ns > self.last_durable_watermark_ns:
            self.last_durable_watermark_ns = covered_through_ns


class MapStore:
    """Crash-consistent file-backed named-map store with exclusive lifetime owner lock."""

    def __init__(self, root: str | Path, min_free_bytes: int = DEFAULT_MIN_FREE_BYTES):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)
        self._min_free_bytes = min_free_bytes
        self._maps_dir = self.root / 'maps'
        self._maps_dir.mkdir(exist_ok=True)
        self._catalogue_path = self.root / 'catalogue.json'
        self._lock_path = self.root / '.owner.lock'
        self._lock_fd: int | None = os.open(
            self._lock_path,
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
        )
        try:
            flock(self._lock_fd, LOCK_EX | LOCK_NB)
        except OSError as exc:
            os.close(self._lock_fd)
            self._lock_fd = None
            raise MapStoreLockError(f'map store already owned by another process: {self.root}') from exc

        self._catalogue: dict[str, dict] = {}
        self._load_catalogue()
        self._cleanup_staging()

    def __enter__(self) -> 'MapStore':
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def close(self) -> None:
        if self._lock_fd is not None:
            os.close(self._lock_fd)
            self._lock_fd = None

    def _load_catalogue(self) -> None:
        if not self._catalogue_path.exists():
            _atomic_write_json(self._catalogue_path, {'maps': {}})
            self._catalogue = {}
            return
        raw = json.loads(self._catalogue_path.read_text(encoding='utf-8'))
        self._catalogue = dict(raw.get('maps', {}))

    def _save_catalogue(self) -> None:
        _atomic_write_json(self._catalogue_path, {'maps': self._catalogue})

    def _cleanup_staging(self) -> None:
        for entry in self._maps_dir.iterdir():
            staging = entry / 'staging'
            if staging.is_dir():
                for child in staging.iterdir():
                    if child.is_dir():
                        shutil.rmtree(child)
                    else:
                        child.unlink(missing_ok=True)

    def _map_dir(self, map_id: str) -> Path:
        if map_id not in self._catalogue:
            raise MapStoreError(f'unknown mapId: {map_id}')
        return self._maps_dir / map_id

    def create_map(self, display_name: str) -> NamedMap:
        cleaned = display_name.strip() if isinstance(display_name, str) else ''
        if not cleaned:
            raise MapStoreError('displayName must be non-empty')
        if any(item['displayName'] == cleaned for item in self._catalogue.values()):
            raise MapStoreError(f'map already exists: {cleaned}')
        map_id = f'map-{uuid4().hex[:12]}'
        map_dir = self._maps_dir / map_id
        (map_dir / 'versions').mkdir(parents=True, exist_ok=True)
        (map_dir / 'staging').mkdir(parents=True, exist_ok=True)
        self._catalogue[map_id] = {
            'mapId': map_id,
            'displayName': cleaned,
            'currentVersionId': None,
            'lastCoveredThrough': -1,
        }
        self._save_catalogue()
        return NamedMap(mapId=map_id, displayName=cleaned, currentVersionId=None)

    def select_map(self, selector: str) -> NamedMap:
        cleaned = selector.strip() if isinstance(selector, str) else ''
        for item in self._catalogue.values():
            if item['displayName'] == cleaned or item['mapId'] == cleaned:
                return NamedMap(
                    mapId=item['mapId'],
                    displayName=item['displayName'],
                    currentVersionId=item['currentVersionId'],
                )
        raise MapStoreError(f'unknown map: {selector}')

    def list_maps(self) -> tuple[NamedMap, ...]:
        return tuple(
            NamedMap(
                mapId=item['mapId'],
                displayName=item['displayName'],
                currentVersionId=item['currentVersionId'],
            )
            for item in self._catalogue.values()
        )

    def commit_version(
        self,
        map_id: str,
        *,
        capture_id: str,
        covered_through_ns: int,
        committed_at_ns: int,
        occupancy: OccupancyGrid,
        resume_state: ResumeState,
        terminal: bool = False,
        fail_at: str | None = None,
    ) -> MapVersion:
        map_dir = self._map_dir(map_id)
        if shutil.disk_usage(self.root).free < self._min_free_bytes:
            raise MapStoreError('insufficient free disk space for staged map publication')
        entry = self._catalogue[map_id]
        if covered_through_ns < entry['lastCoveredThrough']:
            raise MapStoreError('stale writer: coveredThrough precedes committed watermark')
        if resume_state.capture_id != capture_id:
            raise MapStoreError('capture_id mismatch between commit request and resume_state')
        try:
            version_id = f'ver-{uuid4().hex[:12]}'
            version = MapVersion(
                versionId=version_id,
                mapId=map_id,
                committedAt=committed_at_ns,
                coveredThrough=covered_through_ns,
                occupancySnapshot=occupancy,
                resumeState=resume_state,
            )
        except ValueError as exc:
            raise MapStoreError(str(exc)) from exc

        staged_dir = map_dir / 'staging' / version_id
        staged_dir.mkdir(parents=True, exist_ok=True)
        try:
            if fail_at == 'stage':
                raise MapStoreError('injected stage failure')

            occ_dict = {
                'map_id': occupancy.map_id,
                'frame_id': occupancy.frame_id,
                'width': occupancy.width,
                'height': occupancy.height,
                'resolution': occupancy.resolution,
                'origin': list(occupancy.origin),
                'cells': list(occupancy.cells),
            }
            res_dict = {
                'map_id': resume_state.map_id,
                'capture_id': resume_state.capture_id,
                'format_version': resume_state.format_version,
                'payload': resume_state.payload,
            }
            occ_bytes = json.dumps(occ_dict, sort_keys=True, allow_nan=False).encode('utf-8')
            res_bytes = json.dumps(res_dict, sort_keys=True, allow_nan=False).encode('utf-8')
            meta_dict = {
                'versionId': version_id,
                'mapId': map_id,
                'captureId': capture_id,
                'committedAt': committed_at_ns,
                'coveredThrough': covered_through_ns,
                'terminal': terminal,
                'occupancySha256': _sha256_bytes(occ_bytes),
                'resumeSha256': _sha256_bytes(res_bytes),
            }

            _atomic_write_json(staged_dir / 'occupancy.json', occ_dict)
            _atomic_write_json(staged_dir / 'resume_state.json', res_dict)
            _atomic_write_json(staged_dir / 'metadata.json', meta_dict)

            if fail_at == 'flush':
                raise MapStoreError('injected flush failure')

            _fsync_dir(staged_dir)
            final_dir = map_dir / 'versions' / version_id
            os.replace(staged_dir, final_dir)
            _fsync_dir(map_dir / 'versions')

            if fail_at == 'publish':
                raise MapStoreError('injected publish failure')

            # Single atomic durable pointer publication via catalogue.json.
            entry['currentVersionId'] = version_id
            entry['lastCoveredThrough'] = covered_through_ns
            self._save_catalogue()
            return version
        except Exception:
            shutil.rmtree(staged_dir, ignore_errors=True)
            raise

    def load_current(self, map_id: str) -> MapVersion:
        entry = self._catalogue.get(map_id)
        if entry is None:
            raise MapStoreError(f'unknown mapId: {map_id}')
        version_id = entry['currentVersionId']
        if not version_id:
            raise MapStoreError(f'map has no committed version: {map_id}')
        return self.load_version(map_id, version_id)

    def load_version(self, map_id: str, version_id: str) -> MapVersion:
        map_dir = self._map_dir(map_id)
        ver_dir = map_dir / 'versions' / version_id
        if not ver_dir.is_dir():
            raise MapStoreError(f'missing version directory: {version_id}')
        try:
            meta = json.loads((ver_dir / 'metadata.json').read_text(encoding='utf-8'))
            if meta.get('versionId') != version_id or meta.get('mapId') != map_id:
                raise MapStoreError('version metadata identity mismatch')
            occ_bytes = (ver_dir / 'occupancy.json').read_bytes()
            res_bytes = (ver_dir / 'resume_state.json').read_bytes()
            if _sha256_bytes(occ_bytes) != meta['occupancySha256']:
                raise MapStoreError('occupancy checksum mismatch')
            if _sha256_bytes(res_bytes) != meta['resumeSha256']:
                raise MapStoreError('resume_state checksum mismatch')
            occ_raw = json.loads(occ_bytes.decode('utf-8'))
            res_raw = json.loads(res_bytes.decode('utf-8'))
            occupancy = OccupancyGrid(
                map_id=occ_raw['map_id'],
                frame_id=occ_raw['frame_id'],
                width=occ_raw['width'],
                height=occ_raw['height'],
                resolution=occ_raw['resolution'],
                origin=(occ_raw['origin'][0], occ_raw['origin'][1]),
                cells=tuple(occ_raw['cells']),
            )
            resume_state = ResumeState(
                map_id=res_raw['map_id'],
                capture_id=res_raw['capture_id'],
                format_version=res_raw['format_version'],
                payload=res_raw['payload'],
            )
            return MapVersion(
                versionId=meta['versionId'],
                mapId=meta['mapId'],
                committedAt=meta['committedAt'],
                coveredThrough=meta['coveredThrough'],
                occupancySnapshot=occupancy,
                resumeState=resume_state,
            )
        except MapStoreError:
            raise
        except Exception as exc:
            raise MapStoreError(f'corrupt map version {version_id}: {exc}') from exc
