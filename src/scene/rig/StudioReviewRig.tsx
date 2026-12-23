import { useEffect, useMemo, useRef } from 'react';
import { ContactShadows, Environment, Lightformer } from '@react-three/drei';
import * as THREE from 'three';

type StudioPresetKey = 'm1_3' | 'a' | 'b' | 'c' | 'm1' | 'm1_1';

function getStudioPreset(): StudioPresetKey {
  if (typeof window === 'undefined') return 'm1_3';
  const raw = new URLSearchParams(window.location.search)
    .get('preset')
    ?.toLowerCase();
  if (
    raw === 'm1_3' ||
    raw === 'a' ||
    raw === 'b' ||
    raw === 'c' ||
    raw === 'm1' ||
    raw === 'm1_1'
  ) {
    return raw;
  }
  return 'm1_3';
}

/**
 * Stage M1.3 — Refined studio lighting (`?studio=1` or `?studio=1&preset=m1_3`),
 * built on the approved Test B foundation while preserving `a`, `b`, `c`, `m1`,
 * and `m1_1` as instant rollback options.
 *
 * Isolated exclusively in `StudioReviewRig.tsx` — zero changes to
 * `GrandCruBottle.tsx`, `LightingRig.tsx`, `CameraRig.tsx`, or default gallery.
 */
export function StudioReviewRig() {
  const preset = useMemo(() => getStudioPreset(), []);

  if (preset === 'm1') {
    return <StudioM1Legacy />;
  }
  if (preset === 'm1_1') {
    return <StudioM1_1Legacy />;
  }
  if (preset === 'a' || preset === 'b' || preset === 'c') {
    return <StudioM1_2Test variant={preset} />;
  }
  return <StudioM1_3Refined />;
}

/**
 * Stage M1.3 refined studio rig (Test B baseline + soft octabox shaping + restrained rim):
 *   - Replaces hard-edged rectangular Lightformers with soft circular octaboxes
 *     so glass reflections curve smoothly with zero rectangular card edges.
 *   - Reduces direct key/fill intensities slightly (1.75->1.45, 0.42->0.36) to
 *     eliminate concentrated specular hotspots while preserving warm olive-amber depth.
 *   - Borrows restrained Test C rim (~45% strength: 0.35 dir + 0.42 soft rim circle)
 *     plus a faint PMREM-only rear glow for natural silhouette & empty-neck readability.
 */
function StudioM1_3Refined() {
  const keyRef = useRef<THREE.DirectionalLight | null>(null);
  const keyTarget = useMemo(() => {
    const target = new THREE.Object3D();
    target.position.set(0, 1.22, -1.15);
    return target;
  }, []);

  useEffect(() => {
    const key = keyRef.current;
    if (!key) return;
    key.target = keyTarget;
    keyTarget.updateMatrixWorld();
  }, [keyTarget]);

  return (
    <>
      {/* Seamless dark charcoal studio void */}
      <color attach="background" args={['#161616']} />

      {/* Restrained single-frame PMREM with curved circular softboxes (zero rect card edges) */}
      <Environment resolution={256} frames={1} environmentIntensity={0.44}>
        <color attach="background" args={['#202020']} />

        {/* Broad, soft circular studio octabox (front-left) + gentle outer diffusion feather */}
        <Lightformer
          form="circle"
          intensity={1.35}
          color="#fff9ee"
          position={[-4.8, 2.2, 1.4]}
          rotation={[0, Math.PI * 0.38, 0]}
          scale={[3.4, 5.2, 1]}
        />
        <Lightformer
          form="circle"
          intensity={0.35}
          color="#f4eee0"
          position={[-5.2, 2.1, 1.6]}
          rotation={[0, Math.PI * 0.38, 0]}
          scale={[6.2, 6.8, 1]}
        />

        {/* Restrained broad right fill card (Test B foundation, softened to circular) */}
        <Lightformer
          form="circle"
          intensity={0.34}
          color="#eae6de"
          position={[4.8, 1.9, 0.9]}
          rotation={[0, -Math.PI * 0.42, 0]}
          scale={[4.2, 5.0, 1]}
        />

        {/* Restrained right-rear rim glow (~50% of Test C) for gentle silhouette separation */}
        <Lightformer
          form="circle"
          intensity={0.42}
          color="#f2ece0"
          position={[4.8, 2.3, -3.2]}
          rotation={[0, -Math.PI * 0.65, 0]}
          scale={[3.2, 4.8, 1]}
        />

        {/* Subtle PMREM-only rear diffusion aiding empty-neck glass readability without brightening backdrop */}
        <Lightformer
          form="circle"
          intensity={0.38}
          color="#d8d0be"
          position={[-0.2, 1.45, -7.5]}
          scale={[3.0, 4.2, 1]}
        />

        {/* Soft overhead crown diffuser for warm satin wax contour */}
        <Lightformer
          form="circle"
          intensity={0.42}
          color="#f5f0e6"
          position={[-0.6, 6.5, 0.4]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[4.8, 4.8, 1]}
        />
      </Environment>

      <primitive object={keyTarget} />

      {/* Softened front-left key (1.75 -> 1.45) to reduce specular hotspots & preserve amber depth */}
      <directionalLight
        ref={keyRef}
        position={[-2.6, 3.0, 3.2]}
        intensity={1.45}
        color="#fff8eb"
      />

      {/* Restrained right fill (Test B foundation: 0.42 -> 0.36) */}
      <directionalLight
        position={[3.6, 1.8, 2.4]}
        intensity={0.36}
        color="#f2efe8"
      />

      {/* Gentle right-rear rim (~45% of Test C: 0.75 -> 0.35) for subtle glass & wax edge separation */}
      <directionalLight
        position={[2.8, 2.4, -3.4]}
        intensity={0.35}
        color="#fff4df"
      />

      {/* Low ambient floor preserving deep olive-brown lower body & rich contrast */}
      <ambientLight intensity={0.09} color="#f2ede4" />
    </>
  );
}

function StudioM1_2Test({ variant }: { variant: 'a' | 'b' | 'c' }) {
  const keyRef = useRef<THREE.DirectionalLight | null>(null);
  const keyTarget = useMemo(() => {
    const target = new THREE.Object3D();
    target.position.set(0, 1.22, -1.15);
    return target;
  }, []);

  useEffect(() => {
    const key = keyRef.current;
    if (!key) return;
    key.target = keyTarget;
    keyTarget.updateMatrixWorld();
  }, [keyTarget]);

  return (
    <>
      {/* Seamless neutral charcoal void — no floor plane or ContactShadows horizon */}
      <color attach="background" args={['#161616']} />

      {/* Restrained single-frame PMREM (0.45 matches Stage D's reflection restraint) */}
      <Environment resolution={256} frames={1} environmentIntensity={0.45}>
        <color attach="background" args={['#1e1e1e']} />

        {/* Single coherent vertical softbox (~26 deg horizontal wrap, no giant slab) */}
        <Lightformer
          form="rect"
          intensity={1.7}
          color="#fffaf0"
          position={[-4.4, 2.1, 1.0]}
          rotation={[0, Math.PI * 0.4, 0]}
          scale={[2.2, 5.2, 1]}
        />

        {/* Subtle overhead soft diffuser for the wax crown (low intensity, no hotspot) */}
        <Lightformer
          form="circle"
          intensity={0.45}
          color="#f5f0e6"
          position={[-0.6, 6.5, 0.4]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[4.5, 4.5, 1]}
        />

        {/* Test B only: restrained broad right fill card */}
        {variant === 'b' && (
          <Lightformer
            form="rect"
            intensity={0.38}
            color="#eae6de"
            position={[4.8, 1.9, 0.8]}
            rotation={[0, -Math.PI * 0.42, 0]}
            scale={[3.6, 4.8, 1]}
          />
        )}

        {/* Test C only: restrained right-rear rim strip for glass/neck silhouette separation */}
        {variant === 'c' && (
          <Lightformer
            form="rect"
            intensity={0.85}
            color="#f5efe2"
            position={[4.6, 2.2, -3.2]}
            rotation={[0, -Math.PI * 0.65, 0]}
            scale={[2.4, 5.2, 1]}
          />
        )}
      </Environment>

      <primitive object={keyTarget} />

      {/* Single primary softbox key light — preserves deep olive-amber contrast */}
      <directionalLight
        ref={keyRef}
        position={[-2.6, 3.0, 3.2]}
        intensity={1.75}
        color="#fff8eb"
      />

      {/* Test B only: restrained warm-neutral fill */}
      {variant === 'b' && (
        <directionalLight
          position={[3.6, 1.8, 2.4]}
          intensity={0.42}
          color="#f2efe8"
        />
      )}

      {/* Test C only: restrained right-rear rim directional light */}
      {variant === 'c' && (
        <directionalLight
          position={[2.8, 2.4, -3.4]}
          intensity={0.75}
          color="#fff3dc"
        />
      )}

      {/* Minimal ambient floor so deep olive shadows stay rich rather than flat mustard */}
      <ambientLight intensity={0.08} color="#f2ede4" />
    </>
  );
}

/** Preserved M1 baseline (`?studio=1&preset=m1`) for rollback comparison. */
function StudioM1Legacy() {
  const keyRef = useRef<THREE.DirectionalLight | null>(null);
  const keyTarget = useMemo(() => {
    const target = new THREE.Object3D();
    target.position.set(0, 1.2, -1.15);
    return target;
  }, []);

  useEffect(() => {
    const key = keyRef.current;
    if (!key) return;
    key.target = keyTarget;
    keyTarget.updateMatrixWorld();
  }, [keyTarget]);

  return (
    <>
      <color attach="background" args={['#161616']} />
      <Environment resolution={256} frames={1} environmentIntensity={0.85}>
        <color attach="background" args={['#161616']} />
        <Lightformer
          form="rect"
          intensity={3.0}
          color="#fffcf5"
          position={[-6.0, 2.0, -0.5]}
          rotation={[0, Math.PI / 2, 0]}
          scale={[2.2, 6.0, 1]}
        />
        <Lightformer
          form="rect"
          intensity={1.2}
          color="#e8ecf2"
          position={[5.5, 2.2, -3.5]}
          rotation={[0, -Math.PI * 0.65, 0]}
          scale={[1.0, 5.2, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.55}
          color="#f4f2ec"
          position={[0, 7.0, -1.0]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[6.0, 6.0, 1]}
        />
      </Environment>
      <mesh
        position={[0, 1.0795, -1.15]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow
      >
        <circleGeometry args={[1.8, 64]} />
        <meshStandardMaterial color="#171717" roughness={0.88} metalness={0.0} />
      </mesh>
      <primitive object={keyTarget} />
      <directionalLight
        ref={keyRef}
        position={[-4.5, 3.8, 3.2]}
        intensity={2.2}
        color="#fff9ee"
        castShadow
      />
      <directionalLight position={[4.0, 2.0, 2.5]} intensity={0.55} color="#eef2f8" />
      <ambientLight intensity={0.18} color="#f2efe8" />
    </>
  );
}

/** Preserved M1.1 baseline (`?studio=1&preset=m1_1`) for rollback comparison. */
function StudioM1_1Legacy() {
  const keyRef = useRef<THREE.DirectionalLight | null>(null);
  const keyTarget = useMemo(() => {
    const target = new THREE.Object3D();
    target.position.set(0, 1.22, -1.15);
    return target;
  }, []);

  useEffect(() => {
    const key = keyRef.current;
    if (!key) return;
    key.target = keyTarget;
    keyTarget.updateMatrixWorld();
  }, [keyTarget]);

  return (
    <>
      <color attach="background" args={['#161616']} />
      <Environment resolution={256} frames={1} environmentIntensity={0.95}>
        <color attach="background" args={['#262626']} />
        <Lightformer
          form="rect"
          intensity={2.4}
          color="#fffaf0"
          position={[-3.4, 2.0, 1.4]}
          rotation={[0, Math.PI * 0.36, 0]}
          scale={[4.8, 6.5, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.75}
          color="#f4eee0"
          position={[-4.2, 2.0, 1.8]}
          rotation={[0, Math.PI * 0.36, 0]}
          scale={[7.5, 7.2, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.9}
          color="#eceae4"
          position={[4.2, 2.0, -1.6]}
          rotation={[0, -Math.PI * 0.58, 0]}
          scale={[3.8, 5.5, 1]}
        />
        <Lightformer
          form="rect"
          intensity={1.1}
          color="#f7f3ea"
          position={[-0.4, 6.2, 0.2]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[6.5, 6.5, 1]}
        />
        <Lightformer
          form="rect"
          intensity={0.4}
          color="#ddd8ce"
          position={[1.0, 1.6, 6.5]}
          rotation={[0, Math.PI, 0]}
          scale={[8.0, 5.0, 1]}
        />
      </Environment>
      <ContactShadows
        position={[0, 1.0802, -1.15]}
        opacity={0.62}
        scale={0.55}
        blur={2.4}
        far={0.35}
        resolution={256}
        frames={1}
        color="#050505"
      />
      <primitive object={keyTarget} />
      <directionalLight
        ref={keyRef}
        position={[-2.2, 3.2, 3.6]}
        intensity={3.0}
        color="#fff8ea"
      />
      <directionalLight position={[3.8, 2.2, 2.2]} intensity={1.15} color="#f8f4ec" />
      <hemisphereLight args={['#f4efe4', '#38342e', 0.65]} />
      <pointLight
        position={[-0.35, 1.32, -1.75]}
        intensity={2.8}
        distance={2.5}
        decay={2}
        color="#ffe8b0"
      />
      <ambientLight intensity={0.22} color="#f5f0e6" />
    </>
  );
}
