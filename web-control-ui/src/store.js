import {
  decodeMapMessage,
  sanitizePlainText,
  validateStatusMessage,
  validateWelcome,
} from './protocol.js';

export const RECONNECT_BASE_MS = 500;
export const RECONNECT_CAP_MS = 5000;
export const DISCONNECTED_AFTER_ATTEMPTS = 3;
export const POSE_STALE_MS = 1000;
export const ACTIVE_MAP_STALE_MS = 3000;
export const DEMOTION_TTL_MS = 8000;

export function computeReconnectDelayMs(attempt, randomFn = Math.random) {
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

export class AppStore {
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
