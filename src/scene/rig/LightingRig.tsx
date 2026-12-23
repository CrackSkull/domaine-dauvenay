import { useEffect, useMemo, useRef } from 'react';
import { Environment, Lightformer } from '@react-three/drei';
import * as THREE from 'three';

/**
 * Stage D — Procedural IBL evaluation toggle & intensity (one-line rollback).
 * Set ENABLE_PROCEDURAL_IBL = false to revert immediately to pre-Stage-D lighting
 * for A/B comparison without touching any bottle materials or directional lights.
 */
const ENABLE_PROCEDURAL_IBL = true;
const PROCEDURAL_IBL_INTENSITY = 0.42;

/**
 * Real-time lighting matching the approved Blender Chapter 01 daylight setup:
 * - Principal warm directional sunlight entering through the -X French windows
 *   along the verified Blender vector (dx=+5.5, dy=-3.6, dz=-2.0 in Three.js Y-up).
 * - Restrained cool-neutral sky / warm limestone bounce fill compensating for
 *   real-time rendering vs multi-bounce Cycles path tracing.
 * - Stage D: Single-frame baked procedural PMREM environment (frames={1}, 256px)
 *   aligned to the -X tall French casement windows and warm ivory gallery walls
 *   so dielectric glass and satin wax catch authentic architectural reflections
 *   with zero external HDRI downloads and negligible per-frame GPU cost.
 */
export function LightingRig() {
  const sunRef = useRef<THREE.DirectionalLight | null>(null);
  const sunTarget = useMemo(() => {
    const target = new THREE.Object3D();
    target.position.set(0, 1.0, -1.15);
    return target;
  }, []);

  useEffect(() => {
    const sun = sunRef.current;
    if (!sun) return;
    sun.target = sunTarget;
    sunTarget.updateMatrixWorld();
  }, [sunTarget]);

  return (
    <>
      {ENABLE_PROCEDURAL_IBL && (
        <Environment
          resolution={256}
          frames={1}
          environmentIntensity={PROCEDURAL_IBL_INTENSITY}
        >
          {/* Left -X tall French casement window bays (primary specular reflection source) */}
          <Lightformer
            form="rect"
            intensity={2.4}
            color="#f8f5ee"
            position={[-8, 2.2, -1.6]}
            rotation={[0, Math.PI / 2, 0]}
            scale={[1.5, 4.4, 1]}
          />
          <Lightformer
            form="rect"
            intensity={2.0}
            color="#f6f3ec"
            position={[-8, 2.2, 1.4]}
            rotation={[0, Math.PI / 2, 0]}
            scale={[1.5, 4.4, 1]}
          />

          {/* Warm ivory limestone back exhibition wall & right gallery wall bounce */}
          <Lightformer
            form="rect"
            intensity={0.55}
            color="#e6ded0"
            position={[0, 1.8, -8]}
            scale={[10, 5, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.45}
            color="#dfd6c6"
            position={[8, 1.8, 0]}
            rotation={[0, -Math.PI / 2, 0]}
            scale={[10, 5, 1]}
          />

          {/* Soft limestone floor bounce & chalky ceiling fill */}
          <Lightformer
            form="rect"
            intensity={0.5}
            color="#d8ccb8"
            position={[0, -5, 0]}
            rotation={[-Math.PI / 2, 0, 0]}
            scale={[12, 12, 1]}
          />
          <Lightformer
            form="rect"
            intensity={0.6}
            color="#f0ebe1"
            position={[0, 7, 0]}
            rotation={[Math.PI / 2, 0, 0]}
            scale={[10, 10, 1]}
          />
        </Environment>
      )}

      <primitive object={sunTarget} />
      {/* Principal directional sunlight entering through -X tall window bays */}
      <directionalLight
        ref={sunRef}
        position={[-11.0, 8.2, 2.85]}
        intensity={3.1}
        color="#fff3e0"
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-camera-near={1}
        shadow-camera-far={28}
        shadow-camera-left={-6.5}
        shadow-camera-right={6.5}
        shadow-camera-top={6.5}
        shadow-camera-bottom={-6.5}
        shadow-bias={-0.0003}
        shadow-normalBias={0.025}
      />

      {/* Restrained cool-neutral sky fill & warm limestone floor bounce */}
      <hemisphereLight args={['#eef3fa', '#ddd1bf', 1.25]} />

      {/* Subtle ambient lift preserving bright editorial limestone clarity */}
      <ambientLight intensity={0.38} color="#f5eee2" />

      {/* Soft interior window bounce (shadowless) simulating Cycles wall bounce */}
      <directionalLight
        position={[-3.2, 1.8, 0.8]}
        intensity={0.42}
        color="#f7efe3"
      />
    </>
  );
}
