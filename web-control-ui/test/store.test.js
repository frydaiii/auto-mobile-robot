import assert from 'node:assert/strict';
import test from 'node:test';

import {
  ACTIVE_MAP_STALE_MS,
  AppStore,
  DEMOTION_TTL_MS,
  POSE_STALE_MS,
  computeReconnectDelayMs,
} from '../src/store.js';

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
    pose: { x: 1.0, y: 2.0, yaw: 0.5 },
    poseValid: true,
    linearVelocityMps: 0.0,
    angularVelocityRadps: 0.0,
    stationary: true,
    speedPreset: 'slow',
    poseAgeMs: 100,
    mapAgeMs: 200,
    driveInhibited: false,
    activeInhibitCode: null,
    activeInhibitMessage: null,
    ...overrides,
  };
}

function makeRle(count, value) {
  const buf = Buffer.alloc(3);
  buf.writeUInt16LE(count, 0);
  buf.writeInt8(value, 2);
  return buf.toString('base64');
}

test('computeReconnectDelayMs applies exponential backoff 500..5000 ms with +/-20% jitter', () => {
  assert.equal(computeReconnectDelayMs(1, () => 0.5), 500);
  assert.equal(computeReconnectDelayMs(2, () => 0.5), 1000);
  assert.equal(computeReconnectDelayMs(3, () => 0.5), 2000);
  assert.equal(computeReconnectDelayMs(4, () => 0.5), 4000);
  assert.equal(computeReconnectDelayMs(5, () => 0.5), 5000);
  assert.equal(computeReconnectDelayMs(1, () => 0.0), 400);
  assert.equal(computeReconnectDelayMs(1, () => 1.0), 600);
});

test('AppStore starts read-only, validates welcome, and transitions after 3 retries', () => {
  let now = 1000;
  const store = new AppStore({ clock: () => now, random: () => 0.5 });

  assert.equal(store.getDerivedState().mapViewMode, 'loading');
  assert.equal(store.getDerivedState().isControlling, false);

  const badWelcome = store.onWelcome({ type: 'welcome', apiVersion: '2.0.0' });
  assert.equal(badWelcome.ok, false);
  assert.equal(store.getDerivedState().apiIncompatible, true);
  assert.equal(store.getDerivedState().banner.role, 'alert');

  const okWelcome = store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  assert.equal(okWelcome.ok, true);
  assert.equal(store.getDerivedState().isConnected, true);

  store.onStatus(makeStatus({ ownershipState: 'controlling', controlEpoch: 4 }));
  assert.equal(store.getDerivedState().isControlling, true);

  assert.equal(store.onDisconnect(), 500);
  assert.equal(store.getState().connectionState, 'reconnecting');
  assert.equal(store.getDerivedState().isControlling, false);
  assert.equal(store.onDisconnect(), 1000);
  assert.equal(store.getState().connectionState, 'reconnecting');
  assert.equal(store.onDisconnect(), 2000);
  assert.equal(store.getState().connectionState, 'disconnected');
  assert.equal(store.getDerivedState().banner.kind, 'offline');
  assert.equal(store.getDerivedState().banner.ariaLive, 'assertive');
});

test('AppStore session & mode button gating strictly follows C-UI-01 fields', () => {
  const store = new AppStore({ clock: () => 1000 });
  store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });

  // Active mapping: show Stop Mapping only
  store.onStatus(makeStatus({ ownershipState: 'controlling', controlEpoch: 1, mappingPhase: 'running' }));
  let sc = store.getDerivedState().sessionControls;
  assert.equal(sc.showStopMapping, true);
  assert.equal(sc.showSwitchToManual, false);
  assert.equal(sc.showResumeMapping, false);

  // Saving checkpoint: show disabled Pausing...
  store.onStatus(makeStatus({ ownershipState: 'controlling', controlEpoch: 1, mappingPhase: 'saving' }));
  sc = store.getDerivedState().sessionControls;
  assert.equal(sc.showPausing, true);
  assert.equal(sc.showStopMapping, false);

  // Paused + canResumeMapping: show Switch to Manual + Resume
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 1,
      mappingPhase: 'paused',
      canResumeMapping: true,
    })
  );
  sc = store.getDerivedState().sessionControls;
  assert.equal(sc.showSwitchToManual, true);
  assert.equal(sc.switchToManualEnabled, true);
  assert.equal(sc.showResumeMapping, true);
  assert.equal(sc.resumeMappingEnabled, true);

  // Idle non-resumable + driveInhibited: Switch to Manual disabled, Resume hidden
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 1,
      mappingPhase: 'stopped',
      canResumeMapping: false,
      driveInhibited: true,
      activeInhibitCode: 'HARDWARE_INHIBITED',
      activeInhibitMessage: 'Hardware inhibited.',
    })
  );
  sc = store.getDerivedState().sessionControls;
  assert.equal(sc.showSwitchToManual, true);
  assert.equal(sc.switchToManualEnabled, false);
  assert.equal(sc.showResumeMapping, false);

  // Gate transitioning: show disabled Switching...
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 1,
      mappingPhase: 'paused',
      gateTransitionState: 'transitioning',
    })
  );
  sc = store.getDerivedState().sessionControls;
  assert.equal(sc.showSwitching, true);

  // Manual mode: resets speed preset to slow, STOP stays enabled even when driveInhibited
  store.setOptimisticSpeedPreset('normal');
  store.onStatus(
    makeStatus({
      ownershipState: 'controlling',
      controlEpoch: 1,
      robotMode: 'manual',
      mappingPhase: 'paused',
      speedPreset: 'normal',
      driveInhibited: true,
    })
  );
  const derived = store.getDerivedState();
  assert.equal(derived.sessionControls.showSwitchToAuto, true);
  assert.equal(derived.manualControls.speedPreset, 'slow');
  assert.equal(derived.manualControls.driveEnabled, false);
  assert.equal(derived.manualControls.stopEnabled, true);
});

test('AppStore banner precedence preserves command rejections across 5 Hz ticks and auto-clears', () => {
  let now = 2000;
  const store = new AppStore({ clock: () => now });
  store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  store.onStatus(makeStatus({ ownershipState: 'controlling', controlEpoch: 1, stationary: false }));

  store.onCommandResult({
    type: 'command_result',
    requestId: 'r1',
    action: 'switch_mode',
    accepted: false,
    code: 'ROBOT_MOVING',
    message: 'Stop the robot before switching modes or taking control.',
  });
  // Ordinary 5 Hz status push while still moving MUST NOT erase command rejection
  store.onStatus(makeStatus({ ownershipState: 'controlling', controlEpoch: 1, stationary: false }));
  assert.equal(store.getDerivedState().banner.kind, 'command_rejection');
  assert.equal(store.getDerivedState().banner.role, 'status');

  // Demotion takes priority over command rejection
  store.onControlDemoted({ type: 'control_demoted', previousEpoch: 1, newEpoch: 2, reason: 'taken_over' });
  assert.equal(store.getDerivedState().banner.kind, 'demotion_notice');
  assert.equal(store.getDerivedState().banner.role, 'status');

  // Host inhibit takes priority over demotion
  store.onStatus(
    makeStatus({
      ownershipState: 'controlled_elsewhere',
      stationary: false,
      driveInhibited: true,
      activeInhibitCode: 'HARDWARE_INHIBITED',
      activeInhibitMessage: 'Robot motion is inhibited.',
    })
  );
  assert.equal(store.getDerivedState().banner.kind, 'host_inhibit');
  assert.equal(store.getDerivedState().banner.role, 'alert');

  // Clear host inhibit and expire demotion after 8 s; then stationary=true clears ROBOT_MOVING
  now += DEMOTION_TTL_MS + 100;
  store.tickFreshness();
  store.onStatus(makeStatus({ ownershipState: 'no_controller', stationary: false }));
  assert.equal(store.getDerivedState().banner.kind, 'command_rejection');

  store.onStatus(makeStatus({ ownershipState: 'no_controller', stationary: true }));
  assert.equal(store.getDerivedState().banner, null);
});

test('AppStore staleness tracks silent-socket pose age >1s and active-discovery-only map age >3s', () => {
  let now = 1000;
  const store = new AppStore({ clock: () => now });
  store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });

  // Static Known Map: mapAgeMs > 3000 MUST NOT trigger mapStale
  store.onStatus(
    makeStatus({
      mapClassification: 'known',
      mappingPhase: 'paused',
      poseAgeMs: 100,
      mapAgeMs: 9000,
    })
  );
  assert.equal(store.getDerivedState().mapStale, false);
  assert.equal(store.getDerivedState().poseStale, false);

  // Silent socket advances 1100 ms -> poseStale becomes true even without new status frames
  now += POSE_STALE_MS + 100;
  store.tickFreshness();
  assert.equal(store.getDerivedState().poseStale, true);
  assert.equal(store.getDerivedState().mapStale, false);

  // Active discovery: mapAgeMs + elapsed > 3000 triggers mapStale
  store.onStatus(
    makeStatus({
      mapClassification: 'discovering',
      mappingPhase: 'running',
      poseAgeMs: 50,
      mapAgeMs: 500,
    })
  );
  assert.equal(store.getDerivedState().mapStale, false);
  now += ACTIVE_MAP_STALE_MS;
  store.tickFreshness();
  assert.equal(store.getDerivedState().mapStale, true);
});

test('AppStore handles map none reset, corrupt retention, reconnect revision reset, and snapshot fallback', () => {
  const store = new AppStore({ clock: () => 500 });
  store.onWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  store.onMap({
    mapRevision: 5,
    mapId: 'office',
    mapClassification: 'known',
    frameId: 'map',
    width: 2,
    height: 2,
    resolution: 0.05,
    origin: { x: 0, y: 0, yaw: 0 },
    encoding: 'rle-u16le-i8-base64',
    occupancyRleBase64: makeRle(4, 0),
  });
  assert.equal(store.getState().lastMapRevision, 5);
  assert.equal(store.getDerivedState().mapViewMode, 'ready');
  // Duplicate mapRevision returns cached map reference without re-decoding
  const cachedRef = store.getState().map;
  const dupRes = store.onMap({ mapRevision: 5, mapClassification: 'known' });
  assert.equal(dupRes.ok, true);
  assert.equal(dupRes.map, cachedRef);

  // Corrupt map retains last valid map
  const bad = store.onMap({ mapRevision: 6, mapClassification: 'known', width: 2, height: 2 });
  assert.equal(bad.ok, false);
  assert.equal(store.getState().map.mapRevision, 5);

  // mapClassification none clears cleanly without error
  const empty = store.onMap({
    mapRevision: 0,
    mapId: 'none',
    mapClassification: 'none',
    frameId: 'map',
    width: 0,
    height: 0,
    resolution: 0.05,
    origin: { x: 0, y: 0, yaw: 0 },
    encoding: 'rle-u16le-i8-base64',
    occupancyRleBase64: '',
  });
  assert.equal(empty.ok, true);
  assert.equal(store.getState().map, null);
  assert.equal(store.getState().mapError, null);

  // Reconnect resets lastMapRevision to -1
  store.onSocketOpening();
  assert.equal(store.getState().lastMapRevision, -1);

  // Snapshot fallback forces read-only and surfaces 503 banner
  store.onSnapshotFallback({
    ok: true,
    data: makeStatus({ ownershipState: 'controlling', controlEpoch: 9 }),
  });
  assert.equal(store.getState().status.ownershipState, 'no_controller');
  store.onSnapshotFallback({ ok: false, statusCode: 503, message: 'Unavailable' });
  assert.equal(store.getDerivedState().banner.kind, 'offline');

  // Test subscribe/unsubscribe, demotion reasons, accepted command_result, invalid status, faulted gate
  let updates = 0;
  const unsub = store.subscribe(() => {
    updates += 1;
  });
  store.onControlDemoted({ reason: 'expired', newEpoch: 0 });
  assert.match(store.getState().demotionNotice.message, /expired/i);
  store.onControlDemoted({ reason: 'released', newEpoch: 0 });
  assert.match(store.getState().demotionNotice.message, /released/i);
  store.onCommandResult({ accepted: true, action: 'take_control' });
  assert.equal(store.getState().demotionNotice, null);
  store.onCommandResult(null);
  assert.equal(store.onStatus(null).ok, false);
  store.onStatus(makeStatus({ gateTransitionState: 'faulted', activeInhibitMessage: null }));
  assert.equal(store.getDerivedState().banner.kind, 'host_inhibit');
  store.onCommandResult({ accepted: false, code: 'MAPPING_SAVING', message: 'Wait.' });
  store.onStatus(makeStatus({ mappingPhase: 'paused' }));
  assert.equal(store.getState().commandRejection, null);
  assert.ok(updates > 0);
  unsub();
});
