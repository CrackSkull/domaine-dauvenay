import { memo, Suspense, type CSSProperties } from 'react';
import { Canvas } from '@react-three/fiber';
import * as THREE from 'three';
import { ExperienceRoot } from './ExperienceRoot';

interface ExperienceCanvasProps {
  prefersReducedMotion: boolean;
}

const CANVAS_DPR: [number, number] = [1, 2];

/**
 * Matches Blender Camera_Primary: 50 mm lens on 36 mm full-frame sensor
 * -> 22.895 deg vertical FOV at 16:9 landscape aspect ratio.
 */
const CANVAS_CAMERA = {
  fov: 22.895,
  near: 0.05,
  far: 100,
  position: [2.16, 1.38, 3.65] as [number, number, number],
};

const CANVAS_GL = {
  antialias: true,
  powerPreference: 'high-performance' as const,
  toneMapping: THREE.ACESFilmicToneMapping,
  toneMappingExposure: 1.05,
};

const CANVAS_STYLE: CSSProperties = {
  width: '100%',
  height: '100%',
};

export const ExperienceCanvas = memo(function ExperienceCanvas({
  prefersReducedMotion,
}: ExperienceCanvasProps) {
  return (
    <Canvas
      shadows
      dpr={CANVAS_DPR}
      camera={CANVAS_CAMERA}
      gl={CANVAS_GL}
      style={CANVAS_STYLE}
    >
      <Suspense fallback={null}>
        <ExperienceRoot prefersReducedMotion={prefersReducedMotion} />
      </Suspense>
    </Canvas>
  );
});
