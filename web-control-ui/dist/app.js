"use strict";

(() => {

// --- protocol.js ---

const EXPECTED_API_VERSION = '1.0.0';
const MAX_CLIENT_FRAME_BYTES = 65536;
const MAX_INBOUND_RAW_BYTES = 8 * 1024 * 1024;
const MAX_MAP_CELLS = 4_000_000;

const VALID_ROBOT_MODES = new Set(['autonomous', 'manual']);
const VALID_GATE_STATES = new Set(['idle', 'transitioning', 'faulted']);
const VALID_MAPPING_PHASES = new Set([
  'none',
  'ready',
  'running',
  'recovering',
  'saving',
  'paused',
  'stopped',
  'faulted',
]);
const VALID_MAP_CLASSIFICATIONS = new Set(['known', 'discovering', 'none']);
const VALID_OWNERSHIP_STATES = new Set([
  'no_controller',
  'controlling',
  'controlled_elsewhere',
]);
const VALID_SPEED_PRESETS = new Set(['slow', 'normal']);
const VALID_DRIVE_STOP_REASONS = new Set([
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

function sanitizePlainText(value, fallback = '') {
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

function buildWsUrl(locationLike) {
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

function buildSnapshotUrl(locationLike) {
  const proto = locationLike?.protocol;
  if (proto && proto !== 'http:' && proto !== 'https:') {
    throw new Error('Snapshot endpoint requires same-origin http: or https: page protocol');
  }
  return '/api/v1/snapshot';
}

function validateInboundRaw(rawData) {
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

function validateWelcome(frame) {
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

function validateStatusMessage(data) {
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

function decodeBase64Bytes(base64) {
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

function decodeRleOccupancy(rleBase64, width, height) {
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

function decodeMapMessage(data) {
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

function encodeClientFrame(payload) {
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

// --- store.js ---

const RECONNECT_BASE_MS = 500;
const RECONNECT_CAP_MS = 5000;
const DISCONNECTED_AFTER_ATTEMPTS = 3;
const POSE_STALE_MS = 1000;
const ACTIVE_MAP_STALE_MS = 3000;
const DEMOTION_TTL_MS = 8000;

function computeReconnectDelayMs(attempt, randomFn = Math.random) {
  const step = Math.max(1, Math.trunc(attempt || 1));
  const base = Math.min(RECONNECT_CAP_MS, RECONNECT_BASE_MS * (2 ** (step - 1)));
  const r = typeof randomFn === 'function' ? Math.min(1, Math.max(0, randomFn())) : 0.5;
  const jitter = 0.8 + r * 0.4;
  return Math.round(base * jitter);
}

function defaultDemotionMessage(reason) {
  if (reason === 'taken_over') {
    return 'Control was taken over by another browser session.';
  }
  if (reason === 'expired') {
    return 'Control expired after 3 seconds without a heartbeat.';
  }
  return 'Control was released. Returned to Read-Only Viewing.';
}

class AppStore {
  constructor({ clock = () => performance.now(), random = Math.random } = {}) {
    this._clock = clock;
    this._random = random;
    this._listeners = new Set();
    this._state = {
      connectionState: 'connecting',
      reconnectAttempts: 0,
      welcome: null,
      apiIncompatible: false,
      apiErrorMessage: null,
      status: null,
      lastStatusReceivedMs: null,
      map: null,
      lastMapRevision: -1,
      mapError: null,
      lastValidPose: null,
      localSpeedPreset: 'slow',
      demotionNotice: null,
      commandRejection: null,
      backendError: null,
      nowMs: this._clock(),
    };
  }

  getState() {
    return this._state;
  }

  subscribe(listener) {
    this._listeners.add(listener);
    return () => {
      this._listeners.delete(listener);
    };
  }

  _emit() {
    const derived = this.getDerivedState();
    for (const listener of this._listeners) {
      listener(this._state, derived);
    }
  }

  onSocketOpening() {
    this._state.lastMapRevision = -1;
    if (this._state.connectionState !== 'reconnecting' && this._state.connectionState !== 'disconnected') {
      this._state.connectionState = 'connecting';
    }
    this._emit();
  }

  onWelcome(frame) {
    const res = validateWelcome(frame);
    if (!res.ok) {
      this._state.apiIncompatible = true;
      this._state.apiErrorMessage = res.message;
      this._state.connectionState = 'disconnected';
      this._emit();
      return res;
    }
    this._state.welcome = res.welcome;
    this._state.apiIncompatible = false;
    this._state.apiErrorMessage = null;
    this._state.backendError = null;
    this._state.reconnectAttempts = 0;
    this._state.connectionState = 'connected';
    this._state.lastMapRevision = -1;
    this._emit();
    return res;
  }

  onDisconnect() {
    this._state.reconnectAttempts += 1;
    this._state.connectionState =
      this._state.reconnectAttempts >= DISCONNECTED_AFTER_ATTEMPTS ? 'disconnected' : 'reconnecting';
    if (this._state.status) {
      const prevOwner = this._state.status.ownershipState;
      this._state.status = {
        ...this._state.status,
        ownershipState: prevOwner === 'controlling' ? 'no_controller' : prevOwner,
        controlEpoch: 0,
      };
    }
    const delayMs = computeReconnectDelayMs(this._state.reconnectAttempts, this._random);
    this._emit();
    return delayMs;
  }

  onStatus(rawStatus) {
    const res = validateStatusMessage(rawStatus);
    if (!res.ok) {
      return res;
    }
    const prevMode = this._state.status ? this._state.status.robotMode : null;
    const next = res.status;
    if (next.robotMode === 'manual' && prevMode !== 'manual') {
      this._state.localSpeedPreset = 'slow';
    } else {
      this._state.localSpeedPreset = next.speedPreset;
    }

    const now = this._clock();
    this._state.status = next;
    this._state.lastStatusReceivedMs = now;
    this._state.nowMs = now;
    this._state.backendError = null;

    if (next.poseValid && next.pose) {
      this._state.lastValidPose = next.pose;
    }
    if (next.mapClassification === 'none') {
      this._state.map = null;
      this._state.mapError = null;
    }

    const rej = this._state.commandRejection;
    if (rej) {
      if (
        (rej.code === 'ROBOT_MOVING' && next.stationary) ||
        (rej.code === 'MAPPING_SAVING' && next.mappingPhase !== 'saving') ||
        (rej.code === 'MAPPING_RUNNING' && next.mappingPhase !== 'running' && next.mappingPhase !== 'recovering')
      ) {
        this._state.commandRejection = null;
      }
    }
    this._emit();
    return res;
  }

  onSnapshotFallback(result) {
    if (result && result.ok) {
      const safeData = {
        ...result.data,
        ownershipState: result.data?.ownershipState === 'controlling' ? 'no_controller' : result.data?.ownershipState,
      };
      return this.onStatus(safeData);
    }
    this._state.backendError = sanitizePlainText(
      result?.message,
      'Robot host runtime is temporarily unavailable.'
    );
    this._emit();
    return { ok: false, message: this._state.backendError };
  }

  onMap(rawMap) {
    if (
      rawMap &&
      rawMap.mapClassification !== 'none' &&
      Number.isInteger(rawMap.mapRevision) &&
      rawMap.mapRevision === this._state.lastMapRevision &&
      this._state.map
    ) {
      return { ok: true, empty: false, map: this._state.map };
    }
    const res = decodeMapMessage(rawMap);
    if (!res.ok) {
      this._state.mapError = res.message;
      this._emit();
      return res;
    }
    if (res.empty) {
      this._state.map = null;
      this._state.lastMapRevision = res.mapRevision;
      this._state.mapError = null;
    } else {
      this._state.map = res.map;
      this._state.lastMapRevision = res.map.mapRevision;
      this._state.mapError = null;
    }
    this._emit();
    return res;
  }

  onCommandResult(frame) {
    if (!frame || typeof frame !== 'object') {
      return;
    }
    if (frame.accepted === true) {
      this._state.commandRejection = null;
      if (frame.action === 'take_control') {
        this._state.demotionNotice = null;
      }
    } else {
      this._state.commandRejection = {
        code: sanitizePlainText(frame.code, 'REJECTED'),
        message: sanitizePlainText(frame.message, 'Command was rejected by the robot host.'),
        action: sanitizePlainText(frame.action, ''),
      };
    }
    this._emit();
  }

  onControlDemoted(frame) {
    const reason = sanitizePlainText(frame?.reason, 'released');
    this._state.demotionNotice = {
      reason,
      message: defaultDemotionMessage(reason),
      createdAtMs: this._clock(),
    };
    if (this._state.status) {
      this._state.status = {
        ...this._state.status,
        ownershipState: reason === 'taken_over' ? 'controlled_elsewhere' : 'no_controller',
        controlEpoch: Number.isInteger(frame?.newEpoch) ? frame.newEpoch : 0,
      };
    }
    this._emit();
  }

  setOptimisticSpeedPreset(preset) {
    if (preset === 'slow' || preset === 'normal') {
      this._state.localSpeedPreset = preset;
      this._emit();
    }
  }

  tickFreshness() {
    const now = this._clock();
    this._state.nowMs = now;
    if (this._state.demotionNotice && now - this._state.demotionNotice.createdAtMs >= DEMOTION_TTL_MS) {
      this._state.demotionNotice = null;
    }
    this._emit();
  }

  getDerivedState() {
    const s = this._state;
    const status = s.status;
    const isConnected = s.connectionState === 'connected' && !s.apiIncompatible;
    const isControlling = Boolean(isConnected && status && status.ownershipState === 'controlling');
    const controlEpoch = isControlling ? status.controlEpoch : 0;

    const elapsedSinceStatus =
      s.lastStatusReceivedMs !== null ? Math.max(0, s.nowMs - s.lastStatusReceivedMs) : null;
    const effectivePoseAgeMs =
      status && elapsedSinceStatus !== null ? (status.poseAgeMs ?? 0) + elapsedSinceStatus : null;
    const poseStale = Boolean(
      status && (!status.poseValid || (effectivePoseAgeMs !== null && effectivePoseAgeMs > POSE_STALE_MS))
    );

    const isActiveDiscovery = Boolean(
      status &&
        status.mapClassification === 'discovering' &&
        (status.mappingPhase === 'running' || status.mappingPhase === 'recovering')
    );
    const effectiveMapAgeMs =
      isActiveDiscovery && elapsedSinceStatus !== null ? (status.mapAgeMs ?? 0) + elapsedSinceStatus : null;
    const mapStale = Boolean(
      isActiveDiscovery && effectiveMapAgeMs !== null && effectiveMapAgeMs > ACTIVE_MAP_STALE_MS
    );

    let mapViewMode = 'empty';
    if (s.map) {
      mapViewMode = 'ready';
    } else if (s.connectionState === 'connecting' && !status && !s.backendError && !s.mapError) {
      mapViewMode = 'loading';
    } else if (s.mapError || s.backendError || s.apiIncompatible) {
      mapViewMode = 'error';
    } else {
      mapViewMode = 'empty';
    }

    const sessionControls = this._deriveSessionControls(status, isControlling);
    const inControllingManual = Boolean(isControlling && status && status.robotMode === 'manual');
    const manualControls = {
      inControllingManual,
      driveEnabled: Boolean(
        inControllingManual && status.gateTransitionState === 'idle' && !status.driveInhibited
      ),
      stopEnabled: inControllingManual,
      speedPresetEnabled: Boolean(inControllingManual && status.gateTransitionState === 'idle'),
      speedPreset: s.localSpeedPreset,
    };

    const banner = this._deriveBanner(status);

    return {
      isConnected,
      isControlling,
      controlEpoch,
      apiIncompatible: s.apiIncompatible,
      effectivePoseAgeMs,
      poseStale,
      isActiveDiscovery,
      effectiveMapAgeMs,
      mapStale,
      mapViewMode,
      sessionControls,
      manualControls,
      banner,
    };
  }

  _deriveSessionControls(status, isControlling) {
    const empty = {
      mode: 'unavailable',
      showStopMapping: false,
      stopMappingEnabled: false,
      showPausing: false,
      showSwitching: false,
      showSwitchToManual: false,
      switchToManualEnabled: false,
      showResumeMapping: false,
      resumeMappingEnabled: false,
      showSwitchToAuto: false,
      switchToAutoEnabled: false,
    };
    if (!status) {
      return empty;
    }
    if (status.gateTransitionState === 'transitioning') {
      return { ...empty, mode: 'transitioning', showSwitching: true };
    }
    if (status.robotMode === 'manual') {
      return {
        ...empty,
        mode: 'manual',
        showSwitchToAuto: true,
        switchToAutoEnabled: Boolean(isControlling && status.gateTransitionState === 'idle'),
      };
    }
    if (status.mappingPhase === 'running' || status.mappingPhase === 'recovering') {
      return {
        ...empty,
        mode: 'autonomous_active',
        showStopMapping: true,
        stopMappingEnabled: isControlling,
      };
    }
    if (status.mappingPhase === 'saving') {
      return { ...empty, mode: 'autonomous_saving', showPausing: true };
    }
    const manualBlocked =
      status.gateTransitionState === 'faulted' ||
      status.driveInhibited ||
      status.activeInhibitCode === 'HARDWARE_INHIBITED' ||
      status.mappingPhase === 'faulted';
    return {
      ...empty,
      mode: 'autonomous_idle',
      showSwitchToManual: true,
      switchToManualEnabled: Boolean(isControlling && !manualBlocked),
      showResumeMapping: Boolean(status.canResumeMapping),
      resumeMappingEnabled: Boolean(isControlling && status.canResumeMapping),
    };
  }

  _deriveBanner(status) {
    const s = this._state;
    if (s.apiIncompatible) {
      return {
        kind: 'offline',
        severity: 'error',
        role: 'alert',
        ariaLive: 'assertive',
        message: s.apiErrorMessage || 'Gateway API version is incompatible with this UI.',
      };
    }
    if (s.connectionState === 'reconnecting') {
      return {
        kind: 'offline',
        severity: 'error',
        role: 'alert',
        ariaLive: 'assertive',
        message: 'Connection lost. Reconnecting to robot host — controls locked.',
      };
    }
    if (s.connectionState === 'disconnected') {
      return {
        kind: 'offline',
        severity: 'error',
        role: 'alert',
        ariaLive: 'assertive',
        message: 'Disconnected from robot host. Retrying automatically — controls locked.',
      };
    }
    if (s.backendError) {
      return {
        kind: 'offline',
        severity: 'error',
        role: 'alert',
        ariaLive: 'assertive',
        message: s.backendError,
      };
    }
    if (status && (status.activeInhibitMessage || status.gateTransitionState === 'faulted' || status.driveInhibited)) {
      return {
        kind: 'host_inhibit',
        severity: 'error',
        role: 'alert',
        ariaLive: 'assertive',
        message:
          status.activeInhibitMessage ||
          'Robot motion is inhibited — check host status before driving.',
      };
    }
    if (s.demotionNotice) {
      return {
        kind: 'demotion_notice',
        severity: 'warning',
        role: 'status',
        ariaLive: 'polite',
        message: s.demotionNotice.message,
      };
    }
    if (s.commandRejection) {
      return {
        kind: 'command_rejection',
        severity: 'warning',
        role: 'status',
        ariaLive: 'polite',
        message: s.commandRejection.message,
      };
    }
    return null;
  }
}

// --- camera.js ---

const DEFAULT_PIXELS_PER_METER = 60;
const MIN_PIXELS_PER_METER = 12;
const MAX_PIXELS_PER_METER = 400;

function gridCellCenterToWorld(col, row, origin, resolution) {
  const lx = (col + 0.5) * resolution;
  const ly = (row + 0.5) * resolution;
  const cosYaw = Math.cos(origin.yaw);
  const sinYaw = Math.sin(origin.yaw);
  return {
    x: origin.x + lx * cosYaw - ly * sinYaw,
    y: origin.y + lx * sinYaw + ly * cosYaw,
  };
}

function worldToCanvas(wx, wy, camera, viewportWidth, viewportHeight) {
  return {
    x: viewportWidth / 2 + (wx - camera.camX) * camera.pixelsPerMeter,
    y: viewportHeight / 2 - (wy - camera.camY) * camera.pixelsPerMeter,
  };
}

function canvasToWorld(px, py, camera, viewportWidth, viewportHeight) {
  return {
    x: camera.camX + (px - viewportWidth / 2) / camera.pixelsPerMeter,
    y: camera.camY - (py - viewportHeight / 2) / camera.pixelsPerMeter,
  };
}

function robotHeadingCanvasAngle(poseYaw) {
  return -poseYaw;
}

function computeMapWorldBounds(map) {
  const wMeters = map.width * map.resolution;
  const hMeters = map.height * map.resolution;
  const cosYaw = Math.cos(map.origin.yaw);
  const sinYaw = Math.sin(map.origin.yaw);
  const corners = [
    [0, 0],
    [wMeters, 0],
    [0, hMeters],
    [wMeters, hMeters],
  ];
  let minX = Number.POSITIVE_INFINITY;
  let maxX = Number.NEGATIVE_INFINITY;
  let minY = Number.POSITIVE_INFINITY;
  let maxY = Number.NEGATIVE_INFINITY;

  for (const [lx, ly] of corners) {
    const wx = map.origin.x + lx * cosYaw - ly * sinYaw;
    const wy = map.origin.y + lx * sinYaw + ly * cosYaw;
    if (wx < minX) minX = wx;
    if (wx > maxX) maxX = wx;
    if (wy < minY) minY = wy;
    if (wy > maxY) maxY = wy;
  }

  return {
    minX,
    maxX,
    minY,
    maxY,
    centerX: (minX + maxX) / 2,
    centerY: (minY + maxY) / 2,
    widthMeters: Math.max(0.001, maxX - minX),
    heightMeters: Math.max(0.001, maxY - minY),
  };
}

class ViewportCamera {
  constructor({
    camX = 0,
    camY = 0,
    pixelsPerMeter = DEFAULT_PIXELS_PER_METER,
    minPixelsPerMeter = MIN_PIXELS_PER_METER,
    maxPixelsPerMeter = MAX_PIXELS_PER_METER,
  } = {}) {
    this.camX = camX;
    this.camY = camY;
    this.pixelsPerMeter = pixelsPerMeter;
    this.minPixelsPerMeter = minPixelsPerMeter;
    this.maxPixelsPerMeter = maxPixelsPerMeter;
    this.autoFollow = true;
  }

  _clampPpm(ppm) {
    return Math.min(this.maxPixelsPerMeter, Math.max(this.minPixelsPerMeter, ppm));
  }

  updateFromPose(pose, poseValid) {
    if (!this.autoFollow || !poseValid || !pose) {
      return false;
    }
    if (!Number.isFinite(pose.x) || !Number.isFinite(pose.y)) {
      return false;
    }
    this.camX = pose.x;
    this.camY = pose.y;
    return true;
  }

  panByPixels(dx, dy) {
    if (!Number.isFinite(dx) || !Number.isFinite(dy)) {
      return;
    }
    this.autoFollow = false;
    this.camX -= dx / this.pixelsPerMeter;
    this.camY += dy / this.pixelsPerMeter;
  }

  zoomAtFactor(factor, anchorPx = null, anchorPy = null, viewportWidth = 0, viewportHeight = 0) {
    if (!Number.isFinite(factor) || factor <= 0) {
      return;
    }
    this.autoFollow = false;
    const hasAnchor =
      Number.isFinite(anchorPx) &&
      Number.isFinite(anchorPy) &&
      viewportWidth > 0 &&
      viewportHeight > 0;
    const worldBefore = hasAnchor
      ? canvasToWorld(anchorPx, anchorPy, this, viewportWidth, viewportHeight)
      : null;

    this.pixelsPerMeter = this._clampPpm(this.pixelsPerMeter * factor);

    if (worldBefore) {
      const worldAfter = canvasToWorld(anchorPx, anchorPy, this, viewportWidth, viewportHeight);
      this.camX += worldBefore.x - worldAfter.x;
      this.camY += worldBefore.y - worldAfter.y;
    }
  }

  zoomIn() {
    this.zoomAtFactor(1.25);
  }

  zoomOut() {
    this.zoomAtFactor(0.8);
  }

  recenter(pose, poseValid, map, viewportWidth = 640, viewportHeight = 480) {
    this.autoFollow = true;
    if (poseValid && pose && Number.isFinite(pose.x) && Number.isFinite(pose.y)) {
      this.camX = pose.x;
      this.camY = pose.y;
      return 'pose';
    }
    if (map && map.width > 0 && map.height > 0 && map.resolution > 0) {
      const bounds = computeMapWorldBounds(map);
      this.camX = bounds.centerX;
      this.camY = bounds.centerY;
      if (viewportWidth > 0 && viewportHeight > 0) {
        const fitX = (viewportWidth * 0.85) / bounds.widthMeters;
        const fitY = (viewportHeight * 0.85) / bounds.heightMeters;
        this.pixelsPerMeter = this._clampPpm(Math.min(fitX, fitY));
      }
      return 'map_bounds';
    }
    return 'none';
  }
}

// --- drive_controller.js ---

const DRIVE_HEARTBEAT_MS = 100;
const SESSION_HEARTBEAT_MS = 800;

const SPEED_PRESETS = {
  slow: { linear: 0.075, angular: 0.3 },
  normal: { linear: 0.15, angular: 0.6 },
};

const VALID_DIRECTIONS = new Set(['forward', 'reverse', 'left', 'right']);

const KEY_DIRECTION_MAP = {
  w: 'forward',
  W: 'forward',
  ArrowUp: 'forward',
  s: 'reverse',
  S: 'reverse',
  ArrowDown: 'reverse',
  a: 'left',
  A: 'left',
  ArrowLeft: 'left',
  d: 'right',
  D: 'right',
  ArrowRight: 'right',
};

function directionToVelocity(direction, preset = 'slow') {
  const speeds = preset === 'normal' ? SPEED_PRESETS.normal : SPEED_PRESETS.slow;
  if (direction === 'forward') {
    return { linearMps: speeds.linear, angularRadps: 0 };
  }
  if (direction === 'reverse') {
    return { linearMps: -speeds.linear, angularRadps: 0 };
  }
  if (direction === 'left') {
    return { linearMps: 0, angularRadps: speeds.angular };
  }
  if (direction === 'right') {
    return { linearMps: 0, angularRadps: -speeds.angular };
  }
  return { linearMps: 0, angularRadps: 0 };
}

function keyToDirection(key) {
  return KEY_DIRECTION_MAP[key] || null;
}

function isTextInputTarget(target) {
  if (!target) {
    return false;
  }
  const tag = typeof target.tagName === 'string' ? target.tagName.toUpperCase() : '';
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(target.isContentEditable);
}

class ManualDriveController {
  constructor({ sendFrame, timers = globalThis, onUiChange = null } = {}) {
    this._sendFrame = sendFrame;
    this._timers = timers;
    this._onUiChange = onUiChange;
    this._isControlling = false;
    this._controlEpoch = 0;
    this._seq = 0;
    this._driveEnabled = false;
    this._stopEnabled = false;
    this._speedPreset = 'slow';
    this._heldSources = new Map();
    this._suppressedSources = new Set();
    this._activeDirection = null;
    this._inConflict = false;
    this._driveTimer = null;
    this._sessionTimer = null;
  }

  _notifyUi() {
    if (typeof this._onUiChange === 'function') {
      this._onUiChange(this.getUiState());
    }
  }

  getUiState() {
    return {
      activeDirection: this._activeDirection,
      inConflict: this._inConflict,
    };
  }

  isHolding() {
    return this._activeDirection !== null || this._heldSources.size > 0;
  }

  _nextSeq() {
    this._seq += 1;
    return this._seq;
  }

  _stopDriveTimer() {
    if (this._driveTimer !== null) {
      this._timers.clearInterval(this._driveTimer);
      this._driveTimer = null;
    }
  }

  _stopSessionTimer() {
    if (this._sessionTimer !== null) {
      this._timers.clearInterval(this._sessionTimer);
      this._sessionTimer = null;
    }
  }

  _ensureSessionTimer() {
    if (this._sessionTimer === null) {
      this._sessionTimer = this._timers.setInterval(() => {
        if (this._isControlling && this._controlEpoch > 0) {
          this._sendFrame({
            type: 'session_heartbeat',
            controlEpoch: this._controlEpoch,
          });
        }
      }, SESSION_HEARTBEAT_MS);
    }
  }

  _emitDriveHold(direction) {
    if (!this._driveEnabled || this._controlEpoch <= 0) {
      return;
    }
    const { linearMps, angularRadps } = directionToVelocity(direction, this._speedPreset);
    this._sendFrame({
      type: 'drive_hold',
      controlEpoch: this._controlEpoch,
      seq: this._nextSeq(),
      linearMps,
      angularRadps,
    });
  }

  _emitDriveStop(reason) {
    if (this._controlEpoch <= 0) {
      return;
    }
    const safeReason = VALID_DRIVE_STOP_REASONS.has(reason) ? reason : 'stop_button';
    this._sendFrame({
      type: 'drive_stop',
      controlEpoch: this._controlEpoch,
      seq: this._nextSeq(),
      reason: safeReason,
    });
  }

  syncFromDerived(derived) {
    const nextEpoch = derived.controlEpoch || 0;
    if (nextEpoch !== this._controlEpoch) {
      this._seq = 0;
    }
    const wasDriveEnabled = this._driveEnabled;
    this._isControlling = Boolean(derived.isControlling);
    this._controlEpoch = nextEpoch;
    this._driveEnabled = Boolean(derived.manualControls?.driveEnabled);
    this._stopEnabled = Boolean(derived.manualControls?.stopEnabled);
    this._speedPreset = derived.manualControls?.speedPreset === 'normal' ? 'normal' : 'slow';

    if (this._isControlling && this._controlEpoch > 0) {
      this._ensureSessionTimer();
    } else {
      this._stopSessionTimer();
    }

    if (wasDriveEnabled && !this._driveEnabled) {
      if (this._activeDirection !== null && this._stopEnabled) {
        this.triggerStop('release', { forceEmit: true });
      } else {
        this._stopDriveTimer();
        this._activeDirection = null;
        this._inConflict = false;
        this._heldSources.clear();
        this._suppressedSources.clear();
        this._notifyUi();
      }
    }
  }

  startHold(sourceId, direction) {
    if (!this._driveEnabled || !VALID_DIRECTIONS.has(direction)) {
      return false;
    }
    this._suppressedSources.delete(sourceId);
    this._heldSources.set(sourceId, direction);
    this._reconcileHold('release');
    return true;
  }

  endHold(sourceId) {
    this._suppressedSources.delete(sourceId);
    if (!this._heldSources.delete(sourceId)) {
      return false;
    }
    this._reconcileHold('release');
    return true;
  }

  _reconcileHold(stopReason) {
    const activeDirections = new Set();
    for (const [sourceId, dir] of this._heldSources.entries()) {
      if (!this._suppressedSources.has(sourceId)) {
        activeDirections.add(dir);
      }
    }

    if (activeDirections.size === 0) {
      const wasActive = this._activeDirection !== null;
      this._activeDirection = null;
      this._inConflict = false;
      this._stopDriveTimer();
      if (wasActive) {
        this._emitDriveStop(stopReason);
      }
      this._notifyUi();
      return;
    }

    if (activeDirections.size >= 2) {
      const shouldEmit = this._activeDirection !== null || !this._inConflict;
      this._activeDirection = null;
      this._inConflict = true;
      this._stopDriveTimer();
      if (shouldEmit) {
        this._emitDriveStop('conflict');
      }
      this._notifyUi();
      return;
    }

    const [dir] = activeDirections;
    this._inConflict = false;
    if (this._activeDirection !== dir) {
      this._activeDirection = dir;
      this._stopDriveTimer();
      this._emitDriveHold(dir);
      this._driveTimer = this._timers.setInterval(() => {
        if (this._activeDirection && this._driveEnabled) {
          this._emitDriveHold(this._activeDirection);
        }
      }, DRIVE_HEARTBEAT_MS);
      this._notifyUi();
    }
  }

  triggerStop(reason, { forceEmit = false } = {}) {
    const safeReason = VALID_DRIVE_STOP_REASONS.has(reason) ? reason : 'stop_button';
    const wasActive = this._activeDirection !== null;
    const clearHolds =
      safeReason === 'blur' ||
      safeReason === 'visibility' ||
      safeReason === 'pagehide' ||
      safeReason === 'demoted';

    for (const sourceId of this._heldSources.keys()) {
      this._suppressedSources.add(sourceId);
    }
    if (clearHolds) {
      this._heldSources.clear();
    }

    this._activeDirection = null;
    this._inConflict = false;
    this._stopDriveTimer();

    const shouldEmit =
      this._controlEpoch > 0 &&
      (wasActive ||
        forceEmit ||
        ((safeReason === 'stop_button' || safeReason === 'spacebar') && this._stopEnabled));
    if (shouldEmit) {
      this._emitDriveStop(safeReason);
    }
    this._notifyUi();
  }

  handleKeyDown(event) {
    if (!event || isTextInputTarget(event.target)) {
      return false;
    }
    if (event.code === 'Space' || event.key === ' ') {
      if (!this._stopEnabled) {
        return false;
      }
      if (typeof event.preventDefault === 'function') {
        event.preventDefault();
      }
      this.triggerStop('spacebar', { forceEmit: true });
      return true;
    }
    const dir = keyToDirection(event.key);
    if (!dir || !this._driveEnabled) {
      return false;
    }
    if (typeof event.preventDefault === 'function') {
      event.preventDefault();
    }
    if (event.repeat) {
      return true;
    }
    this.startHold(`key:${dir}`, dir);
    return true;
  }

  handleKeyUp(event) {
    if (!event) {
      return false;
    }
    const dir = keyToDirection(event.key);
    if (!dir) {
      return false;
    }
    return this.endHold(`key:${dir}`);
  }

  destroy() {
    this._stopDriveTimer();
    this._stopSessionTimer();
    this._heldSources.clear();
    this._suppressedSources.clear();
    this._activeDirection = null;
    this._inConflict = false;
  }
}

// --- renderer.js ---

const COLOR_UNKNOWN = [22, 29, 39, 255];
const COLOR_FREE = [39, 52, 71, 255];
const COLOR_OCCUPIED = [240, 246, 252, 255];

function rasterizeOccupancyToRgba(cells, width, height, outRgba) {
  for (let row = 0; row < height; row += 1) {
    const srcRowOffset = row * width;
    const dstRowOffset = (height - 1 - row) * width * 4;
    for (let col = 0; col < width; col += 1) {
      const val = cells[srcRowOffset + col];
      let rgba = COLOR_UNKNOWN;
      if (val === 0) {
        rgba = COLOR_FREE;
      } else if (val === 100) {
        rgba = COLOR_OCCUPIED;
      }
      const p = dstRowOffset + col * 4;
      outRgba[p] = rgba[0];
      outRgba[p + 1] = rgba[1];
      outRgba[p + 2] = rgba[2];
      outRgba[p + 3] = rgba[3];
    }
  }
  return outRgba;
}

function formatTelemetryHud(status, derived) {
  if (!status) {
    return {
      x: 'n/a',
      y: 'n/a',
      yaw: 'n/a',
      v: 'n/a',
      w: 'n/a',
      freshness: 'Waiting for telemetry',
      stale: false,
    };
  }
  const hasPose = Boolean(status.poseValid && status.pose);
  const x = hasPose ? `${status.pose.x.toFixed(2)} m` : 'n/a';
  const y = hasPose ? `${status.pose.y.toFixed(2)} m` : 'n/a';
  const yaw = hasPose ? `${((status.pose.yaw * 180) / Math.PI).toFixed(1)} deg` : 'n/a';
  const v = status.linearVelocityMps !== null ? `${status.linearVelocityMps.toFixed(2)} m/s` : 'n/a';
  const w = status.angularVelocityRadps !== null ? `${status.angularVelocityRadps.toFixed(2)} rad/s` : 'n/a';

  let freshness = 'Live telemetry';
  let stale = false;
  if (derived.poseStale && derived.effectivePoseAgeMs !== null) {
    freshness = `Pose updated ${(derived.effectivePoseAgeMs / 1000).toFixed(1)}s ago`;
    stale = true;
  } else if (derived.mapStale && derived.effectiveMapAgeMs !== null) {
    freshness = `Map updated ${(derived.effectiveMapAgeMs / 1000).toFixed(1)}s ago`;
    stale = true;
  } else if (!status.poseValid) {
    freshness = 'Pose unavailable';
    stale = true;
  }
  return { x, y, yaw, v, w, freshness, stale };
}

function setBadge(badgeEl, textEl, label, tone) {
  textEl.textContent = label;
  badgeEl.classList.remove('badge-neutral', 'badge-ok', 'badge-info', 'badge-warn', 'badge-error');
  badgeEl.classList.add(`badge-${tone}`);
}

function setVisible(el, visible) {
  el.classList.toggle('is-hidden', !visible);
}

class UiRenderer {
  constructor({
    doc,
    camera,
    canvasFactory,
    scheduleFrame,
  }) {
    this._doc = doc;
    this._camera = camera;
    this._canvasFactory = canvasFactory || (() => this._doc.createElement('canvas'));
    this._scheduleFrame = scheduleFrame || ((fn) => globalThis.requestAnimationFrame(fn));
    this._offscreenCanvas = null;
    this._cachedMapRef = null;
    this._cachedMapRevision = -1;
    this._frameQueued = false;
    this._latestSnapshot = null;
    this._el = this._bindElements();
  }

  _bindElements() {
    const ids = [
      'badge-connection',
      'badge-connection-text',
      'badge-map-state',
      'badge-map-state-text',
      'badge-mode',
      'badge-mode-text',
      'badge-ownership',
      'badge-ownership-text',
      'badge-pose',
      'badge-pose-text',
      'inhibit-banner',
      'inhibit-banner-text',
      'btn-clear-inhibit',
      'map-canvas',
      'map-overlay-loading',
      'map-overlay-empty',
      'map-overlay-error',
      'map-overlay-error-text',
      'hud-x',
      'hud-y',
      'hud-yaw',
      'hud-v',
      'hud-w',
      'hud-freshness',
      'ownership-summary',
      'btn-take-control',
      'btn-release-control',
      'session-summary',
      'btn-stop-mapping',
      'btn-pausing',
      'btn-switching',
      'btn-switch-manual',
      'btn-resume-mapping',
      'btn-switch-auto',
      'btn-speed-slow',
      'btn-speed-normal',
      'btn-drive-forward',
      'btn-drive-left',
      'btn-drive-right',
      'btn-drive-reverse',
      'drive-conflict-note',
      'btn-stop-drive',
    ];
    const map = {};
    for (const id of ids) {
      map[id] = this._doc.getElementById(id);
    }
    return map;
  }

  render(state, derived, driveUi = { activeDirection: null, inConflict: false }) {
    this._renderBadges(state, derived);
    this._renderBanner(derived.banner, state);
    this._renderMapOverlays(state, derived);
    this._renderHud(state.status, derived);
    this._renderOwnership(state.status, derived);
    this._renderSessionControls(state.status, derived.sessionControls);
    this._renderManualControls(derived.manualControls, driveUi);

    this._latestSnapshot = { state, derived };
    this.requestCanvasRedraw();
  }

  requestCanvasRedraw() {
    if (this._frameQueued || !this._latestSnapshot) {
      return;
    }
    this._frameQueued = true;
    this._scheduleFrame(() => {
      this._frameQueued = false;
      if (this._latestSnapshot) {
        this._drawCanvas(this._latestSnapshot.state);
      }
    });
  }

  _renderBadges(state, derived) {
    const conn = state.connectionState;
    if (conn === 'connected' && !state.apiIncompatible) {
      setBadge(this._el['badge-connection'], this._el['badge-connection-text'], 'Connected', 'ok');
    } else if (conn === 'reconnecting') {
      setBadge(this._el['badge-connection'], this._el['badge-connection-text'], 'Reconnecting', 'error');
    } else if (conn === 'disconnected' || state.apiIncompatible) {
      setBadge(this._el['badge-connection'], this._el['badge-connection-text'], 'Disconnected', 'error');
    } else {
      setBadge(this._el['badge-connection'], this._el['badge-connection-text'], 'Connecting', 'neutral');
    }

    const cls = state.status?.mapClassification || 'none';
    if (cls === 'known') {
      setBadge(this._el['badge-map-state'], this._el['badge-map-state-text'], 'Known Map', 'info');
    } else if (cls === 'discovering') {
      setBadge(
        this._el['badge-map-state'],
        this._el['badge-map-state-text'],
        derived.mapStale ? 'Discovering Map (Stale)' : 'Discovering Map',
        derived.mapStale ? 'warn' : 'info'
      );
    } else {
      setBadge(this._el['badge-map-state'], this._el['badge-map-state-text'], 'No Map Loaded', 'neutral');
    }

    const mode = state.status?.robotMode || 'autonomous';
    if (mode === 'manual') {
      setBadge(this._el['badge-mode'], this._el['badge-mode-text'], 'Manual', 'warn');
    } else {
      setBadge(this._el['badge-mode'], this._el['badge-mode-text'], 'Autonomous', 'info');
    }

    if (derived.isControlling) {
      setBadge(this._el['badge-ownership'], this._el['badge-ownership-text'], 'Controlling', 'ok');
    } else if (state.status?.ownershipState === 'controlled_elsewhere') {
      setBadge(
        this._el['badge-ownership'],
        this._el['badge-ownership-text'],
        'Read-Only · Controlled Elsewhere',
        'warn'
      );
    } else {
      setBadge(
        this._el['badge-ownership'],
        this._el['badge-ownership-text'],
        'Read-Only · No Active Controller',
        'neutral'
      );
    }

    if (state.status?.poseValid && !derived.poseStale) {
      setBadge(this._el['badge-pose'], this._el['badge-pose-text'], 'Localized', 'ok');
    } else if (state.status?.poseValid && derived.poseStale) {
      setBadge(this._el['badge-pose'], this._el['badge-pose-text'], 'Pose Stale', 'warn');
    } else {
      setBadge(this._el['badge-pose'], this._el['badge-pose-text'], 'Pose Unavailable', 'error');
    }
  }

  _renderBanner(banner, state) {
    const el = this._el['inhibit-banner'];
    const textEl = this._el['inhibit-banner-text'];
    const clearBtn = this._el['btn-clear-inhibit'];
    if (!banner) {
      setVisible(el, false);
      setVisible(clearBtn, false);
      textEl.textContent = '';
      return;
    }
    setVisible(el, true);
    const canClear = banner.kind === 'host_inhibit' && state?.status?.ownershipState !== 'controlled_elsewhere';
    setVisible(clearBtn, canClear);
    el.setAttribute('role', banner.role);
    el.setAttribute('aria-live', banner.ariaLive);
    el.classList.toggle('inhibit-banner-error', banner.severity === 'error');
    el.classList.toggle('inhibit-banner-warning', banner.severity !== 'error');
    textEl.textContent = banner.message;
  }

  _renderMapOverlays(state, derived) {
    setVisible(this._el['map-overlay-loading'], derived.mapViewMode === 'loading');
    setVisible(this._el['map-overlay-empty'], derived.mapViewMode === 'empty');
    setVisible(this._el['map-overlay-error'], derived.mapViewMode === 'error');
    if (derived.mapViewMode === 'error') {
      this._el['map-overlay-error-text'].textContent =
        state.mapError || state.backendError || state.apiErrorMessage || 'Unable to load map data.';
    }
  }

  _renderHud(status, derived) {
    const hud = formatTelemetryHud(status, derived);
    this._el['hud-x'].textContent = hud.x;
    this._el['hud-y'].textContent = hud.y;
    this._el['hud-yaw'].textContent = hud.yaw;
    this._el['hud-v'].textContent = hud.v;
    this._el['hud-w'].textContent = hud.w;
    this._el['hud-freshness'].textContent = hud.freshness;
    this._el['hud-freshness'].classList.toggle('hud-freshness-stale', hud.stale);
  }

  _renderOwnership(status, derived) {
    const summary = this._el['ownership-summary'];
    if (derived.isControlling) {
      summary.textContent = 'This tab holds active robot control.';
    } else if (status?.ownershipState === 'controlled_elsewhere') {
      summary.textContent = 'Controlled elsewhere (stop robot to take over).';
    } else {
      summary.textContent = 'Read-Only Viewing — take control to operate.';
    }
    const takeBtn = this._el['btn-take-control'];
    const relBtn = this._el['btn-release-control'];
    setVisible(takeBtn, !derived.isControlling);
    setVisible(relBtn, derived.isControlling);
    takeBtn.disabled = !derived.isConnected;
    relBtn.disabled = !derived.isControlling;
  }

  _renderSessionControls(status, sc) {
    this._el['session-summary'].textContent = status
      ? `Mode: ${status.robotMode} | Mapping: ${status.mappingPhase}`
      : 'Waiting for robot state';
    const stopMapBtn = this._el['btn-stop-mapping'];
    const switchManualBtn = this._el['btn-switch-manual'];
    const hadStopFocus = this._doc.activeElement === stopMapBtn;

    setVisible(stopMapBtn, sc.showStopMapping);
    stopMapBtn.disabled = !sc.stopMappingEnabled;

    setVisible(this._el['btn-pausing'], sc.showPausing);
    setVisible(this._el['btn-switching'], sc.showSwitching);

    setVisible(switchManualBtn, sc.showSwitchToManual);
    switchManualBtn.disabled = !sc.switchToManualEnabled;

    setVisible(this._el['btn-resume-mapping'], sc.showResumeMapping);
    this._el['btn-resume-mapping'].disabled = !sc.resumeMappingEnabled;

    setVisible(this._el['btn-switch-auto'], sc.showSwitchToAuto);
    this._el['btn-switch-auto'].disabled = !sc.switchToAutoEnabled;

    if (hadStopFocus && !sc.showStopMapping && sc.showSwitchToManual) {
      switchManualBtn.focus();
    }
  }

  _renderManualControls(mc, driveUi) {
    const slowBtn = this._el['btn-speed-slow'];
    const normalBtn = this._el['btn-speed-normal'];
    slowBtn.disabled = !mc.speedPresetEnabled;
    slowBtn.setAttribute('aria-pressed', mc.speedPreset === 'slow' ? 'true' : 'false');
    normalBtn.disabled = !mc.speedPresetEnabled;
    normalBtn.setAttribute('aria-pressed', mc.speedPreset === 'normal' ? 'true' : 'false');

    const dirMap = [
      ['forward', this._el['btn-drive-forward']],
      ['left', this._el['btn-drive-left']],
      ['right', this._el['btn-drive-right']],
      ['reverse', this._el['btn-drive-reverse']],
    ];
    for (const [dir, btn] of dirMap) {
      btn.disabled = !mc.driveEnabled;
      btn.classList.toggle('is-active', driveUi.activeDirection === dir);
    }

    this._el['drive-conflict-note'].textContent = driveUi.inConflict
      ? 'Conflicting directions held — robot commanded to stop (0.0 m/s).'
      : 'Hold a direction button or W/A/S/D / Arrow keys while in Manual mode.';

    this._el['btn-stop-drive'].disabled = !mc.stopEnabled;
  }

  _ensureOffscreenMap(map) {
    if (this._cachedMapRef === map && this._cachedMapRevision === map.mapRevision && this._offscreenCanvas) {
      return this._offscreenCanvas;
    }
    const offscreen = this._offscreenCanvas || this._canvasFactory();
    offscreen.width = map.width;
    offscreen.height = map.height;
    const octx = offscreen.getContext('2d');
    const imgData = octx.createImageData(map.width, map.height);
    rasterizeOccupancyToRgba(map.cells, map.width, map.height, imgData.data);
    octx.putImageData(imgData, 0, 0);
    this._offscreenCanvas = offscreen;
    this._cachedMapRef = map;
    this._cachedMapRevision = map.mapRevision;
    return offscreen;
  }

  _drawCanvas(state) {
    const canvas = this._el['map-canvas'];
    if (!canvas) {
      return;
    }
    const width = canvas.clientWidth || canvas.width || 640;
    const height = canvas.clientHeight || canvas.height || 480;
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      return;
    }

    ctx.fillStyle = '#0B1017';
    ctx.fillRect(0, 0, width, height);

    if (state.map) {
      const offscreen = this._ensureOffscreenMap(state.map);
      const originPx = worldToCanvas(
        state.map.origin.x,
        state.map.origin.y,
        this._camera,
        width,
        height
      );
      const scale = state.map.resolution * this._camera.pixelsPerMeter;
      ctx.save();
      ctx.translate(originPx.x, originPx.y);
      ctx.rotate(-state.map.origin.yaw);
      ctx.scale(scale, scale);
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(offscreen, 0, -state.map.height);
      ctx.restore();
    }

    const pose = state.status?.poseValid ? state.status.pose : state.lastValidPose;
    const isGhost = Boolean(!state.status?.poseValid && state.lastValidPose);
    if (pose) {
      const pos = worldToCanvas(pose.x, pose.y, this._camera, width, height);
      ctx.save();
      ctx.translate(pos.x, pos.y);
      ctx.rotate(robotHeadingCanvasAngle(pose.yaw));
      ctx.beginPath();
      ctx.arc(0, 0, 10, 0, Math.PI * 2);
      if (isGhost) {
        ctx.setLineDash([4, 3]);
        ctx.strokeStyle = '#9FB0C4';
        ctx.lineWidth = 2;
        ctx.stroke();
      } else {
        ctx.fillStyle = '#38BDF8';
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(8, 0);
        ctx.lineTo(-4, -5);
        ctx.lineTo(-2, 0);
        ctx.lineTo(-4, 5);
        ctx.closePath();
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
      }
      ctx.restore();
    }
  }
}

// --- app.js ---

const FRESHNESS_TICK_MS = 250;
const SNAPSHOT_FALLBACK_DELAY_MS = 1000;

class WebControlApp {
  constructor({
    win = globalThis.window,
    doc = globalThis.document,
    WebSocketCtor = globalThis.WebSocket,
    fetchFn = globalThis.fetch,
    timers = globalThis,
    clock = () => performance.now(),
    random = Math.random,
    canvasFactory = null,
    scheduleFrame = null,
  } = {}) {
    this._win = win;
    this._doc = doc;
    this._WebSocketCtor = WebSocketCtor;
    this._fetchFn = fetchFn;
    this._timers = timers;
    this._store = new AppStore({ clock, random });
    this._camera = new ViewportCamera();
    this._renderer = new UiRenderer({
      doc: this._doc,
      camera: this._camera,
      canvasFactory,
      scheduleFrame: scheduleFrame || undefined,
    });
    this._drive = new ManualDriveController({
      sendFrame: (payload) => this.sendFrame(payload),
      timers: this._timers,
      onUiChange: () => this._renderNow(),
    });

    this._ws = null;
    this._destroyed = false;
    this._requestSeq = 0;
    this._reconnectTimer = null;
    this._snapshotTimer = null;
    this._freshnessTimer = null;
    this._cleanups = [];
    this._dragState = null;
    this._activePointers = new Map();
    this._lastPinchDist = null;
  }

  _nextRequestId() {
    this._requestSeq += 1;
    return `req-${this._requestSeq}`;
  }

  _renderNow() {
    const state = this._store.getState();
    const derived = this._store.getDerivedState();
    this._renderer.render(state, derived, this._drive.getUiState());
  }

  start() {
    const unsubscribe = this._store.subscribe((state, derived) => {
      this._camera.updateFromPose(state.status?.pose || null, Boolean(state.status?.poseValid));
      this._drive.syncFromDerived(derived);
      this._renderer.render(state, derived, this._drive.getUiState());
    });
    this._cleanups.push(unsubscribe);

    this._bindDomEvents();
    this._renderNow();

    this._freshnessTimer = this._timers.setInterval(() => {
      this._store.tickFreshness();
    }, FRESHNESS_TICK_MS);

    this._snapshotTimer = this._timers.setTimeout(() => {
      this._snapshotTimer = null;
      if (!this._destroyed && this._store.getState().connectionState !== 'connected') {
        void this._fetchSnapshotFallback();
      }
    }, SNAPSHOT_FALLBACK_DELAY_MS);

    this._connectWebSocket();
  }

  sendFrame(payload) {
    if (!this._ws || this._ws.readyState !== 1) {
      return false;
    }
    const encoded = encodeClientFrame(payload);
    if (!encoded.ok) {
      return false;
    }
    this._ws.send(encoded.text);
    return true;
  }

  _connectWebSocket() {
    if (this._destroyed || !this._WebSocketCtor) {
      return;
    }
    this._store.onSocketOpening();
    const url = buildWsUrl(this._win.location);
    const ws = new this._WebSocketCtor(url);
    this._ws = ws;

    ws.onopen = () => {
      if (this._snapshotTimer !== null) {
        this._timers.clearTimeout(this._snapshotTimer);
        this._snapshotTimer = null;
      }
    };
    ws.onmessage = (event) => {
      this._handleInbound(event?.data);
    };
    ws.onerror = () => {};
    ws.onclose = () => {
      if (this._destroyed || this._ws !== ws) {
        return;
      }
      this._drive.destroy();
      const delayMs = this._store.onDisconnect();
      if (!this._store.getState().apiIncompatible) {
        this._reconnectTimer = this._timers.setTimeout(() => {
          this._reconnectTimer = null;
          this._connectWebSocket();
        }, delayMs);
      }
    };
  }

  async _fetchSnapshotFallback() {
    if (!this._fetchFn || this._destroyed) {
      return;
    }
    try {
      const url = buildSnapshotUrl(this._win.location);
      const response = await this._fetchFn(url, { cache: 'no-store' });
      const body = await response.json();
      if (response.ok) {
        this._store.onSnapshotFallback({ ok: true, data: body });
      } else {
        const msg = body?.error?.message || body?.message || 'Robot host runtime is temporarily unavailable.';
        this._store.onSnapshotFallback({ ok: false, statusCode: response.status, message: msg });
      }
    } catch {
      this._store.onSnapshotFallback({
        ok: false,
        statusCode: 503,
        message: 'Robot host runtime is temporarily unavailable.',
      });
    }
  }

  _handleInbound(rawData) {
    const parsed = validateInboundRaw(rawData);
    if (!parsed.ok) {
      return;
    }
    const frame = parsed.frame;
    if (frame.type === 'welcome') {
      if (!this._store.onWelcome(frame).ok && this._ws) {
        this._ws.close();
      }
    } else if (frame.type === 'status') {
      this._store.onStatus(frame.data);
    } else if (frame.type === 'map') {
      this._store.onMap(frame.data);
    } else if (frame.type === 'command_result') {
      this._store.onCommandResult(frame);
    } else if (frame.type === 'control_demoted') {
      if (this._drive.isHolding()) {
        this._drive.triggerStop('demoted', { forceEmit: true });
      }
      this._store.onControlDemoted(frame);
    }
  }

  _sendControlAction(buildPayload) {
    const { controlEpoch, isControlling } = this._store.getDerivedState();
    if (!isControlling) return false;
    return this.sendFrame(buildPayload(controlEpoch));
  }

  _on(target, type, handler) {
    target.addEventListener(type, handler);
    this._cleanups.push(() => target.removeEventListener(type, handler));
  }

  _bindDomEvents() {
    const byId = (id) => this._doc.getElementById(id);

    this._on(byId('btn-clear-inhibit'), 'click', () => {
      this.sendFrame({ type: 'clear_inhibit', requestId: this._nextRequestId() });
    });

    this._on(byId('btn-take-control'), 'click', () => {
      this.sendFrame({ type: 'take_control', requestId: this._nextRequestId() });
    });

    this._on(byId('btn-release-control'), 'click', () => {
      this._sendControlAction((controlEpoch) => {
        if (this._drive.isHolding()) {
          this._drive.triggerStop('release', { forceEmit: true });
        }
        return { type: 'release_control', requestId: this._nextRequestId(), controlEpoch };
      });
    });

    this._on(byId('btn-stop-mapping'), 'click', () => {
      this._sendControlAction((controlEpoch) => ({
        type: 'stop_mapping',
        requestId: this._nextRequestId(),
        controlEpoch,
      }));
    });

    this._on(byId('btn-resume-mapping'), 'click', () => {
      this._sendControlAction((controlEpoch) => ({
        type: 'resume_mapping',
        requestId: this._nextRequestId(),
        controlEpoch,
      }));
    });

    this._on(byId('btn-switch-manual'), 'click', () => {
      this._sendControlAction((controlEpoch) => ({
        type: 'switch_mode',
        requestId: this._nextRequestId(),
        controlEpoch,
        targetMode: 'manual',
      }));
    });

    this._on(byId('btn-switch-auto'), 'click', () => {
      this._sendControlAction((controlEpoch) => ({
        type: 'switch_mode',
        requestId: this._nextRequestId(),
        controlEpoch,
        targetMode: 'autonomous',
      }));
    });

    for (const [id, preset] of [
      ['btn-speed-slow', 'slow'],
      ['btn-speed-normal', 'normal'],
    ]) {
      this._on(byId(id), 'click', () => {
        const { controlEpoch, manualControls } = this._store.getDerivedState();
        if (!manualControls.speedPresetEnabled) return;
        this._store.setOptimisticSpeedPreset(preset);
        this.sendFrame({
          type: 'set_speed_preset',
          requestId: this._nextRequestId(),
          controlEpoch,
          preset,
        });
      });
    }

    this._on(byId('btn-stop-drive'), 'click', () => {
      this._drive.triggerStop('stop_button', { forceEmit: true });
    });

    const dpadButtons = [
      ['btn-drive-forward', 'forward'],
      ['btn-drive-reverse', 'reverse'],
      ['btn-drive-left', 'left'],
      ['btn-drive-right', 'right'],
    ];
    for (const [id, dir] of dpadButtons) {
      const btn = byId(id);
      const sourceId = `pad:${dir}`;
      this._on(btn, 'pointerdown', (e) => {
        e.preventDefault();
        if (btn.setPointerCapture && Number.isInteger(e.pointerId)) {
          btn.setPointerCapture(e.pointerId);
        }
        this._drive.startHold(sourceId, dir);
      });
      for (const endEvt of ['pointerup', 'pointercancel', 'lostpointercapture']) {
        this._on(btn, endEvt, () => {
          this._drive.endHold(sourceId);
        });
      }
    }

    this._on(byId('btn-zoom-in'), 'click', () => {
      this._camera.zoomIn();
      this._renderer.requestCanvasRedraw();
    });
    this._on(byId('btn-zoom-out'), 'click', () => {
      this._camera.zoomOut();
      this._renderer.requestCanvasRedraw();
    });
    this._on(byId('btn-recenter'), 'click', () => {
      const state = this._store.getState();
      const canvas = byId('map-canvas');
      this._camera.recenter(
        state.status?.pose || null,
        Boolean(state.status?.poseValid),
        state.map,
        canvas.clientWidth,
        canvas.clientHeight
      );
      this._renderer.requestCanvasRedraw();
    });

    this._bindCanvasCameraGestures(byId('map-canvas'));

    this._on(this._win, 'keydown', (e) => {
      this._drive.handleKeyDown(e);
    });
    this._on(this._win, 'keyup', (e) => {
      this._drive.handleKeyUp(e);
    });
    this._on(this._win, 'blur', () => {
      this._drive.triggerStop('blur');
    });
    this._on(this._doc, 'visibilitychange', () => {
      if (this._doc.visibilityState === 'hidden') {
        this._drive.triggerStop('visibility');
      }
    });
    this._on(this._win, 'pagehide', () => {
      this._drive.triggerStop('pagehide');
    });
    this._on(this._win, 'beforeunload', () => {
      this._drive.triggerStop('pagehide');
    });
    this._on(this._win, 'resize', () => {
      this._renderer.requestCanvasRedraw();
    });
  }

  _bindCanvasCameraGestures(canvas) {
    this._on(canvas, 'pointerdown', (e) => {
      if (canvas.setPointerCapture && Number.isInteger(e.pointerId)) {
        canvas.setPointerCapture(e.pointerId);
      }
      this._activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this._activePointers.size === 1) {
        this._dragState = { lastX: e.clientX, lastY: e.clientY };
      } else {
        this._dragState = null;
        this._lastPinchDist = this._computePinchDistance();
      }
    });

    this._on(canvas, 'pointermove', (e) => {
      if (!this._activePointers.has(e.pointerId)) return;
      this._activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this._activePointers.size === 2) {
        const dist = this._computePinchDistance();
        if (this._lastPinchDist && dist > 0) {
          this._camera.zoomAtFactor(dist / this._lastPinchDist);
          this._renderer.requestCanvasRedraw();
        }
        this._lastPinchDist = dist;
      } else if (this._dragState) {
        const dx = e.clientX - this._dragState.lastX;
        const dy = e.clientY - this._dragState.lastY;
        this._dragState = { lastX: e.clientX, lastY: e.clientY };
        this._camera.panByPixels(dx, dy);
        this._renderer.requestCanvasRedraw();
      }
    });

    for (const endEvt of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      this._on(canvas, endEvt, (e) => {
        this._activePointers.delete(e.pointerId);
        if (this._activePointers.size < 2) {
          this._lastPinchDist = null;
        }
        if (this._activePointers.size === 0) {
          this._dragState = null;
        }
      });
    }

    this._on(canvas, 'wheel', (e) => {
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const factor = e.deltaY < 0 ? 1.15 : 0.87;
      this._camera.zoomAtFactor(
        factor,
        e.clientX - rect.left,
        e.clientY - rect.top,
        canvas.clientWidth,
        canvas.clientHeight
      );
      this._renderer.requestCanvasRedraw();
    });
  }

  _computePinchDistance() {
    const pts = [...this._activePointers.values()];
    return Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
  }

  destroy() {
    this._destroyed = true;
    this._drive.destroy();
    if (this._freshnessTimer !== null) {
      this._timers.clearInterval(this._freshnessTimer);
      this._freshnessTimer = null;
    }
    if (this._snapshotTimer !== null) {
      this._timers.clearTimeout(this._snapshotTimer);
      this._snapshotTimer = null;
    }
    if (this._reconnectTimer !== null) {
      this._timers.clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }
    if (this._ws) {
      try {
        this._ws.close();
      } catch {
        // Ignore close error on teardown
      }
      this._ws = null;
    }
    while (this._cleanups.length > 0) {
      const fn = this._cleanups.pop();
      fn();
    }
  }
}

function bootstrapWebControlApp(env = {}) {
  const app = new WebControlApp(env);
  app.start();
  return app;
}

if (
  typeof window !== 'undefined' &&
  typeof document !== 'undefined' &&
  !window.__AMR_DISABLE_AUTOBOOT__
) {
  bootstrapWebControlApp();
}

})();
