import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { WebControlApp, bootstrapWebControlApp } from '../src/app.js';
import { ViewportCamera } from '../src/camera.js';
import { UiRenderer, formatTelemetryHud, rasterizeOccupancyToRgba } from '../src/renderer.js';
import { AppStore } from '../src/store.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const UI_ROOT = path.resolve(__dirname, '..');

function makeClassList() {
  const set = new Set();
  return {
    add: (...cls) => cls.forEach((c) => set.add(c)),
    remove: (...cls) => cls.forEach((c) => set.delete(c)),
    toggle: (c, force) => {
      const next = force === undefined ? !set.has(c) : Boolean(force);
      if (next) set.add(c);
      else set.delete(c);
      return next;
    },
    contains: (c) => set.has(c),
  };
}

function makeFakeCanvasContext() {
  const calls = [];
  return {
    calls,
    imageSmoothingEnabled: true,
    fillStyle: '',
    strokeStyle: '',
    lineWidth: 1,
    save() {
      calls.push(['save']);
    },
    restore() {
      calls.push(['restore']);
    },
    translate(x, y) {
      calls.push(['translate', x, y]);
    },
    rotate(a) {
      calls.push(['rotate', a]);
    },
    scale(x, y) {
      calls.push(['scale', x, y]);
    },
    fillRect(x, y, w, h) {
      calls.push(['fillRect', x, y, w, h]);
    },
    beginPath() {
      calls.push(['beginPath']);
    },
    arc(...args) {
      calls.push(['arc', ...args]);
    },
    moveTo(x, y) {
      calls.push(['moveTo', x, y]);
    },
    lineTo(x, y) {
      calls.push(['lineTo', x, y]);
    },
    closePath() {
      calls.push(['closePath']);
    },
    fill() {
      calls.push(['fill']);
    },
    stroke() {
      calls.push(['stroke']);
    },
    setLineDash(dash) {
      calls.push(['setLineDash', dash]);
    },
    createImageData(w, h) {
      return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) };
    },
    putImageData(img, x, y) {
      calls.push(['putImageData', img.width, img.height, x, y]);
    },
    drawImage(src, x, y) {
      calls.push(['drawImage', src.width, src.height, x, y, this.imageSmoothingEnabled]);
    },
  };
}

function makeFakeElement(id, tagName = 'DIV', doc = null) {
  const attrs = new Map();
  const listeners = new Map();
  const ctx = tagName === 'CANVAS' ? makeFakeCanvasContext() : null;
  return {
    id,
    tagName,
    disabled: false,
    hidden: false,
    textContent: '',
    width: 640,
    height: 480,
    clientWidth: 640,
    clientHeight: 480,
    classList: makeClassList(),
    dataset: {},
    setAttribute(k, v) {
      attrs.set(k, String(v));
    },
    getAttribute(k) {
      return attrs.has(k) ? attrs.get(k) : null;
    },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add(fn);
    },
    removeEventListener(type, fn) {
      listeners.get(type)?.delete(fn);
    },
    dispatch(type, event = {}) {
      for (const fn of [...(listeners.get(type) || [])]) {
        fn({ target: this, currentTarget: this, preventDefault() {}, ...event });
      }
    },
    focus() {
      if (doc) doc.activeElement = this;
    },
    getContext() {
      return ctx;
    },
    getBoundingClientRect() {
      return { left: 0, top: 0, width: 640, height: 480 };
    },
    setPointerCapture() {},
    _ctx: ctx,
  };
}

function makeFakeDocument() {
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
    'btn-zoom-in',
    'btn-zoom-out',
    'btn-recenter',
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
  const listeners = new Map();
  const doc = {
    visibilityState: 'visible',
    activeElement: null,
    _elements: new Map(),
    getElementById(id) {
      return this._elements.get(id) || null;
    },
    createElement(tag) {
      return makeFakeElement('', tag.toUpperCase(), doc);
    },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add(fn);
    },
    removeEventListener(type, fn) {
      listeners.get(type)?.delete(fn);
    },
    dispatch(type, event = {}) {
      for (const fn of [...(listeners.get(type) || [])]) {
        fn({ preventDefault() {}, ...event });
      }
    },
  };
  for (const id of ids) {
    const tag = id === 'map-canvas' ? 'CANVAS' : id.startsWith('btn-') ? 'BUTTON' : 'DIV';
    doc._elements.set(id, makeFakeElement(id, tag, doc));
  }
  return doc;
}

function makeFakeWindow() {
  const listeners = new Map();
  return {
    location: { protocol: 'http:', host: '192.168.1.10:8080' },
    devicePixelRatio: 1,
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, new Set());
      listeners.get(type).add(fn);
    },
    removeEventListener(type, fn) {
      listeners.get(type)?.delete(fn);
    },
    dispatch(type, event = {}) {
      for (const fn of [...(listeners.get(type) || [])]) {
        fn({ preventDefault() {}, ...event });
      }
    },
  };
}

function makeFakeTimers() {
  let idSeq = 1;
  const intervals = new Map();
  const timeouts = new Map();
  return {
    setInterval(fn, ms) {
      const id = idSeq++;
      intervals.set(id, { fn, ms });
      return id;
    },
    clearInterval(id) {
      intervals.delete(id);
    },
    setTimeout(fn, ms) {
      const id = idSeq++;
      timeouts.set(id, { fn, ms });
      return id;
    },
    clearTimeout(id) {
      timeouts.delete(id);
    },
    runTimeouts() {
      const list = [...timeouts.entries()];
      timeouts.clear();
      for (const [, entry] of list) entry.fn();
    },
    runIntervals(ms) {
      for (const entry of [...intervals.values()]) {
        if (entry.ms === ms) entry.fn();
      }
    },
    activeCount() {
      return intervals.size + timeouts.size;
    },
  };
}

function makeRleRuns(runs) {
  const buf = Buffer.alloc(runs.length * 3);
  let offset = 0;
  for (const [count, val] of runs) {
    buf.writeUInt16LE(count, offset);
    buf.writeInt8(val, offset + 2);
    offset += 3;
  }
  return buf.toString('base64');
}

function makeStatus(overrides = {}) {
  return {
    snapshotSeq: 1,
    profile: 'simulation',
    robotMode: 'autonomous',
    gateTransitionState: 'idle',
    mappingPhase: 'running',
    mapClassification: 'discovering',
    canResumeMapping: false,
    ownershipState: 'no_controller',
    controlEpoch: 0,
    holderSessionId: null,
    pose: { x: 1.25, y: -0.5, yaw: Math.PI / 2 },
    poseValid: true,
    linearVelocityMps: 0.1,
    angularVelocityRadps: -0.2,
    stationary: false,
    speedPreset: 'slow',
    poseAgeMs: 80,
    mapAgeMs: 120,
    driveInhibited: false,
    activeInhibitCode: null,
    activeInhibitMessage: null,
    ...overrides,
  };
}

test('rasterizeOccupancyToRgba flips Y and rasterizes 400x400 grid within 16 ms budget', () => {
  const width = 400;
  const height = 400;
  const cells = new Int8Array(width * height);
  cells.fill(-1);
  cells[0] = 100; // bottom-left cell (row 0, col 0) -> bottom pixel row (height - 1)
  cells[(height - 1) * width] = 0; // top-left cell -> pixel row 0

  const rgba = new Uint8ClampedArray(width * height * 4);
  // Warm up V8 JIT before measuring steady-state frame rasterization under coverage instrumentation.
  rasterizeOccupancyToRgba(cells, width, height, rgba);
  const start = performance.now();
  rasterizeOccupancyToRgba(cells, width, height, rgba);
  const elapsedMs = performance.now() - start;

  assert.ok(elapsedMs <= 16, `400x400 rasterization took ${elapsedMs.toFixed(2)} ms (> 16 ms)`);
  // Top pixel row (y=0, col=0) is free (#273447 -> 39, 52, 71)
  assert.deepEqual(Array.from(rgba.slice(0, 4)), [39, 52, 71, 255]);
  // Bottom pixel row (y=height-1, col=0) is occupied wall (#F0F6FC -> 240, 246, 252)
  const bottomIdx = (height - 1) * width * 4;
  assert.deepEqual(Array.from(rgba.slice(bottomIdx, bottomIdx + 4)), [240, 246, 252, 255]);
});

test('UiRenderer renders 5 badges, XSS-safe textContent, focus transfer, and crisp drawImage(0, -height)', () => {
  const doc = makeFakeDocument();
  const camera = new ViewportCamera();
  const store = new AppStore({ clock: () => 1000 });
  const renderer = new UiRenderer({
    doc,
    camera,
    canvasFactory: () => makeFakeElement('offscreen', 'CANVAS', doc),
    scheduleFrame: (fn) => fn(),
  });

  store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 3,
      mappingPhase: 'running',
      activeInhibitMessage: '<script>alert(1)</script> Watch out',
    })
  );
  store.onMap({
    mapRevision: 2,
    mapId: 'sim',
    mapClassification: 'discovering',
    frameId: 'map',
    width: 4,
    height: 3,
    resolution: 0.05,
    origin: { x: 0, y: 0, yaw: 0 },
    encoding: 'rle-u16le-i8-base64',
    occupancyRleBase64: makeRleRuns([[12, 0]]),
  });

  renderer.render(store.getState(), store.getDerivedState(), { activeDirection: null, inConflict: false });

  assert.equal(doc.getElementById('badge-connection-text').textContent, 'Connected');
  assert.equal(doc.getElementById('badge-map-state-text').textContent, 'Discovering Map');
  assert.equal(doc.getElementById('badge-mode-text').textContent, 'Autonomous');
  assert.equal(doc.getElementById('badge-ownership-text').textContent, 'Controlling');
  assert.equal(doc.getElementById('badge-pose-text').textContent, 'Localized');

  // XSS neutralized cleanly via textContent, role=alert for host inhibit
  assert.equal(doc.getElementById('inhibit-banner').getAttribute('role'), 'alert');
  assert.equal(doc.getElementById('btn-clear-inhibit').classList.contains('is-hidden'), false);
  assert.equal(
    doc.getElementById('inhibit-banner-text').textContent,
    '<script>alert(1)</script> Watch out'
  );
  assert.equal(doc.getElementById('hud-yaw').textContent, '90.0 deg');

  // Verify drawImage(offscreenMap, 0, -height) with imageSmoothingEnabled === false
  const drawCall = doc.getElementById('map-canvas')._ctx.calls.find((c) => c[0] === 'drawImage');
  assert.ok(drawCall);
  assert.equal(drawCall[2], 3);
  assert.equal(drawCall[4], -3);
  assert.equal(drawCall[5], false);

  // Focus handoff: Stop Mapping focused -> transitions to paused -> Switch to Manual receives focus
  doc.getElementById('btn-stop-mapping').focus();
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 3,
      mappingPhase: 'paused',
      canResumeMapping: true,
      poseValid: false,
      pose: null,
    })
  );
  renderer.render(store.getState(), store.getDerivedState(), { activeDirection: null, inConflict: false });
  assert.equal(doc.activeElement, doc.getElementById('btn-switch-manual'));
  assert.equal(doc.getElementById('hud-x').textContent, 'n/a');
  assert.equal(formatTelemetryHud(store.getState().status, store.getDerivedState()).yaw, 'n/a');
});

test('WebControlApp integrates WS, snapshot fallback, gestures, safety stops, and destroy', async () => {
  const doc = makeFakeDocument();
  const win = makeFakeWindow();
  const timers = makeFakeTimers();
  const sockets = [];

  class FakeWebSocket {
    constructor(url) {
      this.url = url;
      this.readyState = 0;
      this.sent = [];
      sockets.push(this);
    }
    send(text) {
      this.sent.push(JSON.parse(text));
    }
    close() {
      this.readyState = 3;
    }
    open() {
      this.readyState = 1;
      this.onopen?.();
    }
    receive(obj) {
      this.onmessage?.({ data: JSON.stringify(obj) });
    }
    drop() {
      this.readyState = 3;
      this.onclose?.();
    }
  }

  let fetchCalls = 0;
  const fetchFn = async () => {
    fetchCalls += 1;
    return {
      ok: false,
      status: 503,
      async json() {
        return { error: { code: 'BACKEND_UNAVAILABLE', message: 'Host runtime unavailable.' } };
      },
    };
  };

  const app = new WebControlApp({
    win,
    doc,
    WebSocketCtor: FakeWebSocket,
    fetchFn,
    timers,
    clock: () => 5000,
    random: () => 0.5,
    canvasFactory: () => makeFakeElement('off', 'CANVAS', doc),
    scheduleFrame: (fn) => fn(),
  });
  app.start();

  // Initial snapshot fallback fires if WS hasn't connected yet
  timers.runTimeouts();
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(fetchCalls, 1);

  const ws = sockets[0];
  assert.equal(ws.url, 'ws://192.168.1.10:8080/ws/v1/session');
  ws.open();
  ws.receive({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-9',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  ws.receive({ type: 'status', data: makeStatus({ ownershipState: 'no_controller' }) });

  // Take Control
  doc.getElementById('btn-take-control').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'take_control');

  // Switch to controlling + running -> Stop Mapping -> Switch to Manual
  ws.receive({ type: 'status', data: makeStatus({ ownershipState: 'controlling', controlEpoch: 5 }) });
  doc.getElementById('btn-stop-mapping').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'stop_mapping');

  ws.receive({
    type: 'status',
    data: makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 5,
      mappingPhase: 'paused',
      canResumeMapping: true,
    }),
  });
  doc.getElementById('btn-resume-mapping').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'resume_mapping');

  doc.getElementById('btn-switch-manual').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'switch_mode');
  assert.equal(ws.sent.at(-1).targetMode, 'manual');

  // Enter manual mode, toggle speed preset, hold D-pad, trigger window.blur stop, release control
  ws.receive({
    type: 'status',
    data: makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 5,
      robotMode: 'manual',
      mappingPhase: 'paused',
    }),
  });
  doc.getElementById('btn-speed-normal').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'set_speed_preset');
  assert.equal(ws.sent.at(-1).preset, 'normal');

  doc.getElementById('btn-drive-forward').dispatch('pointerdown', { pointerId: 1 });
  assert.equal(ws.sent.at(-1).type, 'drive_hold');
  win.dispatch('blur');
  assert.equal(ws.sent.at(-1).type, 'drive_stop');
  assert.equal(ws.sent.at(-1).reason, 'blur');

  // Test STOP button, keyboard hold, visibilitychange, pagehide, beforeunload, control_demoted, map & command_result
  doc.getElementById('btn-stop-drive').dispatch('click');
  assert.equal(ws.sent.at(-1).reason, 'stop_button');

  win.dispatch('keydown', { key: 'w', code: 'KeyW', repeat: false });
  assert.equal(ws.sent.at(-1).type, 'drive_hold');
  doc.visibilityState = 'hidden';
  doc.dispatch('visibilitychange');
  assert.equal(ws.sent.at(-1).reason, 'visibility');
  win.dispatch('keyup', { key: 'w', code: 'KeyW' });

  doc.getElementById('btn-drive-left').dispatch('pointerdown', { pointerId: 2 });
  win.dispatch('pagehide');
  assert.equal(ws.sent.at(-1).reason, 'pagehide');
  doc.getElementById('btn-drive-left').dispatch('pointerup', { pointerId: 2 });

  doc.getElementById('btn-drive-right').dispatch('pointerdown', { pointerId: 3 });
  ws.receive({ type: 'control_demoted', previousEpoch: 5, newEpoch: 6, reason: 'taken_over' });
  assert.equal(ws.sent.at(-1).reason, 'demoted');
  ws.receive({
    type: 'command_result',
    requestId: 'r1',
    action: 'take_control',
    accepted: false,
    code: 'ROBOT_MOVING',
  });
  // Clicking control actions while not controlling is safely ignored
  doc.getElementById('btn-stop-mapping').dispatch('click');
  doc.getElementById('btn-speed-slow').dispatch('click');
  win.dispatch('beforeunload');
  ws.receive({
    type: 'map',
    data: {
      mapRevision: 3,
      mapId: 'sim-map',
      mapClassification: 'known',
      frameId: 'map',
      width: 2,
      height: 2,
      resolution: 0.05,
      origin: { x: 0, y: 0, yaw: 0 },
      encoding: 'rle-u16le-i8-base64',
      occupancyRleBase64: makeRleRuns([[4, 100]]),
    },
  });
  ws.onmessage?.({ data: '{invalid json' });

  // Canvas drag pan, wheel zoom, two-finger pinch, resize, and freshness interval
  const canvas = doc.getElementById('map-canvas');
  canvas.dispatch('pointerdown', { pointerId: 10, clientX: 100, clientY: 100 });
  canvas.dispatch('pointermove', { pointerId: 10, clientX: 130, clientY: 120 });
  canvas.dispatch('pointerdown', { pointerId: 11, clientX: 200, clientY: 120 });
  canvas.dispatch('pointermove', { pointerId: 11, clientX: 260, clientY: 120 });
  canvas.dispatch('pointerup', { pointerId: 11 });
  canvas.dispatch('lostpointercapture', { pointerId: 10 });
  canvas.dispatch('wheel', { clientX: 200, clientY: 150, deltaY: -100 });
  canvas.dispatch('wheel', { clientX: 200, clientY: 150, deltaY: 100 });
  win.dispatch('resize');
  timers.runIntervals(250);

  // Regain control for Switch to Auto & Release Control while holding
  ws.receive({
    type: 'status',
    data: makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 7,
      robotMode: 'manual',
      mappingPhase: 'paused',
    }),
  });
  doc.getElementById('btn-zoom-in').dispatch('click');
  doc.getElementById('btn-zoom-out').dispatch('click');
  doc.getElementById('btn-recenter').dispatch('click');
  doc.getElementById('btn-switch-auto').dispatch('click');
  assert.equal(ws.sent.at(-1).targetMode, 'autonomous');
  doc.getElementById('btn-drive-forward').dispatch('pointerdown', { pointerId: 4 });
  doc.getElementById('btn-release-control').dispatch('click');
  assert.equal(ws.sent.at(-1).type, 'release_control');

  // Disconnect schedules reconnect timer and opens second WebSocket
  ws.drop();
  timers.runTimeouts();
  assert.equal(sockets.length, 2);

  // Verify incompatible welcome closes active WS immediately
  sockets[1].open();
  sockets[1].receive({ type: 'welcome', apiVersion: '9.0.0', clientSessionId: 'bad' });
  assert.equal(sockets[1].readyState, 3);

  app.destroy();
  assert.equal(timers.activeCount(), 0);
});

test('WebControlApp snapshot 200 & network error paths, renderer edge states, and C-PKG-01 manifest', async () => {
  const doc = makeFakeDocument();
  const win = makeFakeWindow();
  const timers = makeFakeTimers();
  class IdleWs {
    constructor() {
      this.readyState = 0;
    }
    close() {}
  }

  let mode = 'ok';
  const app = bootstrapWebControlApp({
    win,
    doc,
    WebSocketCtor: IdleWs,
    fetchFn: async () => {
      if (mode === 'throw') throw new Error('offline');
      return { ok: true, status: 200, async json() { return makeStatus({ mapClassification: 'none' }); } };
    },
    timers,
    clock: () => 1000,
    canvasFactory: () => makeFakeElement('off', 'CANVAS', doc),
    scheduleFrame: (fn) => fn(),
  });
  timers.runTimeouts();
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(doc.getElementById('badge-map-state-text').textContent, 'No Map Loaded');

  mode = 'throw';
  await app._fetchSnapshotFallback();
  assert.equal(doc.getElementById('inhibit-banner').getAttribute('role'), 'alert');
  app.destroy();

  // Verify formatTelemetryHud edge cases (null, poseStale, mapStale)
  assert.equal(formatTelemetryHud(null, {}).x, 'n/a');
  assert.match(
    formatTelemetryHud(makeStatus(), { poseStale: true, effectivePoseAgeMs: 1500, mapStale: false }).freshness,
    /Pose updated 1\.5s ago/
  );
  assert.match(
    formatTelemetryHud(makeStatus(), { poseStale: false, mapStale: true, effectiveMapAgeMs: 3500 }).freshness,
    /Map updated 3\.5s ago/
  );

  // Verify UiRenderer disconnected, stale, conflict, and map-error visual states
  const doc2 = makeFakeDocument();
  let tNow = 1000;
  const store2 = new AppStore({ clock: () => tNow });
  const r2 = new UiRenderer({
    doc: doc2,
    camera: new ViewportCamera(),
    scheduleFrame: (fn) => fn(),
  });
  store2.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 't2',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  store2.onStatus(makeStatus({ mapClassification: 'discovering', mappingPhase: 'running', poseAgeMs: 900 }));
  tNow += 3500;
  store2.tickFreshness();
  r2.render(store2.getState(), store2.getDerivedState(), { activeDirection: null, inConflict: true });
  assert.equal(doc2.getElementById('badge-map-state-text').textContent, 'Discovering Map (Stale)');
  assert.equal(doc2.getElementById('badge-pose-text').textContent, 'Pose Stale');
  assert.match(doc2.getElementById('drive-conflict-note').textContent, /Conflicting/);

  store2.onDisconnect();
  r2.render(store2.getState(), store2.getDerivedState(), { activeDirection: null, inConflict: false });
  assert.equal(doc2.getElementById('badge-connection-text').textContent, 'Reconnecting');
  store2.onDisconnect();
  store2.onDisconnect();
  r2.render(store2.getState(), store2.getDerivedState(), { activeDirection: null, inConflict: false });
  assert.equal(doc2.getElementById('badge-connection-text').textContent, 'Disconnected');

  // Verify C-PKG-01 dist/asset-manifest.json
  const manifestPath = path.join(UI_ROOT, 'dist', 'asset-manifest.json');
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
  assert.equal(manifest.schemaVersion, '1.0.0');
  assert.equal(manifest.entrypoint, 'index.html');
  assert.deepEqual(manifest.files.map((f) => f.path), ['app.js', 'index.html', 'styles.css']);
  for (const f of manifest.files) {
    assert.match(f.sha256, /^[0-9a-f]{64}$/);
    assert.ok(f.bytes > 0);
  }
});

test('src/index.html and src/styles.css enforce strict CSP, offline-only, and STOP != EMERGENCY STOP', () => {
  const html = readFileSync(path.join(UI_ROOT, 'src', 'index.html'), 'utf8');
  const css = readFileSync(path.join(UI_ROOT, 'src', 'styles.css'), 'utf8');
  assert.ok(html.includes('aria-label="Stop Drive"'));
  assert.ok(html.includes('role="group" aria-label="Manual speed preset"'));
  assert.ok(html.includes('Skip to robot controls'));
  assert.ok(!/emergency\s*stop|\be-stop\b/i.test(html));
  assert.ok(!/https?:\/\//i.test(html + css));
  assert.ok(!/<style\b|\sstyle=/i.test(html));
  assert.ok(css.includes('prefers-reduced-motion: reduce'));
  assert.ok(css.includes('#5B7290'));
  assert.equal(existsSync(path.join(UI_ROOT, 'src', 'app.js')), true);
});
