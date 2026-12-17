import { VALID_DRIVE_STOP_REASONS } from './protocol.js';

export const DRIVE_HEARTBEAT_MS = 100;
export const SESSION_HEARTBEAT_MS = 800;

export const SPEED_PRESETS = {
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

export function directionToVelocity(direction, preset = 'slow') {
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

export function keyToDirection(key) {
  return KEY_DIRECTION_MAP[key] || null;
}

export function isTextInputTarget(target) {
  if (!target) {
    return false;
  }
  const tag = typeof target.tagName === 'string' ? target.tagName.toUpperCase() : '';
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || Boolean(target.isContentEditable);
}

export class ManualDriveController {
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
