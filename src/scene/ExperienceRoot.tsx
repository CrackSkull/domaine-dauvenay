import { useMemo } from 'react';
import { CameraRig } from './rig/CameraRig';
import { LightingRig } from './rig/LightingRig';
import { StudioReviewRig } from './rig/StudioReviewRig';
import { GrandCruScene } from './chapters/GrandCruScene';

interface ExperienceRootProps {
  prefersReducedMotion: boolean;
}

function getIsStudioReviewMode(): boolean {
  if (!import.meta.env.DEV || typeof window === 'undefined') {
    return false;
  }
  return new URLSearchParams(window.location.search).get('studio') === '1';
}

/**
 * Root 3D scene orchestrator.
 * Independent of DOM chapter components; reads progress strictly via scrollBridge.
 * Supports dev-only neutral studio review via `?studio=1` without altering the
 * default Grand Cru gallery experience.
 */
export function ExperienceRoot({ prefersReducedMotion }: ExperienceRootProps) {
  const isStudioMode = useMemo(() => getIsStudioReviewMode(), []);

  return (
    <>
      {isStudioMode ? (
        <StudioReviewRig />
      ) : (
        <>
          {/* Cool-neutral daylight sky visible through the tall French windows */}
          <color attach="background" args={['#dfe4ec']} />
          <LightingRig />
        </>
      )}
      <CameraRig prefersReducedMotion={prefersReducedMotion} />
      <GrandCruScene hideArchitecture={isStudioMode} />
    </>
  );
}
