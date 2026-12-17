export const EXPECTED_API_VERSION = '1.0.0';
export const MAX_CLIENT_FRAME_BYTES = 65536;
export const MAX_INBOUND_RAW_BYTES = 8 * 1024 * 1024;
export const MAX_MAP_CELLS = 4_000_000;

export const VALID_ROBOT_MODES = new Set(['autonomous', 'manual']);
export const VALID_GATE_STATES = new Set(['idle', 'transitioning', 'faulted']);
export const VALID_MAPPING_PHASES = new Set([
  'none',
  'ready',
  'running',
  'recovering',
  'saving',
  'paused',
  'stopped',
  'faulted',
]);
export const VALID_MAP_CLASSIFICATIONS = new Set(['known', 'discovering', 'none']);
export const VALID_OWNERSHIP_STATES = new Set([
  'no_controller',
  'controlling',
  'controlled_elsewhere',
]);
export const VALID_SPEED_PRESETS = new Set(['slow', 'normal']);
export const VALID_DRIVE_STOP_REASONS = new Set([
  'release',
  'stop_button',
  'spacebar',
  'blur',
  'visibility',
  'pagehide',
  'demoted',
  'conflict',
]);

const TEXT_ENCODER = new TextEncoder();
const BASE64_PATTERN = /^[A-Za-z0-9+/]*={0,2}$/;

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isFiniteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

export function sanitizePlainText(value, fallback = '') {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value);
  let out = '';
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    if (code >= 0x20 || code === 0x09 || code === 0x0a) {
      if (code !== 0x7f) {
        out += text[i];
      }
    }
  }
  return out;
}

export function buildWsUrl(locationLike) {
  if (!locationLike || (locationLike.protocol !== 'http:' && locationLike.protocol !== 'https:')) {
    throw new Error('WebSocket requires same-origin http: or https: page protocol');
  }
  const host = typeof locationLike.host === 'string' ? locationLike.host.trim() : '';
  if (!host) {
    throw new Error('WebSocket requires a non-empty same-origin host');
  }
  const scheme = locationLike.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${scheme}//${host}/ws/v1/session`;
}

export function buildSnapshotUrl(locationLike) {
  const proto = locationLike?.protocol;
  if (proto && proto !== 'http:' && proto !== 'https:') {
    throw new Error('Snapshot endpoint requires same-origin http: or https: page protocol');
  }
  return '/api/v1/snapshot';
}

export function validateInboundRaw(rawData) {
  if (typeof rawData !== 'string') {
    return {
      ok: false,
      code: 'INVALID_PAYLOAD',
      message: 'Inbound WebSocket frame must be a UTF-8 text string.',
    };
  }
  if (rawData.length > MAX_INBOUND_RAW_BYTES) {
    return {
      ok: false,
      code: 'FRAME_TOO_LARGE',
      message: 'Inbound WebSocket frame exceeded 8 MiB limit.',
    };
  }
  const byteLength = TEXT_ENCODER.encode(rawData).byteLength;
  if (byteLength > MAX_INBOUND_RAW_BYTES) {
    return {
      ok: false,
      code: 'FRAME_TOO_LARGE',
      message: 'Inbound WebSocket frame exceeded 8 MiB UTF-8 byte limit.',
    };
  }
  let parsed;
  try {
    parsed = JSON.parse(rawData);
  } catch {
    return {
      ok: false,
      code: 'INVALID_JSON',
      message: 'Malformed JSON frame received from gateway.',
    };
  }
  if (!isPlainObject(parsed) || typeof parsed.type !== 'string') {
    return {
      ok: false,
      code: 'INVALID_PAYLOAD',
      message: 'Inbound frame must be a JSON object with a string type.',
    };
  }
  return { ok: true, frame: parsed };
}

export function validateWelcome(frame) {
  if (!isPlainObject(frame) || frame.type !== 'welcome') {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Invalid welcome payload.' };
  }
  if (frame.apiVersion !== EXPECTED_API_VERSION) {
    return {
      ok: false,
      code: 'UNSUPPORTED_API_VERSION',
      message: `Unsupported gateway API version: ${sanitizePlainText(frame.apiVersion, 'unknown')}.`,
    };
  }
  if (
    typeof frame.clientSessionId !== 'string' ||
    frame.clientSessionId.trim().length === 0 ||
    !isFiniteNumber(frame.driveLeaseTimeoutMs) ||
    frame.driveLeaseTimeoutMs <= 0 ||
    !isFiniteNumber(frame.controlLeaseTimeoutMs) ||
    frame.controlLeaseTimeoutMs <= 0
  ) {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Welcome frame missing required session metadata.' };
  }
  return {
    ok: true,
    welcome: {
      apiVersion: frame.apiVersion,
      clientSessionId: sanitizePlainText(frame.clientSessionId),
      driveLeaseTimeoutMs: Math.trunc(frame.driveLeaseTimeoutMs),
      controlLeaseTimeoutMs: Math.trunc(frame.controlLeaseTimeoutMs),
    },
  };
}

export function validateStatusMessage(data) {
  if (!isPlainObject(data)) {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Status snapshot must be an object.' };
  }
  if (
    !VALID_ROBOT_MODES.has(data.robotMode) ||
    !VALID_GATE_STATES.has(data.gateTransitionState) ||
    !VALID_MAPPING_PHASES.has(data.mappingPhase) ||
    !VALID_MAP_CLASSIFICATIONS.has(data.mapClassification) ||
    !VALID_OWNERSHIP_STATES.has(data.ownershipState) ||
    !VALID_SPEED_PRESETS.has(data.speedPreset) ||
    !Number.isInteger(data.controlEpoch) ||
    data.controlEpoch < 0 ||
    typeof data.canResumeMapping !== 'boolean' ||
    typeof data.stationary !== 'boolean' ||
    typeof data.driveInhibited !== 'boolean'
  ) {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Status snapshot failed schema validation.' };
  }

  let pose = null;
  let poseValid = Boolean(data.poseValid);
  if (poseValid && isPlainObject(data.pose)) {
    const { x, y, yaw } = data.pose;
    if (isFiniteNumber(x) && isFiniteNumber(y) && isFiniteNumber(yaw)) {
      pose = { x, y, yaw };
    } else {
      poseValid = false;
    }
  } else {
    poseValid = false;
  }

  const linearVelocityMps = isFiniteNumber(data.linearVelocityMps) ? data.linearVelocityMps : null;
  const angularVelocityRadps = isFiniteNumber(data.angularVelocityRadps) ? data.angularVelocityRadps : null;
  const poseAgeMs = isFiniteNumber(data.poseAgeMs) && data.poseAgeMs >= 0 ? Math.trunc(data.poseAgeMs) : null;
  const mapAgeMs = isFiniteNumber(data.mapAgeMs) && data.mapAgeMs >= 0 ? Math.trunc(data.mapAgeMs) : null;

  return {
    ok: true,
    status: {
      snapshotSeq: Number.isInteger(data.snapshotSeq) && data.snapshotSeq >= 0 ? data.snapshotSeq : 0,
      profile: data.profile === 'physical' ? 'physical' : 'simulation',
      robotMode: data.robotMode,
      gateTransitionState: data.gateTransitionState,
      mappingPhase: data.mappingPhase,
      mapClassification: data.mapClassification,
      canResumeMapping: data.canResumeMapping,
      ownershipState: data.ownershipState,
      controlEpoch: data.controlEpoch,
      holderSessionId: typeof data.holderSessionId === 'string' ? sanitizePlainText(data.holderSessionId) : null,
      pose,
      poseValid,
      linearVelocityMps,
      angularVelocityRadps,
      stationary: data.stationary,
      speedPreset: data.speedPreset,
      poseAgeMs,
      mapAgeMs,
      driveInhibited: data.driveInhibited,
      activeInhibitCode: typeof data.activeInhibitCode === 'string' ? sanitizePlainText(data.activeInhibitCode) : null,
      activeInhibitMessage:
        typeof data.activeInhibitMessage === 'string' ? sanitizePlainText(data.activeInhibitMessage) : null,
    },
  };
}

export function decodeBase64Bytes(base64) {
  if (typeof base64 !== 'string' || base64.length % 4 !== 0 || !BASE64_PATTERN.test(base64)) {
    return null;
  }
  if (typeof globalThis.atob === 'function') {
    try {
      const binary = globalThis.atob(base64);
      const out = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) {
        out[i] = binary.charCodeAt(i);
      }
      return out;
    } catch {
      return null;
    }
  }
  const buf = Buffer.from(base64, 'base64');
  return new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
}

export function decodeRleOccupancy(rleBase64, width, height) {
  if (!Number.isInteger(width) || !Number.isInteger(height) || width <= 0 || height <= 0) {
    return { ok: false, code: 'INVALID_MAP', message: 'Map grid dimensions must be positive integers.' };
  }
  const totalCells = width * height;
  if (totalCells > MAX_MAP_CELLS) {
    return {
      ok: false,
      code: 'MAP_TOO_LARGE',
      message: `Map grid cell count ${totalCells} exceeds ${MAX_MAP_CELLS} limit.`,
    };
  }
  const bytes = decodeBase64Bytes(rleBase64);
  if (!bytes || bytes.length === 0 || bytes.length % 3 !== 0) {
    return { ok: false, code: 'INVALID_MAP', message: 'Malformed RLE Base64 occupancy payload.' };
  }

  const cells = new Int8Array(totalCells);
  let writeIdx = 0;
  for (let i = 0; i < bytes.length; i += 3) {
    const runLength = bytes[i] | (bytes[i + 1] << 8);
    const rawByte = bytes[i + 2];
    const value = rawByte >= 128 ? rawByte - 256 : rawByte;
    if (runLength === 0) {
      return { ok: false, code: 'INVALID_MAP', message: 'RLE tuple has zero run length.' };
    }
    if (value !== -1 && value !== 0 && value !== 100) {
      return { ok: false, code: 'INVALID_MAP', message: `Invalid occupancy value ${value}.` };
    }
    if (writeIdx + runLength > totalCells) {
      return { ok: false, code: 'INVALID_MAP', message: 'RLE occupancy payload overflows map grid.' };
    }
    cells.fill(value, writeIdx, writeIdx + runLength);
    writeIdx += runLength;
  }

  if (writeIdx !== totalCells) {
    return { ok: false, code: 'INVALID_MAP', message: 'RLE occupancy payload length mismatch.' };
  }
  return { ok: true, cells };
}

export function decodeMapMessage(data) {
  if (!isPlainObject(data)) {
    return { ok: false, code: 'INVALID_MAP', message: 'Map message payload must be an object.' };
  }
  if (!VALID_MAP_CLASSIFICATIONS.has(data.mapClassification)) {
    return { ok: false, code: 'INVALID_MAP', message: 'Unknown map classification.' };
  }
  const mapRevision = Number.isInteger(data.mapRevision) && data.mapRevision >= 0 ? data.mapRevision : -1;
  if (mapRevision < 0) {
    return { ok: false, code: 'INVALID_MAP', message: 'Map revision must be a non-negative integer.' };
  }
  if (data.mapClassification === 'none') {
    return {
      ok: true,
      empty: true,
      mapRevision,
      mapClassification: 'none',
    };
  }
  if (data.encoding !== 'rle-u16le-i8-base64') {
    return { ok: false, code: 'INVALID_MAP', message: 'Unsupported map encoding.' };
  }
  if (!isFiniteNumber(data.resolution) || data.resolution <= 0) {
    return { ok: false, code: 'INVALID_MAP', message: 'Map resolution must be a positive finite number.' };
  }
  if (
    !isPlainObject(data.origin) ||
    !isFiniteNumber(data.origin.x) ||
    !isFiniteNumber(data.origin.y) ||
    !isFiniteNumber(data.origin.yaw)
  ) {
    return { ok: false, code: 'INVALID_MAP', message: 'Map origin must have finite x, y, yaw.' };
  }
  const decoded = decodeRleOccupancy(data.occupancyRleBase64, data.width, data.height);
  if (!decoded.ok) {
    return decoded;
  }
  return {
    ok: true,
    empty: false,
    map: {
      mapRevision,
      mapId: sanitizePlainText(data.mapId, 'none'),
      mapClassification: data.mapClassification,
      frameId: sanitizePlainText(data.frameId, 'map'),
      width: data.width,
      height: data.height,
      resolution: data.resolution,
      origin: {
        x: data.origin.x,
        y: data.origin.y,
        yaw: data.origin.yaw,
      },
      cells: decoded.cells,
    },
  };
}

export function encodeClientFrame(payload) {
  if (!isPlainObject(payload) || typeof payload.type !== 'string' || payload.type.length === 0) {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Client frame must include a non-empty type.' };
  }
  let text;
  try {
    text = JSON.stringify(payload);
  } catch {
    return { ok: false, code: 'INVALID_PAYLOAD', message: 'Client frame is not JSON-serializable.' };
  }
  const bytes = TEXT_ENCODER.encode(text).byteLength;
  if (bytes > MAX_CLIENT_FRAME_BYTES) {
    return {
      ok: false,
      code: 'INVALID_PAYLOAD',
      message: `Client frame (${bytes} bytes) exceeds 64 KiB cap.`,
    };
  }
  return { ok: true, text, bytes };
}
