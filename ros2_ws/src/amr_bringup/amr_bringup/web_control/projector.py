"""Pure-Python telemetry projector and RLE occupancy encoder (`BR1.7`, `BR1.8`, `BR1.9`)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from itertools import groupby
import math
import struct
import time
from typing import Callable
import zlib

MAX_MAP_CELLS = 4_000_000
MAX_RLE_RUN = 65535
VALID_RAW_BYTES = frozenset((255, 0, 100))
VALID_KNOWN_PHASES = frozenset(('ready', 'paused', 'stopped', 'saving', 'faulted'))
VALID_MAPPING_PHASES = frozenset(('none', 'ready', 'running', 'recovering', 'saving', 'paused', 'stopped', 'faulted'))
VALID_ROBOT_MODES = frozenset(('autonomous', 'manual'))
VALID_GATE_STATES = frozenset(('idle', 'transitioning', 'faulted'))

INHIBIT_MESSAGES = {
    'BACKEND_UNAVAILABLE': 'Robot host runtime is temporarily unavailable.',
    'HARDWARE_INHIBITED': 'Robot motion is inhibited — check hardware status.',
    'MAPPING_SAVING': 'Wait for the mapping pause checkpoint to finish saving.',
    'MAPPING_RUNNING': 'Stop active mapping before switching to Manual.',
}


def _is_finite(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def classify_map(
    mapping_connected: bool,
    map_id: str | None,
    session_origin: str | None,
    mapping_phase: str | None,
) -> str:
    """Total ordered classification: none -> discovering -> known -> none."""
    if not mapping_connected or not map_id or map_id == 'none':
        return 'none'
    if session_origin == 'created' or mapping_phase in ('running', 'recovering'):
        return 'discovering'
    if session_origin == 'selected' and mapping_phase in VALID_KNOWN_PHASES:
        return 'known'
    return 'none'


def classify_mapping_status(mapping_status: dict) -> str:
    """Derive mapClassification directly from a raw U1 mapping status snapshot."""
    mapping_ok = isinstance(mapping_status, dict) and bool(mapping_status.get('ok'))
    if not mapping_ok:
        return 'none'
    mapping_phase = mapping_status.get('phase') if mapping_status.get('phase') in VALID_MAPPING_PHASES else 'none'
    map_id = str(mapping_status.get('mapId', 'none'))
    session_origin = str(mapping_status.get('sessionOrigin', 'none'))
    return classify_map(True, map_id, session_origin, mapping_phase)


def personalize_status_snapshot(
    base_snapshot: dict,
    *,
    holder_session_id: str | None,
    for_session_id: str | None = None,
    is_http_snapshot: bool = False,
) -> dict:
    """Return a copy of a status snapshot with caller-specific ownershipState."""
    if holder_session_id is None:
        ownership = 'no_controller'
    elif not is_http_snapshot and for_session_id is not None and holder_session_id == for_session_id:
        ownership = 'controlling'
    else:
        ownership = 'controlled_elsewhere'
    if base_snapshot.get('ownershipState') == ownership:
        return base_snapshot
    return {**base_snapshot, 'ownershipState': ownership}


def encode_rle_occupancy(cells: bytes) -> str:
    """Encode raw int8 occupancy bytes (-1/0/100 as uint8 255/0/100) into rle-u16le-i8-base64."""
    if not cells:
        raise ValueError('occupancy grid cannot be empty')
    invalid = set(cells) - VALID_RAW_BYTES
    if invalid:
        raise ValueError(f'invalid occupancy byte values: {sorted(invalid)}')

    out = bytearray()
    pack_into = struct.Struct('<HB').pack
    for byte_val, group in groupby(cells):
        remaining = sum(1 for _ in group)
        while remaining > MAX_RLE_RUN:
            out.extend(pack_into(MAX_RLE_RUN, byte_val))
            remaining -= MAX_RLE_RUN
        out.extend(pack_into(remaining, byte_val))
    return base64.b64encode(out).decode('ascii')


def decode_zlib_occupancy(zlib_b64: str, width: int, height: int) -> bytes:
    """Decompress zlib-i8-base64 occupancy bytes with zip-bomb pre-bound."""
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError('width and height must be positive integers')
    total = width * height
    if total > MAX_MAP_CELLS:
        raise ValueError(f'map grid exceeds {MAX_MAP_CELLS} cell limit')
    compressed = base64.b64decode(zlib_b64.encode('ascii'), validate=True)
    decompressor = zlib.decompressobj()
    raw = decompressor.decompress(compressed, total + 1)
    if decompressor.unconsumed_tail or len(raw) != total:
        raise ValueError('decompressed occupancy byte length does not match width * height')
    return raw


def empty_map_wire(map_revision: int = 0) -> dict:
    """Build explicit No Map Loaded clear wire payload."""
    return {
        'mapRevision': max(0, int(map_revision)),
        'mapId': 'none',
        'mapClassification': 'none',
        'frameId': 'map',
        'width': 0,
        'height': 0,
        'resolution': 0.05,
        'origin': {'x': 0.0, 'y': 0.0, 'yaw': 0.0},
        'encoding': 'rle-u16le-i8-base64',
        'occupancyRleBase64': '',
    }


@dataclass(frozen=True)
class MapViewSnapshot:
    map_revision: int
    map_id: str
    map_classification: str
    frame_id: str
    width: int
    height: int
    resolution: float
    origin_x: float
    origin_y: float
    origin_yaw: float
    occupancy_rle_base64: str
    updated_monotonic_ns: int

    def __post_init__(self) -> None:
        if self.map_revision < 0 or self.width <= 0 or self.height <= 0:
            raise ValueError('map_revision must be >= 0 and dimensions > 0')
        if not (_is_finite(self.resolution) and self.resolution > 0):
            raise ValueError('resolution must be finite and positive')
        if not all(_is_finite(v) for v in (self.origin_x, self.origin_y, self.origin_yaw)):
            raise ValueError('origin coordinates must be finite')

    def to_wire(self, map_classification: str | None = None) -> dict:
        return {
            'mapRevision': self.map_revision,
            'mapId': self.map_id,
            'mapClassification': map_classification or self.map_classification,
            'frameId': self.frame_id,
            'width': self.width,
            'height': self.height,
            'resolution': self.resolution,
            'origin': {'x': self.origin_x, 'y': self.origin_y, 'yaw': self.origin_yaw},
            'encoding': 'rle-u16le-i8-base64',
            'occupancyRleBase64': self.occupancy_rle_base64,
        }


class LiveMapTelemetryProjector:
    """Projects U1 mapping + motion gate snapshots into C-UI-01 / C-UI-02 read models."""

    def __init__(self, profile: str, clock_ns: Callable[[], int] = time.monotonic_ns) -> None:
        self.profile = 'physical' if profile == 'physical' else 'simulation'
        self._clock_ns = clock_ns
        self._snapshot_seq = 0
        self._current_map: MapViewSnapshot | None = None
        self._last_map_receipt_ns: int = 0

    @property
    def current_map(self) -> MapViewSnapshot | None:
        return self._current_map

    @property
    def known_map_revision(self) -> int:
        return self._current_map.map_revision if self._current_map is not None else 0

    def update_map_snapshot(
        self,
        raw_map: dict,
        map_classification: str,
    ) -> tuple[bool, MapViewSnapshot | None]:
        """Validate, decompress, and RLE-encode a map snapshot; retains last valid on error."""
        if map_classification == 'none':
            had_map = self._current_map is not None
            self._current_map = None
            return had_map, None
        if not isinstance(raw_map, dict) or not raw_map.get('ok'):
            return False, self._current_map
        if not raw_map.get('hasMap'):
            had_map = self._current_map is not None
            self._current_map = None
            return had_map, None
        if raw_map.get('unchanged'):
            return False, self._current_map

        try:
            if raw_map.get('encoding') != 'zlib-i8-base64':
                raise ValueError('unsupported backend map encoding')
            width = raw_map['width']
            height = raw_map['height']
            resolution = float(raw_map['resolution'])
            origin = raw_map['origin']
            ox, oy, oyaw = float(origin['x']), float(origin['y']), float(origin['yaw'])
            rev = int(raw_map['mapRevision'])
            raw_cells = decode_zlib_occupancy(str(raw_map['occupancyZlibBase64']), width, height)
            rle_b64 = encode_rle_occupancy(raw_cells)
            now_ns = self._clock_ns()
            snap = MapViewSnapshot(
                map_revision=rev,
                map_id=str(raw_map.get('mapId', 'none')),
                map_classification=map_classification,
                frame_id=str(raw_map.get('frameId', 'map')),
                width=width,
                height=height,
                resolution=resolution,
                origin_x=ox,
                origin_y=oy,
                origin_yaw=oyaw,
                occupancy_rle_base64=rle_b64,
                updated_monotonic_ns=now_ns,
            )
            self._current_map = snap
            self._last_map_receipt_ns = now_ns
            return True, snap
        except (KeyError, TypeError, ValueError, zlib.error):
            return False, self._current_map

    def build_status_snapshot(
        self,
        *,
        mapping_status: dict,
        gate_state: dict,
        holder_session_id: str | None,
        control_epoch: int,
        speed_preset: str,
        for_session_id: str | None = None,
        is_http_snapshot: bool = False,
    ) -> dict:
        """Assemble normalized OperatorStatusSnapshot matching C-UI-01."""
        self._snapshot_seq += 1
        now_ns = self._clock_ns()
        mapping_ok = isinstance(mapping_status, dict) and bool(mapping_status.get('ok'))
        gate_ok = isinstance(gate_state, dict) and bool(gate_state.get('ok'))

        robot_mode = gate_state.get('mode') if gate_ok and gate_state.get('mode') in VALID_ROBOT_MODES else 'autonomous'
        gate_trans = (
            gate_state.get('transitionState')
            if gate_ok and gate_state.get('transitionState') in VALID_GATE_STATES
            else ('idle' if gate_ok else 'faulted')
        )
        mapping_phase = (
            mapping_status.get('phase')
            if mapping_ok and mapping_status.get('phase') in VALID_MAPPING_PHASES
            else 'none'
        )
        map_id = str(mapping_status.get('mapId', 'none')) if mapping_ok else 'none'
        session_origin = str(mapping_status.get('sessionOrigin', 'none')) if mapping_ok else 'none'
        map_classification = classify_map(mapping_ok, map_id, session_origin, mapping_phase)

        can_resume = bool(mapping_status.get('canResume', False)) if mapping_ok else False

        pose, pose_valid = self._normalize_pose(mapping_status if mapping_ok else {})
        pose_ns = int(mapping_status.get('poseMonotonicNs') or 0) if mapping_ok else 0
        pose_age_ms = max(0, (now_ns - pose_ns) // 1_000_000) if (pose_valid and pose_ns > 0) else None

        map_ns = int(mapping_status.get('mapMonotonicNs') or 0) if mapping_ok else 0
        if map_ns <= 0:
            map_ns = self._last_map_receipt_ns
        map_age_ms = max(0, (now_ns - map_ns) // 1_000_000) if (map_classification != 'none' and map_ns > 0) else None

        lin_vel = (
            float(gate_state['linearVelocityMps'])
            if (gate_ok and _is_finite(gate_state.get('linearVelocityMps')))
            else None
        )
        ang_vel = (
            float(gate_state['angularVelocityRadps'])
            if (gate_ok and _is_finite(gate_state.get('angularVelocityRadps')))
            else None
        )
        stationary = bool(gate_state.get('stationary', False)) if gate_ok else False
        hw_inhibited = bool(gate_state.get('hardwareInhibited', False)) if gate_ok else True

        inhibit_code, inhibit_msg, drive_inhibited = self._derive_inhibit(
            mapping_ok=mapping_ok,
            gate_ok=gate_ok,
            hw_inhibited=hw_inhibited,
            gate_trans=gate_trans,
            mapping_phase=mapping_phase,
            gate_fault=gate_state.get('faultReason') if gate_ok else None,
            mapping_fault=mapping_status.get('faultReason') if mapping_ok else None,
        )

        ownership = self._derive_ownership(
            holder_session_id=holder_session_id,
            for_session_id=for_session_id,
            is_http_snapshot=is_http_snapshot,
        )

        return {
            'snapshotSeq': self._snapshot_seq,
            'profile': self.profile,
            'robotMode': robot_mode,
            'gateTransitionState': gate_trans,
            'mappingPhase': mapping_phase,
            'mapClassification': map_classification,
            'canResumeMapping': can_resume,
            'ownershipState': ownership,
            'controlEpoch': max(0, int(control_epoch)),
            'holderSessionId': holder_session_id,
            'pose': pose,
            'poseValid': pose_valid,
            'linearVelocityMps': lin_vel,
            'angularVelocityRadps': ang_vel,
            'stationary': stationary,
            'speedPreset': 'normal' if speed_preset == 'normal' else 'slow',
            'poseAgeMs': pose_age_ms,
            'mapAgeMs': map_age_ms,
            'driveInhibited': drive_inhibited,
            'activeInhibitCode': inhibit_code,
            'activeInhibitMessage': inhibit_msg,
        }

    @staticmethod
    def _normalize_pose(mapping_status: dict) -> tuple[dict | None, bool]:
        if not mapping_status.get('poseValid'):
            return None, False
        raw_pose = mapping_status.get('pose')
        if not isinstance(raw_pose, dict):
            return None, False
        x, y, yaw = raw_pose.get('x'), raw_pose.get('y'), raw_pose.get('yaw')
        if not (_is_finite(x) and _is_finite(y) and _is_finite(yaw)):
            return None, False
        return {'x': float(x), 'y': float(y), 'yaw': float(yaw)}, True

    @staticmethod
    def _derive_ownership(
        *,
        holder_session_id: str | None,
        for_session_id: str | None,
        is_http_snapshot: bool,
    ) -> str:
        if holder_session_id is None:
            return 'no_controller'
        if not is_http_snapshot and for_session_id is not None and holder_session_id == for_session_id:
            return 'controlling'
        return 'controlled_elsewhere'

    @staticmethod
    def _derive_inhibit(
        *,
        mapping_ok: bool,
        gate_ok: bool,
        hw_inhibited: bool,
        gate_trans: str,
        mapping_phase: str,
        gate_fault: str | None,
        mapping_fault: str | None,
    ) -> tuple[str | None, str | None, bool]:
        if not gate_ok or not mapping_ok:
            return 'BACKEND_UNAVAILABLE', INHIBIT_MESSAGES['BACKEND_UNAVAILABLE'], True
        if hw_inhibited or gate_trans == 'faulted' or mapping_phase == 'faulted':
            detail = gate_fault or mapping_fault
            base = INHIBIT_MESSAGES['HARDWARE_INHIBITED']
            msg = f'{base} ({detail})' if detail else base
            return 'HARDWARE_INHIBITED', msg, True
        if mapping_phase == 'saving':
            return 'MAPPING_SAVING', INHIBIT_MESSAGES['MAPPING_SAVING'], False
        if mapping_phase in ('running', 'recovering'):
            return 'MAPPING_RUNNING', INHIBIT_MESSAGES['MAPPING_RUNNING'], False
        return None, None, False
