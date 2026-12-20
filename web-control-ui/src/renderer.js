import { robotHeadingCanvasAngle, worldToCanvas } from './camera.js';

const COLOR_UNKNOWN = [22, 29, 39, 255];
const COLOR_FREE = [39, 52, 71, 255];
const COLOR_OCCUPIED = [240, 246, 252, 255];

export function rasterizeOccupancyToRgba(cells, width, height, outRgba) {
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

export function formatTelemetryHud(status, derived) {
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

export class UiRenderer {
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
