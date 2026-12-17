import assert from 'node:assert/strict';
import test from 'node:test';

import {
  ViewportCamera,
  canvasToWorld,
  computeMapWorldBounds,
  gridCellCenterToWorld,
  robotHeadingCanvasAngle,
  worldToCanvas,
} from '../src/camera.js';

test('ROS +Y-up to Canvas +Y-down projection and origin.yaw rotation are exact', () => {
  const origin = { x: 2.0, y: -1.0, yaw: Math.PI / 2 };
  const world = gridCellCenterToWorld(0, 0, origin, 0.2);
  // local (0.1, 0.1) rotated +90 deg -> (-0.1, 0.1), shifted by (2, -1) -> (1.9, -0.9)
  assert.ok(Math.abs(world.x - 1.9) < 1e-9);
  assert.ok(Math.abs(world.y - -0.9) < 1e-9);

  const cam = { camX: 0, camY: 0, pixelsPerMeter: 50 };
  const north = worldToCanvas(0, 2, cam, 400, 300);
  // +Y in ROS is UP (-Y in canvas)
  assert.deepEqual(north, { x: 200, y: 50 });

  const roundTrip = canvasToWorld(north.x, north.y, cam, 400, 300);
  assert.ok(Math.abs(roundTrip.x - 0) < 1e-9);
  assert.ok(Math.abs(roundTrip.y - 2) < 1e-9);

  assert.equal(robotHeadingCanvasAngle(Math.PI / 2), -Math.PI / 2);
});

test('ViewportCamera Auto-Follow tracks valid pose and never snaps to (0,0) on invalid pose', () => {
  const cam = new ViewportCamera({ camX: 5, camY: -3, pixelsPerMeter: 60 });
  assert.equal(cam.autoFollow, true);

  cam.updateFromPose(null, false);
  assert.equal(cam.camX, 5);
  assert.equal(cam.camY, -3);

  cam.updateFromPose({ x: 1.25, y: 2.5, yaw: 0.3 }, true);
  assert.equal(cam.camX, 1.25);
  assert.equal(cam.camY, 2.5);
});

test('ViewportCamera pan and anchored wheel/pinch zoom disengage Auto-Follow and preserve view', () => {
  const cam = new ViewportCamera({ camX: 0, camY: 0, pixelsPerMeter: 100 });
  cam.panByPixels(50, -25);
  assert.equal(cam.autoFollow, false);
  assert.ok(Math.abs(cam.camX - -0.5) < 1e-9);
  assert.ok(Math.abs(cam.camY - -0.25) < 1e-9);

  // Subsequent pose updates do not override manual pan
  cam.updateFromPose({ x: 9, y: 9, yaw: 0 }, true);
  assert.ok(Math.abs(cam.camX - -0.5) < 1e-9);

  // Anchored zoom preserves the world coordinate under the cursor
  const before = canvasToWorld(300, 100, cam, 400, 300);
  cam.zoomAtFactor(2.0, 300, 100, 400, 300);
  const after = canvasToWorld(300, 100, cam, 400, 300);
  assert.ok(Math.abs(before.x - after.x) < 1e-6);
  assert.ok(Math.abs(before.y - after.y) < 1e-6);

  cam.zoomIn();
  assert.ok(cam.pixelsPerMeter > 200);
  cam.zoomOut();
  assert.ok(cam.pixelsPerMeter <= 250);
});

test('ViewportCamera recenter snaps to pose or fits map bounds when poseValid is false', () => {
  const cam = new ViewportCamera({ camX: 10, camY: 10, pixelsPerMeter: 50 });
  cam.panByPixels(10, 10);
  assert.equal(cam.autoFollow, false);

  const map = {
    width: 100,
    height: 50,
    resolution: 0.1,
    origin: { x: -5, y: -2.5, yaw: 0 },
  };
  const bounds = computeMapWorldBounds(map);
  assert.ok(Math.abs(bounds.centerX - 0) < 1e-9);
  assert.ok(Math.abs(bounds.centerY - 0) < 1e-9);

  assert.equal(cam.recenter(null, false, map, 800, 600), 'map_bounds');
  assert.equal(cam.autoFollow, true);
  assert.ok(Math.abs(cam.camX - 0) < 1e-9);
  assert.ok(Math.abs(cam.camY - 0) < 1e-9);
  assert.ok(cam.pixelsPerMeter > 50 && cam.pixelsPerMeter < 80);

  assert.equal(cam.recenter({ x: 3.5, y: -1.5, yaw: 0 }, true, map, 800, 600), 'pose');
  assert.equal(cam.camX, 3.5);
  assert.equal(cam.camY, -1.5);

  assert.equal(cam.recenter(null, false, null, 800, 600), 'none');
});
