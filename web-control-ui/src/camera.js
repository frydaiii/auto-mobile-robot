export const DEFAULT_PIXELS_PER_METER = 60;
export const MIN_PIXELS_PER_METER = 12;
export const MAX_PIXELS_PER_METER = 400;

export function gridCellCenterToWorld(col, row, origin, resolution) {
  const lx = (col + 0.5) * resolution;
  const ly = (row + 0.5) * resolution;
  const cosYaw = Math.cos(origin.yaw);
  const sinYaw = Math.sin(origin.yaw);
  return {
    x: origin.x + lx * cosYaw - ly * sinYaw,
    y: origin.y + lx * sinYaw + ly * cosYaw,
  };
}

export function worldToCanvas(wx, wy, camera, viewportWidth, viewportHeight) {
  return {
    x: viewportWidth / 2 + (wx - camera.camX) * camera.pixelsPerMeter,
    y: viewportHeight / 2 - (wy - camera.camY) * camera.pixelsPerMeter,
  };
}

export function canvasToWorld(px, py, camera, viewportWidth, viewportHeight) {
  return {
    x: camera.camX + (px - viewportWidth / 2) / camera.pixelsPerMeter,
    y: camera.camY - (py - viewportHeight / 2) / camera.pixelsPerMeter,
  };
}

export function robotHeadingCanvasAngle(poseYaw) {
  return -poseYaw;
}

export function computeMapWorldBounds(map) {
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

export class ViewportCamera {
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
