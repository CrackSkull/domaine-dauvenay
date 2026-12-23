import { Component, Suspense, useEffect, type ReactNode } from 'react';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { GrandCruBottle } from '@/scene/models/GrandCruBottle';

const ARCHITECTURE_MODEL_PATH = '/models/ch01-grand-cru-blockout-v2.glb';

const PROXY_MESH_NAMES = new Set([
  'PROXY_Bottle_Silhouette',
  'PROXY_Bottle_LabelBand',
]);

interface BottleErrorBoundaryProps {
  children: ReactNode;
}

interface BottleErrorBoundaryState {
  hasError: boolean;
}

class BottleErrorBoundary extends Component<
  BottleErrorBoundaryProps,
  BottleErrorBoundaryState
> {
  state: BottleErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): BottleErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error): void {
    if (import.meta.env.DEV) {
      console.warn('[GrandCruScene] Failed to load bottle asset:', error);
    }
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return null;
    }
    return this.props.children;
  }
}

function GrandCruGalleryArchitecture() {
  const { scene } = useGLTF(ARCHITECTURE_MODEL_PATH);

  useEffect(() => {
    scene.traverse((child) => {
      if (PROXY_MESH_NAMES.has(child.name)) {
        child.visible = false;
        child.castShadow = false;
        child.receiveShadow = false;
        return;
      }

      if (child instanceof THREE.Mesh) {
        child.castShadow = child.name !== 'Floor_Subplane';
        child.receiveShadow = true;
      }
    });
  }, [scene]);

  return <primitive object={scene} />;
}

interface GrandCruSceneProps {
  hideArchitecture?: boolean;
}

/**
 * Chapter 01 — The Grand Cru architectural gallery and locked V1.2 bottle asset.
 * Keeps the gallery architecture visible independently of bottle loading and
 * isolates the bottle behind its own ErrorBoundary and Suspense boundary.
 */
export function GrandCruScene({ hideArchitecture = false }: GrandCruSceneProps) {
  return (
    <>
      {!hideArchitecture && <GrandCruGalleryArchitecture />}
      <BottleErrorBoundary>
        <Suspense fallback={null}>
          <GrandCruBottle />
        </Suspense>
      </BottleErrorBoundary>
    </>
  );
}

useGLTF.preload(ARCHITECTURE_MODEL_PATH);
