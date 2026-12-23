import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import type { Mesh } from 'three';
import { scrollBridge } from '@/animation/scrollBridge';
import { damp } from '@/utils/math';

interface PlaceholderSceneProps {
  prefersReducedMotion: boolean;
}

/**
 * Minimal Phase 1 verification scene.
 * Strictly confirms that the persistent R3F canvas renders and reacts to scrollBridge.
 */
export function PlaceholderScene({
  prefersReducedMotion,
}: PlaceholderSceneProps) {
  const meshRef = useRef<Mesh | null>(null);

  useFrame((_, delta) => {
    const mesh = meshRef.current;
    if (!mesh) return;

    const targetRotationY = scrollBridge.current.globalProgress * Math.PI * 2;

    if (prefersReducedMotion) {
      mesh.rotation.y = targetRotationY;
      return;
    }

    mesh.rotation.y = damp(mesh.rotation.y, targetRotationY, 4, delta);
    mesh.rotation.x += delta * 0.12;
  });

  return (
    <mesh ref={meshRef} position={[1.1, 0, 0]}>
      <icosahedronGeometry args={[1.05, 1]} />
      <meshStandardMaterial
        color="#c5a87a"
        roughness={0.55}
        metalness={0.25}
        wireframe
      />
    </mesh>
  );
}
