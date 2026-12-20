import { ViewportCamera } from './camera.js';
import { ManualDriveController } from './drive_controller.js';
import {
  buildSnapshotUrl,
  buildWsUrl,
  encodeClientFrame,
  validateInboundRaw,
} from './protocol.js';
import { UiRenderer } from './renderer.js';
import { AppStore } from './store.js';

export const FRESHNESS_TICK_MS = 250;
export const SNAPSHOT_FALLBACK_DELAY_MS = 1000;

export class WebControlApp {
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

export function bootstrapWebControlApp(env = {}) {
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
