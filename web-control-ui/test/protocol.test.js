import assert from 'node:assert/strict';
import test from 'node:test';

import {
  EXPECTED_API_VERSION,
  MAX_CLIENT_FRAME_BYTES,
  MAX_INBOUND_RAW_BYTES,
  MAX_MAP_CELLS,
  buildSnapshotUrl,
  buildWsUrl,
  decodeMapMessage,
  decodeRleOccupancy,
  encodeClientFrame,
  sanitizePlainText,
  validateInboundRaw,
  validateStatusMessage,
  validateWelcome,
} from '../src/protocol.js';

function encodeRle(runs) {
  const buf = Buffer.alloc(runs.length * 3);
  let offset = 0;
  for (const [count, value] of runs) {
    buf.writeUInt16LE(count, offset);
    buf.writeInt8(value, offset + 2);
    offset += 3;
  }
  return buf.toString('base64');
}

test('buildWsUrl and buildSnapshotUrl enforce same-origin http/https', () => {
  assert.equal(
    buildWsUrl({ protocol: 'http:', host: '192.168.1.42:8080' }),
    'ws://192.168.1.42:8080/ws/v1/session'
  );
  assert.equal(
    buildWsUrl({ protocol: 'https:', host: 'robot.local:8443' }),
    'wss://robot.local:8443/ws/v1/session'
  );
  assert.throws(() => buildWsUrl({ protocol: 'file:', host: 'localhost' }), /same-origin/i);
  assert.throws(() => buildWsUrl({ protocol: 'http:', host: '' }), /host/i);
  assert.equal(buildSnapshotUrl({ protocol: 'http:', host: 'localhost:8080' }), '/api/v1/snapshot');
  assert.equal(buildSnapshotUrl(null), '/api/v1/snapshot');
  assert.throws(() => buildSnapshotUrl({ protocol: 'file:' }), /same-origin/i);
});

test('validateInboundRaw enforces 8 MiB pre-parse cap and object shape', () => {
  const ok = validateInboundRaw('{"type":"welcome","apiVersion":"1.0.0"}');
  assert.equal(ok.ok, true);
  assert.equal(ok.frame.type, 'welcome');

  const nonString = validateInboundRaw(new Uint8Array([1, 2, 3]));
  assert.equal(nonString.ok, false);
  assert.equal(nonString.code, 'INVALID_PAYLOAD');

  const tooBig = validateInboundRaw('x'.repeat(MAX_INBOUND_RAW_BYTES + 1));
  assert.equal(tooBig.ok, false);
  assert.equal(tooBig.code, 'FRAME_TOO_LARGE');

  const badJson = validateInboundRaw('{bad json');
  assert.equal(badJson.ok, false);
  assert.equal(badJson.code, 'INVALID_JSON');

  const arrayJson = validateInboundRaw('[1,2,3]');
  assert.equal(arrayJson.ok, false);
  assert.equal(arrayJson.code, 'INVALID_PAYLOAD');
});

test('validateWelcome accepts apiVersion 1.0.0 and rejects mismatches', () => {
  const ok = validateWelcome({
    type: 'welcome',
    apiVersion: EXPECTED_API_VERSION,
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  assert.equal(ok.ok, true);
  assert.equal(ok.welcome.clientSessionId, 'tab-1');

  const badVer = validateWelcome({
    type: 'welcome',
    apiVersion: '2.0.0',
    clientSessionId: 'tab-1',
    driveLeaseTimeoutMs: 200,
    controlLeaseTimeoutMs: 3000,
  });
  assert.equal(badVer.ok, false);
  assert.equal(badVer.code, 'UNSUPPORTED_API_VERSION');

  const badFields = validateWelcome({
    type: 'welcome',
    apiVersion: '1.0.0',
    clientSessionId: '',
    driveLeaseTimeoutMs: -5,
    controlLeaseTimeoutMs: 3000,
  });
  assert.equal(badFields.ok, false);
});

test('decodeRleOccupancy decodes valid tuples and rejects corrupt/OOM inputs', () => {
  const b64 = encodeRle([
    [2, -1],
    [3, 0],
    [1, 100],
  ]);
  const res = decodeRleOccupancy(b64, 3, 2);
  assert.equal(res.ok, true);
  assert.deepEqual(Array.from(res.cells), [-1, -1, 0, 0, 0, 100]);

  assert.equal(decodeRleOccupancy(b64, 2001, 2000).ok, false);
  assert.equal(decodeRleOccupancy(b64, 0, 2).ok, false);
  assert.equal(decodeRleOccupancy('not!base64$$', 2, 2).ok, false);
  assert.equal(decodeRleOccupancy(Buffer.from([1, 2]).toString('base64'), 1, 1).ok, false);
  assert.equal(decodeRleOccupancy(encodeRle([[0, 0]]), 1, 1).ok, false);
  assert.equal(decodeRleOccupancy(encodeRle([[2, 50]]), 2, 1).ok, false);
  assert.equal(decodeRleOccupancy(encodeRle([[5, 0]]), 2, 2).ok, false);
  assert.equal(decodeRleOccupancy(encodeRle([[2, 0]]), 2, 2).ok, false);
  assert.equal(MAX_MAP_CELLS, 4_000_000);
});

test('decodeMapMessage handles empty none map reset and validates metadata', () => {
  const emptyRes = decodeMapMessage({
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
  assert.equal(emptyRes.ok, true);
  assert.equal(emptyRes.empty, true);

  const valid = decodeMapMessage({
    mapRevision: 4,
    mapId: 'lab-map',
    mapClassification: 'known',
    frameId: 'map',
    width: 2,
    height: 2,
    resolution: 0.05,
    origin: { x: -1.0, y: -2.0, yaw: 0.25 },
    encoding: 'rle-u16le-i8-base64',
    occupancyRleBase64: encodeRle([
      [2, 0],
      [2, 100],
    ]),
  });
  assert.equal(valid.ok, true);
  assert.equal(valid.empty, false);
  assert.equal(valid.map.width, 2);
  assert.deepEqual(Array.from(valid.map.cells), [0, 0, 100, 100]);

  assert.equal(decodeMapMessage(null).ok, false);
  assert.equal(
    decodeMapMessage({
      mapRevision: 1,
      mapId: 'bad',
      mapClassification: 'discovering',
      frameId: 'map',
      width: 2,
      height: 2,
      resolution: 0,
      origin: { x: 0, y: 0, yaw: 0 },
      encoding: 'rle-u16le-i8-base64',
      occupancyRleBase64: encodeRle([[4, 0]]),
    }).ok,
    false
  );
  assert.equal(
    decodeMapMessage({
      mapRevision: 1,
      mapId: 'bad-origin',
      mapClassification: 'discovering',
      frameId: 'map',
      width: 2,
      height: 2,
      resolution: 0.05,
      origin: { x: Number.NaN, y: 0, yaw: 0 },
      encoding: 'rle-u16le-i8-base64',
      occupancyRleBase64: encodeRle([[4, 0]]),
    }).ok,
    false
  );
  assert.equal(
    decodeMapMessage({
      mapRevision: 1,
      mapId: 'bad-enc',
      mapClassification: 'known',
      frameId: 'map',
      width: 2,
      height: 2,
      resolution: 0.05,
      origin: { x: 0, y: 0, yaw: 0 },
      encoding: 'zlib-i8-base64',
      occupancyRleBase64: encodeRle([[4, 0]]),
    }).ok,
    false
  );
});

test('validateStatusMessage normalizes non-finite pose and ignores unknown fields', () => {
  const base = {
    snapshotSeq: 12,
    profile: 'simulation',
    robotMode: 'autonomous',
    gateTransitionState: 'idle',
    mappingPhase: 'running',
    mapClassification: 'discovering',
    canResumeMapping: false,
    ownershipState: 'no_controller',
    controlEpoch: 0,
    holderSessionId: null,
    pose: { x: 1.5, y: -0.5, yaw: 1.57079632679 },
    poseValid: true,
    linearVelocityMps: 0.1,
    angularVelocityRadps: -0.2,
    stationary: false,
    speedPreset: 'slow',
    poseAgeMs: 120,
    mapAgeMs: 400,
    driveInhibited: false,
    activeInhibitCode: null,
    activeInhibitMessage: null,
    futureAdditiveField: 'ignored',
  };
  const ok = validateStatusMessage(base);
  assert.equal(ok.ok, true);
  assert.equal(ok.status.poseValid, true);
  assert.equal(ok.status.pose.x, 1.5);

  const nanPose = validateStatusMessage({
    ...base,
    pose: { x: Number.NaN, y: 0, yaw: 0 },
    poseValid: true,
    linearVelocityMps: Number.POSITIVE_INFINITY,
  });
  assert.equal(nanPose.ok, true);
  assert.equal(nanPose.status.poseValid, false);
  assert.equal(nanPose.status.pose, null);
  assert.equal(nanPose.status.linearVelocityMps, null);

  const badEnum = validateStatusMessage({ ...base, robotMode: 'fly' });
  assert.equal(badEnum.ok, false);
  assert.equal(validateStatusMessage(null).ok, false);
});

test('encodeClientFrame enforces UTF-8 64 KiB cap and sanitizePlainText strips control chars', () => {
  const small = encodeClientFrame({ type: 'session_heartbeat', controlEpoch: 1 });
  assert.equal(small.ok, true);
  assert.ok(small.bytes <= MAX_CLIENT_FRAME_BYTES);

  const multiByte = encodeClientFrame({ type: 'note', text: 'é'.repeat(33000) });
  assert.equal(multiByte.ok, false);
  assert.equal(multiByte.code, 'INVALID_PAYLOAD');

  const invalidObj = encodeClientFrame({ noType: true });
  assert.equal(invalidObj.ok, false);
  const circular = { type: 'x' };
  circular.self = circular;
  assert.equal(encodeClientFrame(circular).ok, false);

  assert.equal(validateWelcome(null).ok, false);
  assert.equal(decodeMapMessage({ mapClassification: 'weird', mapRevision: 0 }).ok, false);
  assert.equal(decodeMapMessage({ mapClassification: 'known', mapRevision: -1 }).ok, false);
  assert.equal(decodeRleOccupancy('', 2, 2).ok, false);
  assert.equal(decodeRleOccupancy('AA=', 2, 2).ok, false);

  assert.equal(sanitizePlainText('hello\x00\x07\x7fworld\nline2'), 'helloworld\nline2');
  assert.equal(sanitizePlainText(null, 'fallback'), 'fallback');
});
