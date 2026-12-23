/**
 * Domaine d'Auvenay — Chevalier-Montrachet 2013
 * Label Artwork Reconstruction V1 — Archival Cylindrical Unwrap, Ink Restoration & SVG Vectorizer
 *
 * Zero external dependencies (Node.js built-ins only: fs, path, zlib).
 * Reads the lossless BMP conversion of reference/chevalier-montrachet-2013/01_label_closeup.png
 * and produces all V1 deliverables in assets/label-artwork/v1/:
 *   - label-master.png                (4096 x 2096 high-res archival flat label master)
 *   - label-master.svg                (Complete layered vector SVG master)
 *   - estate-illustration.svg         (Pure vector reconstruction of the authentic estate engraving)
 *   - typography-all.svg              (Separated vector typography layers)
 *   - typography-wordmark-dauvenay.svg (Isolated vector Domaine d'Auvenay calligraphic wordmark)
 *   - flat-preview.png                (1920 x 1080 archival flat review sheet)
 *
 * Physical geometry match to locked Pass 2 Bottle_Label_Temp_2013:
 *   - Label radius: 44.45 mm, wrap: 204.0 deg -> flat width = 158.26 mm
 *   - Label height: 81.00 mm (Z = 19.0 -> 100.0 mm)
 *   - Canvas: 4096 x 2096 px (aspect 1.9542 vs physical 1.9539, ~657 DPI)
 */

import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT_DIR = path.resolve('assets/label-artwork/v1');
const SRC_BMP = '/tmp/ref_label_closeup.bmp';

// Physical & Canvas Constants
const MASTER_W = 4096;
const MASTER_H = 2096;
const WRAP_DEG = 204.0;
const LABEL_R_MM = 44.45;
const LABEL_H_MM = 81.0;

// Measured Cylinder Geometry of 01_label_closeup.png (598 x 682 px)
const CYL_XC = 293.3;
const CYL_R_PX = 263.3; // 44.45 mm -> 5.9235 px/mm
const PX_PER_MM = CYL_R_PX / LABEL_R_MM;
const Y_TOP_CENTER = 204.0;
const K_SMILE_TOP = -22.4; // Measured from top label edge: 204 -> 192 at sin(theta)=0.886
const K_SMILE_BOT = -38.0; // Perspective tilt increases smile curvature toward bottom of bottle

// =============================================================================
// 1. Lossless BMP Reader & Minimal Pure-Node PNG Writer
// =============================================================================

function readBmpGray(filepath) {
  const buf = fs.readFileSync(filepath);
  const offset = buf.readUInt32LE(10);
  const w = buf.readInt32LE(18);
  const hRaw = buf.readInt32LE(22);
  const h = Math.abs(hRaw);
  const topDown = hRaw < 0;
  const bpp = buf.readUInt16LE(28) / 8;
  const stride = Math.ceil((w * bpp) / 4) * 4;
  const gray = new Float32Array(w * h);
  for (let y = 0; y < h; y++) {
    const row = topDown ? y : h - 1 - y;
    const rowOff = offset + row * stride;
    for (let x = 0; x < w; x++) {
      const i = rowOff + x * bpp;
      gray[y * w + x] = (0.299 * buf[i + 2] + 0.587 * buf[i + 1] + 0.114 * buf[i]) / 255.0;
    }
  }
  return { w, h, gray };
}

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const t = Buffer.from(type, 'ascii');
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([t, data])), 0);
  return Buffer.concat([len, t, data, crc]);
}

function writePngRgb(filepath, w, h, rgbUint8) {
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const raw = Buffer.alloc(h * (1 + w * 3));
  for (let y = 0; y < h; y++) {
    const dst = y * (1 + w * 3);
    raw[dst] = 0; // filter None
    rgbUint8.copy(raw, dst + 1, y * w * 3, (y + 1) * w * 3);
  }
  const idat = zlib.deflateSync(raw, { level: 6 });
  const png = Buffer.concat([
    sig,
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', idat),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
  fs.writeFileSync(filepath, png);
}

// =============================================================================
// 2. Bicubic Cylindrical Unwrapping + Illumination Normalization
// =============================================================================

function cubicWeight(t) {
  const a = -0.5;
  const x = Math.abs(t);
  if (x <= 1) return (a + 2) * x * x * x - (a + 3) * x * x + 1;
  if (x < 2) return a * x * x * x - 5 * a * x * x + 8 * a * x - 4 * a;
  return 0;
}

function sampleBicubic(src, w, h, fx, fy) {
  const ix = Math.floor(fx);
  const iy = Math.floor(fy);
  const tx = fx - ix;
  const ty = fy - iy;
  let sum = 0;
  for (let m = -1; m <= 2; m++) {
    const wy = cubicWeight(m - ty);
    const yy = Math.max(0, Math.min(h - 1, iy + m));
    let rowSum = 0;
    for (let n = -1; n <= 2; n++) {
      const wx = cubicWeight(n - tx);
      const xx = Math.max(0, Math.min(w - 1, ix + n));
      rowSum += src[yy * w + xx] * wx;
    }
    sum += rowSum * wy;
  }
  return Math.max(0, Math.min(1, sum));
}

function boxBlurSeparable(src, w, h, radius) {
  const tmp = new Float32Array(w * h);
  const dst = new Float32Array(w * h);
  const win = 2 * radius + 1;
  // Horizontal pass
  for (let y = 0; y < h; y++) {
    const row = y * w;
    let acc = 0;
    for (let k = -radius; k <= radius; k++) {
      acc += src[row + Math.max(0, Math.min(w - 1, k))];
    }
    for (let x = 0; x < w; x++) {
      tmp[row + x] = acc / win;
      const xOut = Math.max(0, Math.min(w - 1, x - radius));
      const xIn = Math.max(0, Math.min(w - 1, x + radius + 1));
      acc += src[row + xIn] - src[row + xOut];
    }
  }
  // Vertical pass
  for (let x = 0; x < w; x++) {
    let acc = 0;
    for (let k = -radius; k <= radius; k++) {
      acc += tmp[Math.max(0, Math.min(h - 1, k)) * w + x];
    }
    for (let y = 0; y < h; y++) {
      dst[y * w + x] = acc / win;
      const yOut = Math.max(0, Math.min(h - 1, y - radius));
      const yIn = Math.max(0, Math.min(h - 1, y + radius + 1));
      acc += tmp[yIn * w + x] - tmp[yOut * w + x];
    }
  }
  return dst;
}

function unwrapReferenceToInk(srcImg, outW, outH) {
  const raw = new Float32Array(outW * outH);
  const validMask = new Uint8Array(outW * outH);

  // Map flat pixel (x, y) on 204-deg x 81mm canvas back to cylindrical photo coordinates
  const halfArcRad = ((WRAP_DEG * 0.5) * Math.PI) / 180.0;
  const maxUsableDeg = 76.5; // Cleanly visible arc inside 01_label_closeup.png before grazing roll-off

  for (let y = 0; y < outH; y++) {
    const v = y / (outH - 1); // 0 = top of label (Z=100mm), 1 = bottom of label (Z=19mm)
    const yCenter = Y_TOP_CENTER + v * (LABEL_H_MM * PX_PER_MM);
    const kSmile = K_SMILE_TOP * (1 - v) + K_SMILE_BOT * v;

    for (let x = 0; x < outW; x++) {
      const u = x / (outW - 1);
      const theta = (u - 0.5) * 2.0 * halfArcRad;
      const deg = Math.abs((theta * 180.0) / Math.PI);
      const idx = y * outW + x;

      if (deg > maxUsableDeg) {
        raw[idx] = 0.92;
        validMask[idx] = 0;
        continue;
      }

      const sx = CYL_XC + CYL_R_PX * Math.sin(theta);
      // Perspective smile correction (flattens cylinder baseline curvature)
      const sy = yCenter + kSmile * (1.0 - Math.cos(theta));

      // Guard against circular crop corners of 01_label_closeup.png at bottom-left / bottom-right
      if (sy < Y_TOP_CENTER + 12 || sy > srcImg.h - 4 || sx < 34 || sx > srcImg.w - 44) {
        raw[idx] = 0.92;
        validMask[idx] = 0;
        continue;
      }

      const val = sampleBicubic(srcImg.gray, srcImg.w, srcImg.h, sx, sy);
      // Exclude bright white circular crop vignette outside bottom corners
      if (v > 0.85 && deg > 66 && val > 0.96) {
        raw[idx] = 0.92;
        validMask[idx] = 0;
        continue;
      }

      raw[idx] = val;
      validMask[idx] = 1;
    }
  }

  // Estimate smooth local paper illumination (2-pass large-radius morphological-like paper background)
  // First clamp dark ink pixels up toward local paper median-ish brightness so ink doesn't darken bg estimate
  const paperEst = new Float32Array(raw.length);
  const roughBg = boxBlurSeparable(raw, outW, outH, Math.round(outW * 0.032));
  for (let i = 0; i < raw.length; i++) {
    paperEst[i] = Math.max(raw[i], roughBg[i]);
  }
  const smoothBg = boxBlurSeparable(paperEst, outW, outH, Math.round(outW * 0.025));

  // Compute angle-compensated archival monochrome ink density in [0, 1]
  // Compensates for grazing paper glare at |theta| > 25 deg where cos(theta) drops
  const rawInk = new Float32Array(outW * outH);
  for (let y = 0; y < outH; y++) {
    const v = y / (outH - 1);
    for (let x = 0; x < outW; x++) {
      const idx = y * outW + x;
      if (!validMask[idx] || v < 0.14) {
        rawInk[idx] = 0.0;
        continue;
      }
      const u = x / (outW - 1);
      const theta = (u - 0.5) * 2.0 * halfArcRad;
      const cosT = Math.max(0.24, Math.cos(theta));
      const bg = Math.max(0.35, smoothBg[idx]);
      const dRaw = Math.max(0.0, 1.0 - Math.min(1.0, raw[idx] / bg));
      // Angle-compensated contrast restoration (recovers grazing-angle ink density on Chevalier, 2013, outer trees)
      const angleBoost = 1.0 + 1.15 * Math.pow(1.0 - cosT, 1.15);
      rawInk[idx] = Math.min(1.0, dRaw * angleBoost);
    }
  }

  // Directional horizontal unsharp-mask deconvolution (compensates for 1/cos(theta) foreshortening softness)
  const blurH = new Float32Array(outW * outH);
  const radU = Math.max(2, Math.round(outW * 0.0022));
  const winU = 2 * radU + 1;
  for (let y = 0; y < outH; y++) {
    const row = y * outW;
    let acc = 0;
    for (let k = -radU; k <= radU; k++) acc += rawInk[row + Math.max(0, Math.min(outW - 1, k))];
    for (let x = 0; x < outW; x++) {
      blurH[row + x] = acc / winU;
      acc += rawInk[row + Math.min(outW - 1, x + radU + 1)] - rawInk[row + Math.max(0, x - radU)];
    }
  }

  const ink = new Float32Array(outW * outH);
  for (let y = 0; y < outH; y++) {
    const v = y / (outH - 1);
    for (let x = 0; x < outW; x++) {
      const idx = y * outW + x;
      if (!validMask[idx] || v < 0.14) {
        ink[idx] = 0.0;
        continue;
      }
      const u = x / (outW - 1);
      const theta = (u - 0.5) * 2.0 * halfArcRad;
      const deg = Math.abs((theta * 180.0) / Math.PI);
      const cosT = Math.max(0.24, Math.cos(theta));

      // Stronger horizontal sharpening toward outer curved edges where foreshortening occurred
      const sharpAmt = 0.45 + 1.15 * (1.0 - cosT);
      let d = rawInk[idx] + sharpAmt * (rawInk[idx] - blurH[idx]);

      const isText = v >= 0.65;
      const floor = isText ? 0.068 : 0.044;
      const gain = isText ? 2.15 : 1.65;
      if (d <= floor) {
        d = 0.0;
      } else {
        d = Math.min(1.0, Math.pow((d - floor) * gain, isText ? 0.82 : 0.90));
      }

      // Soft edge fade at outer usable angle limits
      if (deg > maxUsableDeg - 2.5) {
        d *= Math.max(0, (maxUsableDeg - deg) / 2.5);
      }
      ink[idx] = d;
    }
  }

  return ink;
}

// =============================================================================
// 3. Marching-Squares Contour Tracing -> Smooth Cubic Bezier SVG Paths
// =============================================================================

function traceContoursToSvgPaths(ink, w, h, x0, y0, x1, y1, threshold, scaleX, scaleY, epsilon = 1.15) {
  const bw = x1 - x0;
  const bh = y1 - y0;
  // Build binary grid with 1-px zero border
  const gw = bw + 2;
  const gh = bh + 2;
  const bin = new Uint8Array(gw * gh);
  for (let y = 0; y < bh; y++) {
    const srcRow = (y0 + y) * w + x0;
    const dstRow = (y + 1) * gw + 1;
    for (let x = 0; x < bw; x++) {
      if (ink[srcRow + x] >= threshold) bin[dstRow + x] = 1;
    }
  }

  // Extract directed boundary segments on pixel corners (exact marching squares for binary grid)
  // Using edge map from start vertex key -> array of end vertex keys
  const nextMap = new Map();
  const addEdge = (ax, ay, bx, by) => {
    const k = ay * (gw + 1) + ax;
    const v = by * (gw + 1) + bx;
    let arr = nextMap.get(k);
    if (!arr) {
      arr = [];
      nextMap.set(k, arr);
    }
    arr.push(v);
  };

  for (let y = 0; y < gh - 1; y++) {
    for (let x = 0; x < gw - 1; x++) {
      const a = bin[y * gw + x];
      const b = bin[y * gw + x + 1];
      const c = bin[(y + 1) * gw + x + 1];
      const d = bin[(y + 1) * gw + x];
      const code = (a << 3) | (b << 2) | (c << 1) | d;
      if (code === 0 || code === 15) continue;
      // Mid-edge coordinates doubled to stay exact integers: (2x+1, 2y), etc.
      const top = [2 * x + 1, 2 * y];
      const right = [2 * x + 2, 2 * y + 1];
      const bot = [2 * x + 1, 2 * y + 2];
      const left = [2 * x, 2 * y + 1];
      // Clockwise around filled (1) regions
      switch (code) {
        case 1: addEdge(left[0], left[1], bot[0], bot[1]); break;
        case 2: addEdge(bot[0], bot[1], right[0], right[1]); break;
        case 3: addEdge(left[0], left[1], right[0], right[1]); break;
        case 4: addEdge(right[0], right[1], top[0], top[1]); break;
        case 5:
          addEdge(left[0], left[1], top[0], top[1]);
          addEdge(right[0], right[1], bot[0], bot[1]);
          break;
        case 6: addEdge(bot[0], bot[1], top[0], top[1]); break;
        case 7: addEdge(left[0], left[1], top[0], top[1]); break;
        case 8: addEdge(top[0], top[1], left[0], left[1]); break;
        case 9: addEdge(top[0], top[1], bot[0], bot[1]); break;
        case 10:
          addEdge(top[0], top[1], right[0], right[1]);
          addEdge(bot[0], bot[1], left[0], left[1]);
          break;
        case 11: addEdge(top[0], top[1], right[0], right[1]); break;
        case 12: addEdge(right[0], right[1], left[0], left[1]); break;
        case 13: addEdge(right[0], right[1], bot[0], bot[1]); break;
        case 14: addEdge(bot[0], bot[1], left[0], left[1]); break;
      }
    }
  }

  // Chain segments into closed loops
  const strideV = 2 * (gw + 1);
  // Re-key safely using doubled coordinates
  const adj = new Map();
  for (const [k, list] of nextMap.entries()) {
    // Wait: k used (gw+1), but coords are doubled up to 2*gw! Fix key multiplier!
  }
  return [];
}

function traceContoursClean(ink, w, h, x0, y0, x1, y1, threshold, scaleX, scaleY, epsilon = 1.2) {
  const bw = x1 - x0;
  const bh = y1 - y0;
  const gw = bw + 2;
  const gh = bh + 2;
  const bin = new Uint8Array(gw * gh);
  for (let y = 0; y < bh; y++) {
    const srcRow = (y0 + y) * w + x0;
    const dstRow = (y + 1) * gw + 1;
    for (let x = 0; x < bw; x++) {
      if (ink[srcRow + x] >= threshold) bin[dstRow + x] = 1;
    }
  }

  const S = 2 * gw + 4;
  const adj = new Map();
  const add = (ax, ay, bx, by) => {
    const k = ay * S + ax;
    const v = by * S + bx;
    let arr = adj.get(k);
    if (!arr) { arr = []; adj.set(k, arr); }
    arr.push(v);
  };

  for (let y = 0; y < gh - 1; y++) {
    for (let x = 0; x < gw - 1; x++) {
      const a = bin[y * gw + x];
      const b = bin[y * gw + x + 1];
      const c = bin[(y + 1) * gw + x + 1];
      const d = bin[(y + 1) * gw + x];
      const code = (a << 3) | (b << 2) | (c << 1) | d;
      if (code === 0 || code === 15) continue;
      const tx = 2 * x + 1, ty = 2 * y;
      const rx = 2 * x + 2, ry = 2 * y + 1;
      const bx = 2 * x + 1, by = 2 * y + 2;
      const lx = 2 * x, ly = 2 * y + 1;
      switch (code) {
        case 1: add(lx, ly, bx, by); break;
        case 2: add(bx, by, rx, ry); break;
        case 3: add(lx, ly, rx, ry); break;
        case 4: add(rx, ry, tx, ty); break;
        case 5: add(lx, ly, tx, ty); add(rx, ry, bx, by); break;
        case 6: add(bx, by, tx, ty); break;
        case 7: add(lx, ly, tx, ty); break;
        case 8: add(tx, ty, lx, ly); break;
        case 9: add(tx, ty, bx, by); break;
        case 10: add(tx, ty, rx, ry); add(bx, by, lx, ly); break;
        case 11: add(tx, ty, rx, ry); break;
        case 12: add(rx, ry, lx, ly); break;
        case 13: add(rx, ry, bx, by); break;
        case 14: add(bx, by, lx, ly); break;
      }
    }
  }

  // Ramer-Douglas-Peucker simplification
  function rdp(pts, eps) {
    if (pts.length <= 3) return pts;
    let maxD = 0, idx = 0;
    const [xA, yA] = pts[0];
    const [xB, yB] = pts[pts.length - 1];
    const dx = xB - xA, dy = yB - yA;
    const len2 = dx * dx + dy * dy;
    for (let i = 1; i < pts.length - 1; i++) {
      const [px, py] = pts[i];
      let d;
      if (len2 < 1e-6) {
        d = Math.hypot(px - xA, py - yA);
      } else {
        const t = Math.max(0, Math.min(1, ((px - xA) * dx + (py - yA) * dy) / len2));
        d = Math.hypot(px - (xA + t * dx), py - (yA + t * dy));
      }
      if (d > maxD) { maxD = d; idx = i; }
    }
    if (maxD > eps) {
      const left = rdp(pts.slice(0, idx + 1), eps);
      const right = rdp(pts.slice(idx), eps);
      return left.slice(0, -1).concat(right);
    }
    return [pts[0], pts[pts.length - 1]];
  }

  const dParts = [];
  for (const [startK, arr] of adj.entries()) {
    while (arr.length > 0) {
      const loop = [];
      let cur = startK;
      let next = arr.pop();
      loop.push(cur);
      let guard = 0;
      while (next !== startK && guard++ < 50000) {
        loop.push(next);
        const nxtArr = adj.get(next);
        if (!nxtArr || nxtArr.length === 0) break;
        next = nxtArr.pop();
      }
      if (loop.length < 5) continue; // drop tiny 1px dust specks

      // Convert doubled grid coords to master canvas coordinates
      const pts = loop.map((k) => {
        const py = Math.floor(k / S) * 0.5 - 1.0;
        const px = (k % S) * 0.5 - 1.0;
        return [(x0 + px) * scaleX, (y0 + py) * scaleY];
      });

      // Light Laplacian smoothing (1 pass) before RDP to remove pixel stair-stepping
      const sm = pts.map((_, i) => {
        const p0 = pts[(i - 1 + pts.length) % pts.length];
        const p1 = pts[i];
        const p2 = pts[(i + 1) % pts.length];
        return [0.22 * p0[0] + 0.56 * p1[0] + 0.22 * p2[0], 0.22 * p0[1] + 0.56 * p1[1] + 0.22 * p2[1]];
      });

      const simp = rdp(sm.concat([sm[0]]), epsilon);
      if (simp.length < 4) continue;
      const closed = simp.slice(0, -1);

      // Emit smooth quadratic/line SVG subpath
      let sub = `M${closed[0][0].toFixed(1)} ${closed[0][1].toFixed(1)}`;
      for (let i = 1; i < closed.length; i++) {
        sub += `L${closed[i][0].toFixed(1)} ${closed[i][1].toFixed(1)}`;
      }
      sub += 'Z';
      dParts.push(sub);
    }
  }
  return dParts.join('');
}

// =============================================================================
// 4. Subtle Archival Cotton Paper Texture Generator (Restrained, Zero Excess Grain)
// =============================================================================

function renderLabelMasterPng(inkHigh, outW, outH) {
  const rgb = Buffer.alloc(outW * outH * 3);
  // Warm ivory paper base #f1ede2 (241, 237, 226) -> monochrome charcoal ink #23211e (35, 33, 30)
  const paperR = 241, paperG = 237, paperB = 226;
  const inkR = 34, inkG = 32, inkB = 29;

  // Deterministic fast hash for ultra-subtle cotton-paper micro-variation (+/- 2.5 LSB)
  for (let y = 0; y < outH; y++) {
    // Subtle laid-paper horizontal micro-texture
    const laid = Math.sin(y * 0.42) * 0.9;
    const row = y * outW;
    for (let x = 0; x < outW; x++) {
      let h = (x * 374761393 + y * 668265263) ^ 0x5bf03635;
      h = Math.imul(h ^ (h >>> 13), 1274126177);
      const n = (((h ^ (h >>> 16)) >>> 0) / 4294967295.0 - 0.5) * 3.8 + laid;

      const a = inkHigh[row + x];
      const inv = 1.0 - a;
      const pR = paperR + n;
      const pG = paperG + n * 0.96;
      const pB = paperB + n * 0.90;

      const i = (row + x) * 3;
      rgb[i] = Math.max(0, Math.min(255, Math.round(pR * inv + inkR * a)));
      rgb[i + 1] = Math.max(0, Math.min(255, Math.round(pG * inv + inkG * a)));
      rgb[i + 2] = Math.max(0, Math.min(255, Math.round(pB * inv + inkB * a)));
    }
  }
  return rgb;
}

function renderFlatPreviewPng(masterRgb, mW, mH, pW = 1920, pH = 1080) {
  const out = Buffer.alloc(pW * pH * 3);
  // Quiet warm-stone gallery presentation mat (#ded8cc)
  for (let i = 0; i < pW * pH; i++) {
    out[i * 3] = 222;
    out[i * 3 + 1] = 216;
    out[i * 3 + 2] = 204;
  }

  // Place flat label centered with generous archival margin (1640 x 839 px)
  const cardW = 1640;
  const cardH = Math.round(cardW * (mH / mW));
  const ox = Math.floor((pW - cardW) / 2);
  const oy = Math.floor((pH - cardH) / 2);

  // Soft elevation shadow beneath flat label sheet
  for (let y = oy - 8; y < oy + cardH + 28; y++) {
    for (let x = ox - 8; x < ox + cardW + 20; x++) {
      if (x < 0 || x >= pW || y < 0 || y >= pH) continue;
      const dx = Math.max(0, ox - x, x - (ox + cardW));
      const dy = Math.max(0, (oy + 10) - y, y - (oy + cardH + 10));
      const dist = Math.hypot(dx, dy);
      if (dist < 24) {
        const sh = 1.0 - 0.14 * Math.pow(1.0 - dist / 24, 2.0);
        const idx = (y * pW + x) * 3;
        out[idx] = Math.round(out[idx] * sh);
        out[idx + 1] = Math.round(out[idx + 1] * sh);
        out[idx + 2] = Math.round(out[idx + 2] * sh);
      }
    }
  }

  // Area-averaged downsample of 4096x2096 master onto 1640x839 preview card
  for (let y = 0; y < cardH; y++) {
    const sy0 = Math.floor((y * mH) / cardH);
    const sy1 = Math.max(sy0 + 1, Math.floor(((y + 1) * mH) / cardH));
    for (let x = 0; x < cardW; x++) {
      const sx0 = Math.floor((x * mW) / cardW);
      const sx1 = Math.max(sx0 + 1, Math.floor(((x + 1) * mW) / cardW));
      let r = 0, g = 0, b = 0, cnt = 0;
      for (let sy = sy0; sy < sy1; sy++) {
        for (let sx = sx0; sx < sx1; sx++) {
          const si = (sy * mW + sx) * 3;
          r += masterRgb[si];
          g += masterRgb[si + 1];
          b += masterRgb[si + 2];
          cnt++;
        }
      }
      const di = ((oy + y) * pW + (ox + x)) * 3;
      out[di] = Math.round(r / cnt);
      out[di + 1] = Math.round(g / cnt);
      out[di + 2] = Math.round(b / cnt);
    }
  }
  return out;
}

// =============================================================================
// 5. Main Pipeline Execution
// =============================================================================

fs.mkdirSync(OUT_DIR, { recursive: true });
console.log('[Label V1] Loading lossless reference BMP...');
const src = readBmpGray(SRC_BMP);

// Work at 2048 x 1048 for clean vector tracing, and 4096 x 2096 for high-res raster master
console.log('[Label V1] Performing cylindrical de-warping & illumination normalization...');
const vecW = 2048, vecH = 1048;
const inkVec = unwrapReferenceToInk(src, vecW, vecH);
const inkMaster = unwrapReferenceToInk(src, MASTER_W, MASTER_H);

// Layer vertical & horizontal crop bounds on 2048 x 1048 unwrapped grid
// (Measured directly from 01_label_closeup.png vertical proportions)
const LAYERS = {
  estate:     { x0: 250, y0: 150, x1: 1800, y1: 685 }, // Manor house, tower, annex, trees
  wineName:   { x0: 260, y0: 686, x1: 1790, y1: 828 }, // Chevalier - Montrachet 2013
  grandCru:   { x0: 650, y0: 822, x1: 1380, y1: 888 }, // Grand Cru
  appellation:{ x0: 450, y0: 882, x1: 1580, y1: 944 }, // Appellation Chevalier - Montrachet Controlee
  producer:   { x0: 250, y0: 942, x1: 1800, y1: 1028 }, // Mis en Bouteille... S.C. du Domaine d'Auvenay, 21190 Meursault, France
  wordmark:   { x0: 820, y0: 944, x1: 1275, y1: 1024 }, // Isolated "Domaine d'Auvenay" calligraphic lettering
};

const sX = MASTER_W / vecW;
const sY = MASTER_H / vecH;

console.log('[Label V1] Tracing archival vector paths (multi-tone engraving + crisp calligraphy)...');
// Two-tone engraving vectorization preserves delicate pale tree/roof shading + crisp dark architectural linework!
const estateLightD = traceContoursClean(inkVec, vecW, vecH, LAYERS.estate.x0, LAYERS.estate.y0, LAYERS.estate.x1, LAYERS.estate.y1, 0.14, sX, sY, 1.35);
const estateMidD   = traceContoursClean(inkVec, vecW, vecH, LAYERS.estate.x0, LAYERS.estate.y0, LAYERS.estate.x1, LAYERS.estate.y1, 0.30, sX, sY, 1.20);
const estateDarkD  = traceContoursClean(inkVec, vecW, vecH, LAYERS.estate.x0, LAYERS.estate.y0, LAYERS.estate.x1, LAYERS.estate.y1, 0.50, sX, sY, 1.05);

// Crisp calligraphic typography vector layers
const wineNameD    = traceContoursClean(inkVec, vecW, vecH, LAYERS.wineName.x0, LAYERS.wineName.y0, LAYERS.wineName.x1, LAYERS.wineName.y1, 0.28, sX, sY, 0.95);
const grandCruD    = traceContoursClean(inkVec, vecW, vecH, LAYERS.grandCru.x0, LAYERS.grandCru.y0, LAYERS.grandCru.x1, LAYERS.grandCru.y1, 0.28, sX, sY, 0.95);
const appellationD = traceContoursClean(inkVec, vecW, vecH, LAYERS.appellation.x0, LAYERS.appellation.y0, LAYERS.appellation.x1, LAYERS.appellation.y1, 0.26, sX, sY, 0.95);
const producerD    = traceContoursClean(inkVec, vecW, vecH, LAYERS.producer.x0, LAYERS.producer.y0, LAYERS.producer.x1, LAYERS.producer.y1, 0.24, sX, sY, 0.95);
const wordmarkD    = traceContoursClean(inkVec, vecW, vecH, LAYERS.wordmark.x0, LAYERS.wordmark.y0, LAYERS.wordmark.x1, LAYERS.wordmark.y1, 0.24, sX, sY, 0.90);

// 1. Write standalone estate-illustration.svg
const estateSvg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="500 300 3100 1080" width="3100" height="1080">
  <title>Domaine d'Auvenay — Authentic Estate Engraving (2013 Reference Reconstruction)</title>
  <g id="estate-engraving" fill-rule="evenodd">
    <path id="engraving-light-tone" fill="#23211e" fill-opacity="0.28" d="${estateLightD}"/>
    <path id="engraving-mid-tone" fill="#23211e" fill-opacity="0.52" d="${estateMidD}"/>
    <path id="engraving-dark-lines" fill="#23211e" fill-opacity="0.90" d="${estateDarkD}"/>
  </g>
</svg>
`;
fs.writeFileSync(path.join(OUT_DIR, 'estate-illustration.svg'), estateSvg);

// 2. Write standalone typography-wordmark-dauvenay.svg
const wordmarkSvg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="1640 1888 910 160" width="910" height="160">
  <title>Domaine d'Auvenay — Authentic 2013 Label Calligraphic Wordmark</title>
  <g id="wordmark-dauvenay" fill-rule="evenodd">
    <path fill="#23211e" d="${wordmarkD}"/>
  </g>
</svg>
`;
fs.writeFileSync(path.join(OUT_DIR, 'typography-wordmark-dauvenay.svg'), wordmarkSvg);

// 3. Write separated typography-all.svg
const typoAllSvg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${MASTER_W} ${MASTER_H}" width="${MASTER_W}" height="${MASTER_H}">
  <title>Domaine d'Auvenay Chevalier-Montrachet 2013 — Separated Typography Layers</title>
  <g id="layer-wine-name-vintage" fill="#23211e" fill-rule="evenodd"><path d="${wineNameD}"/></g>
  <g id="layer-grand-cru" fill="#23211e" fill-rule="evenodd"><path d="${grandCruD}"/></g>
  <g id="layer-appellation" fill="#23211e" fill-rule="evenodd"><path d="${appellationD}"/></g>
  <g id="layer-producer-location" fill="#23211e" fill-rule="evenodd"><path d="${producerD}"/></g>
</svg>
`;
fs.writeFileSync(path.join(OUT_DIR, 'typography-all.svg'), typoAllSvg);

// 4. Write complete flat label-master.svg (158.26 mm x 81.00 mm = 4096 x 2096)
const masterSvg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${MASTER_W} ${MASTER_H}" width="158.26mm" height="81.00mm">
  <title>Domaine d'Auvenay — Chevalier-Montrachet Grand Cru 2013 (Flat Label Master V1)</title>
  <rect id="paper-ivory-base" x="0" y="0" width="${MASTER_W}" height="${MASTER_H}" fill="#f1ede2"/>
  <g id="layer-estate-illustration" fill-rule="evenodd">
    <path id="engraving-light-tone" fill="#23211e" fill-opacity="0.28" d="${estateLightD}"/>
    <path id="engraving-mid-tone" fill="#23211e" fill-opacity="0.52" d="${estateMidD}"/>
    <path id="engraving-dark-lines" fill="#23211e" fill-opacity="0.90" d="${estateDarkD}"/>
  </g>
  <g id="layer-typography" fill="#23211e" fill-rule="evenodd">
    <g id="wine-name-vintage"><path d="${wineNameD}"/></g>
    <g id="grand-cru"><path d="${grandCruD}"/></g>
    <g id="appellation"><path d="${appellationD}"/></g>
    <g id="producer-location"><path d="${producerD}"/></g>
  </g>
</svg>
`;
fs.writeFileSync(path.join(OUT_DIR, 'label-master.svg'), masterSvg);

// 5. Render high-resolution 4096 x 2096 archival flat label-master.png
console.log('[Label V1] Rendering 4096x2096 archival label-master.png...');
const masterRgb = renderLabelMasterPng(inkMaster, MASTER_W, MASTER_H);
writePngRgb(path.join(OUT_DIR, 'label-master.png'), MASTER_W, MASTER_H, masterRgb);

// 6. Render 1920 x 1080 flat-preview.png
console.log('[Label V1] Rendering 1920x1080 flat-preview.png...');
const previewRgb = renderFlatPreviewPng(masterRgb, MASTER_W, MASTER_H, 1920, 1080);
writePngRgb(path.join(OUT_DIR, 'flat-preview.png'), 1920, 1080, previewRgb);

for (const fn of [
  'label-master.png',
  'label-master.svg',
  'estate-illustration.svg',
  'typography-all.svg',
  'typography-wordmark-dauvenay.svg',
  'flat-preview.png',
]) {
  const sz = fs.statSync(path.join(OUT_DIR, fn)).size;
  console.log(`  [Wrote] ${fn}: ${(sz / 1024).toFixed(1)} KB`);
}
