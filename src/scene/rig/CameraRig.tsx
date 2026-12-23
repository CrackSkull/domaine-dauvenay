import { useEffect, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { scrollBridge } from '@/animation/scrollBridge';
import { CHAPTER_01_TIMELINE } from '@/chapters/01-grand-cru/grandCru.motion';
import { clamp, damp } from '@/utils/math';

interface CameraRigProps {
  prefersReducedMotion: boolean;
}

/**
 * Reversible Stage F / F.1 controls:
 *   - Set ENABLE_STAGE_F_CLOSEUP = false to revert to wide hero settle.
 *   - Set ACTIVE_CLOSEUP_PACING = 'F' to compare against original Stage F linear dolly.
 */
const ENABLE_STAGE_F_CLOSEUP = true;
const ACTIVE_CLOSEUP_PACING: 'F' | 'F1' = 'F1';

/**
 * Frame-rate-independent scroll-to-camera damping speed:
 *   - Stage F  : 5.2 (chased fast trackpad flicks too closely)
 *   - Stage F.1: 3.2 (weighted, fluid cinema dolly while staying responsive & reversible)
 */
const CAMERA_DAMP_SPEED = ACTIVE_CLOSEUP_PACING === 'F1' ? 3.2 : 5.2;

/**
 * Verified Blender 4.5.17 Camera_Primary keyframes converted from Z-up to Three.js Y-up:
 *   (bx, by, bz) -> (bx, bz, -by)
 *   f=1:   cam (2.160, 1.380, 3.650) -> target (-0.220, 1.240, -1.150)  [d = 5.27 m]
 *   f=48:  cam (1.260, 1.350, 2.520) -> target (-0.180, 1.220, -1.150)  [d = 3.88 m]
 *   f=95:  cam (1.220, 1.310, 1.250) -> target (-0.140, 1.210, -1.150)  [d = 2.69 m]
 *   f=150: cam (1.420, 1.280, 0.350) -> target (-0.140, 1.210, -1.150)  [d = 2.07 m, az = 43.4 deg]
 */
const CAMERA_POSITION_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(2.16, 1.38, 3.65),
    new THREE.Vector3(1.26, 1.35, 2.52),
    new THREE.Vector3(1.22, 1.31, 1.25),
    new THREE.Vector3(1.42, 1.28, 0.35),
  ],
  false,
  'centripetal',
);

const CAMERA_TARGET_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(-0.22, 1.24, -1.15),
    new THREE.Vector3(-0.18, 1.22, -1.15),
    new THREE.Vector3(-0.14, 1.21, -1.15),
    new THREE.Vector3(-0.14, 1.21, -1.15),
  ],
  false,
  'centripetal',
);

/** Preserved Stage F linear spline (rollback reference). */
const CLOSEUP_POSITION_CURVE_F = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(1.42, 1.28, 0.35),
    new THREE.Vector3(1.04, 1.255, -0.18),
    new THREE.Vector3(0.678, 1.225, -0.621),
  ],
  false,
  'centripetal',
);

const CLOSEUP_TARGET_CURVE_F = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(-0.14, 1.21, -1.15),
    new THREE.Vector3(-0.095, 1.208, -1.15),
    new THREE.Vector3(-0.045, 1.205, -1.15),
  ],
  false,
  'centripetal',
);

/**
 * Stage F.1 perceptual-scale exponential dolly constants.
 * Interpolates radial distance from bottle centre (0, 1.228, -1.15) exponentially:
 *   r(u) = rHero * (rCloseup / rHero)^u
 * so apparent screen-space bottle scale (proportional to 1/r) grows at a uniform,
 * unhurried rate with zero visual lunge as the camera approaches the bottle.
 * Endpoints match f=150 (1.420, 1.280, 0.350) and Stage F (0.678, 1.225, -0.621) exactly.
 */
const BOTTLE_AXIS_X = 0.0;
const BOTTLE_AXIS_Z = -1.15;
const HERO_POS = { x: 1.42, y: 1.28, z: 0.35 };
const CLOSEUP_POS = { x: 0.678, y: 1.225, z: -0.621 };
const HERO_TARGET = new THREE.Vector3(-0.14, 1.21, -1.15);
const CLOSEUP_TARGET = new THREE.Vector3(-0.045, 1.205, -1.15);

const HERO_RADIUS = Math.hypot(HERO_POS.x - BOTTLE_AXIS_X, HERO_POS.z - BOTTLE_AXIS_Z);
const CLOSEUP_RADIUS = Math.hypot(
  CLOSEUP_POS.x - BOTTLE_AXIS_X,
  CLOSEUP_POS.z - BOTTLE_AXIS_Z,
);
const HERO_AZIMUTH = Math.atan2(HERO_POS.x - BOTTLE_AXIS_X, HERO_POS.z - BOTTLE_AXIS_Z);
const CLOSEUP_AZIMUTH = Math.atan2(
  CLOSEUP_POS.x - BOTTLE_AXIS_X,
  CLOSEUP_POS.z - BOTTLE_AXIS_Z,
);

/** Blender 50 mm lens on 36 mm sensor -> horizontal FOV = 39.598 deg. */
const BASE_VFOV_DEG = 22.895;
const REFERENCE_ASPECT = 16 / 9;
const TAN_HALF_HFOV =
  Math.tan(THREE.MathUtils.degToRad(BASE_VFOV_DEG * 0.5)) * REFERENCE_ASPECT;

function easeInOutSine(t: number): number {
  return -(Math.cos(Math.PI * t) - 1) * 0.5;
}

/** C2-continuous quintic smootherstep (zero velocity AND zero acceleration at 0 and 1). */
function smootherstep(t: number): number {
  return t * t * t * (t * (t * 6 - 15) + 10);
}

function evaluateCameraPose(
  openingProgress: number,
  prefersReducedMotion: boolean,
  outPos: THREE.Vector3,
  outTarget: THREE.Vector3,
): void {
  if (prefersReducedMotion) {
    CAMERA_POSITION_CURVE.getPoint(1, outPos);
    CAMERA_TARGET_CURVE.getPoint(1, outTarget);
    return;
  }

  const revealT = clamp(
    openingProgress / CHAPTER_01_TIMELINE.cameraRevealEnd,
    0,
    1,
  );

  if (!ENABLE_STAGE_F_CLOSEUP || openingProgress <= CHAPTER_01_TIMELINE.closeupStart) {
    CAMERA_POSITION_CURVE.getPoint(revealT, outPos);
    CAMERA_TARGET_CURVE.getPoint(revealT, outTarget);
    return;
  }

  const rawCloseupT = clamp(
    (openingProgress - CHAPTER_01_TIMELINE.closeupStart) /
      (CHAPTER_01_TIMELINE.closeupEnd - CHAPTER_01_TIMELINE.closeupStart),
    0,
    1,
  );

  if (ACTIVE_CLOSEUP_PACING === 'F') {
    const easedF = easeInOutSine(rawCloseupT);
    CLOSEUP_POSITION_CURVE_F.getPoint(easedF, outPos);
    CLOSEUP_TARGET_CURVE_F.getPoint(easedF, outTarget);
    return;
  }

  // Stage F.1: C2 quintic smootherstep + exponential radial dolly
  const u = smootherstep(rawCloseupT);
  const r = HERO_RADIUS * Math.pow(CLOSEUP_RADIUS / HERO_RADIUS, u);
  const az = THREE.MathUtils.lerp(HERO_AZIMUTH, CLOSEUP_AZIMUTH, u);
  const y = THREE.MathUtils.lerp(HERO_POS.y, CLOSEUP_POS.y, u);

  outPos.set(
    BOTTLE_AXIS_X + r * Math.sin(az),
    y,
    BOTTLE_AXIS_Z + r * Math.cos(az),
  );
  outTarget.lerpVectors(HERO_TARGET, CLOSEUP_TARGET, u);
}

export function CameraRig({ prefersReducedMotion }: CameraRigProps) {
  const { camera, size } = useThree();

  const smoothedProgress = useRef<number>(prefersReducedMotion ? 1 : 0);
  const posScratch = useRef(new THREE.Vector3());
  const targetScratch = useRef(new THREE.Vector3());

  // Adapt vertical FOV on narrow/portrait viewports so horizontal composition
  // preserves both the tall window bay and the bottle without cropping.
  useEffect(() => {
    if (!(camera instanceof THREE.PerspectiveCamera)) return;
    const aspect = size.width / Math.max(size.height, 1);
    let nextFov = BASE_VFOV_DEG;

    if (aspect < REFERENCE_ASPECT) {
      const fittedVfov = THREE.MathUtils.radToDeg(
        2 * Math.atan(TAN_HALF_HFOV / Math.max(aspect, 0.45)),
      );
      nextFov = clamp(fittedVfov, BASE_VFOV_DEG, 44);
    }

    if (Math.abs(camera.fov - nextFov) > 0.01) {
      camera.fov = nextFov;
      camera.updateProjectionMatrix();
    }
  }, [camera, size.width, size.height]);

  // Snap to initial frame on mount
  useEffect(() => {
    const initialProgress = prefersReducedMotion
      ? 1
      : clamp(scrollBridge.current.openingProgress, 0, 1);
    smoothedProgress.current = initialProgress;
    evaluateCameraPose(
      initialProgress,
      prefersReducedMotion,
      posScratch.current,
      targetScratch.current,
    );
    camera.position.copy(posScratch.current);
    camera.lookAt(targetScratch.current);
  }, [camera, prefersReducedMotion]);

  useFrame((_, delta) => {
    const rawProgress = prefersReducedMotion
      ? 1
      : clamp(scrollBridge.current.openingProgress, 0, 1);

    if (prefersReducedMotion) {
      smoothedProgress.current = 1;
    } else {
      smoothedProgress.current = damp(
        smoothedProgress.current,
        rawProgress,
        CAMERA_DAMP_SPEED,
        delta,
      );
    }

    evaluateCameraPose(
      smoothedProgress.current,
      prefersReducedMotion,
      posScratch.current,
      targetScratch.current,
    );

    camera.position.copy(posScratch.current);
    camera.lookAt(targetScratch.current);
  });

  return null;
}
