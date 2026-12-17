import assert from 'node:assert/strict';
import test from 'node:test';

import {
  DRIVE_HEARTBEAT_MS,
  ManualDriveController,
  SESSION_HEARTBEAT_MS,
  directionToVelocity,
  keyToDirection,
} from '../src/drive_controller.js';

function makeFakeTimers() {
  let nextId = 1;
  const active = new Map();
  return {
    setInterval(fn, ms) {
      const id = nextId;
      nextId += 1;
      active.set(id, { fn, ms });
      return id;
    },
    clearInterval(id) {
      active.delete(id);
    },
    tickByMs(ms) {
      for (const entry of [...active.values()]) {
        if (entry.ms === ms) {
          entry.fn();
        }
      }
    },
    count() {
      return active.size;
    },
  };
}

function manualDerived(overrides = {}) {
  return {
    isConnected: true,
    isControlling: true,
    controlEpoch: 7,
    manualControls: {
      inControllingManual: true,
      driveEnabled: true,
      stopEnabled: true,
      speedPresetEnabled: true,
      speedPreset: 'slow',
      ...(overrides.manualControls || {}),
    },
    ...overrides,
  };
}

test('directionToVelocity follows REP-103 signs for Slow and Normal presets', () => {
  assert.deepEqual(directionToVelocity('forward', 'slow'), { linearMps: 0.075, angularRadps: 0 });
  assert.deepEqual(directionToVelocity('reverse', 'slow'), { linearMps: -0.075, angularRadps: 0 });
  assert.deepEqual(directionToVelocity('left', 'slow'), { linearMps: 0, angularRadps: 0.3 });
  assert.deepEqual(directionToVelocity('right', 'slow'), { linearMps: 0, angularRadps: -0.3 });
  assert.deepEqual(directionToVelocity('forward', 'normal'), { linearMps: 0.15, angularRadps: 0 });
  assert.deepEqual(directionToVelocity('right', 'normal'), { linearMps: 0, angularRadps: -0.6 });
  assert.equal(keyToDirection('W'), 'forward');
  assert.equal(keyToDirection('ArrowLeft'), 'left');
  assert.equal(keyToDirection('x'), null);
});

test('ManualDriveController sends immediate t=0 + 100 ms drive_hold, 800 ms session_heartbeat, shared seq', () => {
  const sent = [];
  const timers = makeFakeTimers();
  const ctrl = new ManualDriveController({ sendFrame: (m) => sent.push(m), timers });

  ctrl.syncFromDerived(manualDerived());
  timers.tickByMs(SESSION_HEARTBEAT_MS);
  assert.deepEqual(sent.shift(), { type: 'session_heartbeat', controlEpoch: 7 });

  ctrl.startHold('pad:forward', 'forward');
  assert.deepEqual(sent.shift(), {
    type: 'drive_hold',
    controlEpoch: 7,
    seq: 1,
    linearMps: 0.075,
    angularRadps: 0,
  });

  timers.tickByMs(DRIVE_HEARTBEAT_MS);
  assert.equal(sent.shift().seq, 2);

  ctrl.endHold('pad:forward');
  assert.deepEqual(sent.shift(), {
    type: 'drive_stop',
    controlEpoch: 7,
    seq: 3,
    reason: 'release',
  });

  // New epoch resets seq back to 1
  ctrl.syncFromDerived(manualDerived({ controlEpoch: 8 }));
  ctrl.startHold('pad:left', 'left');
  assert.equal(sent.shift().seq, 1);
  ctrl.destroy();
  assert.equal(timers.count(), 0);
});

test('ManualDriveController cancels multi-direction conflicts with reason=conflict', () => {
  const sent = [];
  const timers = makeFakeTimers();
  const ctrl = new ManualDriveController({ sendFrame: (m) => sent.push(m), timers });
  ctrl.syncFromDerived(manualDerived());

  ctrl.startHold('key:forward', 'forward');
  assert.equal(sent.length, 1);
  assert.equal(sent[0].type, 'drive_hold');

  // Simultaneous opposing/orthogonal hold zeroes immediately
  ctrl.startHold('key:left', 'left');
  assert.equal(sent.length, 2);
  assert.deepEqual(sent[1], {
    type: 'drive_stop',
    controlEpoch: 7,
    seq: 2,
    reason: 'conflict',
  });
  assert.equal(ctrl.getUiState().inConflict, true);

  // Heartbeat must not fire while in conflict
  timers.tickByMs(DRIVE_HEARTBEAT_MS);
  assert.equal(sent.length, 2);

  // Releasing one key resumes single unambiguous hold cleanly
  ctrl.endHold('key:forward');
  assert.equal(sent.length, 3);
  assert.equal(sent[2].type, 'drive_hold');
  assert.equal(sent[2].angularRadps, 0.3);
  ctrl.destroy();
});

test('ManualDriveController enforces global Spacebar STOP, post-stop safety latch, and all 8 stop reasons', () => {
  const sent = [];
  const timers = makeFakeTimers();
  const ctrl = new ManualDriveController({ sendFrame: (m) => sent.push(m), timers });
  ctrl.syncFromDerived(manualDerived());

  let prevented = false;
  ctrl.handleKeyDown({ key: 'w', code: 'KeyW', repeat: false, preventDefault: () => {} });
  assert.equal(sent.at(-1).type, 'drive_hold');

  // Spacebar stops unconditionally and prevents default button activation
  const handled = ctrl.handleKeyDown({
    key: ' ',
    code: 'Space',
    repeat: false,
    preventDefault: () => {
      prevented = true;
    },
  });
  assert.equal(handled, true);
  assert.equal(prevented, true);
  assert.equal(sent.at(-1).type, 'drive_stop');
  assert.equal(sent.at(-1).reason, 'spacebar');

  // Safety latch: OS key repeats while W is still held MUST NOT resume motion
  const beforeCount = sent.length;
  ctrl.handleKeyDown({ key: 'w', code: 'KeyW', repeat: true, preventDefault: () => {} });
  timers.tickByMs(DRIVE_HEARTBEAT_MS);
  assert.equal(sent.length, beforeCount);

  // Releasing W and pressing again cleanly resumes
  ctrl.handleKeyUp({ key: 'w', code: 'KeyW' });
  ctrl.handleKeyDown({ key: 'w', code: 'KeyW', repeat: false, preventDefault: () => {} });
  assert.equal(sent.at(-1).type, 'drive_hold');
  ctrl.handleKeyUp({ key: 'w', code: 'KeyW' });
  assert.equal(sent.at(-1).reason, 'release');

  // Test blur, visibility, pagehide, demoted, stop_button
  for (const reason of ['blur', 'visibility', 'pagehide', 'demoted', 'stop_button']) {
    ctrl.startHold('pad:reverse', 'reverse');
    ctrl.triggerStop(reason);
    assert.equal(sent.at(-1).type, 'drive_stop');
    assert.equal(sent.at(-1).reason, reason);
  }

  // STOP still emits when driveInhibited === true in Controlling + Manual;
  // becoming inhibited mid-hold emits drive_stop and suppresses held key
  ctrl.startHold('pad:forward', 'forward');
  ctrl.syncFromDerived(
    manualDerived({
      manualControls: { inControllingManual: true, driveEnabled: false, stopEnabled: true, speedPreset: 'slow' },
    })
  );
  assert.equal(sent.at(-1).type, 'drive_stop');
  assert.equal(sent.at(-1).reason, 'release');
  ctrl.triggerStop('stop_button', { forceEmit: true });
  assert.equal(sent.at(-1).reason, 'stop_button');

  // Outside Controlling + Manual, Spacebar is NOT intercepted
  ctrl.syncFromDerived(
    manualDerived({
      isControlling: false,
      controlEpoch: 0,
      manualControls: { inControllingManual: false, driveEnabled: false, stopEnabled: false, speedPreset: 'slow' },
    })
  );
  assert.equal(ctrl.handleKeyDown({ key: ' ', code: 'Space', preventDefault: () => {} }), false);
  assert.equal(ctrl.handleKeyDown({ key: 'w', target: { tagName: 'INPUT' } }), false);
  assert.equal(ctrl.handleKeyDown({ key: 'w', target: { isContentEditable: true } }), false);
  assert.equal(ctrl.handleKeyDown(null), false);
  assert.equal(ctrl.handleKeyUp(null), false);
  assert.equal(ctrl.handleKeyUp({ key: 'x' }), false);
  assert.equal(ctrl.startHold('pad:bad', 'diagonal'), false);
  assert.equal(ctrl.endHold('pad:missing'), false);
  assert.deepEqual(directionToVelocity('unknown', 'slow'), { linearMps: 0, angularRadps: 0 });
  ctrl.destroy();
});
