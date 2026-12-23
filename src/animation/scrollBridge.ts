import type { NarrativeSectionId, ScrollBridgeState } from '@/types/experience';
import { clamp } from '@/utils/math';

type ActiveSectionListener = (sectionId: NarrativeSectionId) => void;
type NavbarRevealedListener = (revealed: boolean) => void;

const activeSectionListeners = new Set<ActiveSectionListener>();
const navbarRevealedListeners = new Set<NavbarRevealedListener>();

/**
 * Mutable scroll bridge shared between the DOM (Lenis + ScrollTrigger)
 * and the persistent Three.js / React Three Fiber canvas.
 *
 * Continuous values (globalProgress, velocity, openingProgress, sectionProgress)
 * are mutated in place so R3F's useFrame can read them at 60fps without triggering
 * React re-renders.
 */
export const scrollBridge: { current: ScrollBridgeState } = {
  current: {
    globalProgress: 0,
    velocity: 0,
    openingProgress: 0,
    navbarRevealed: false,
    activeSection: '01-grand-cru',
    sectionProgress: {
      '01-grand-cru': 0,
      '02-the-land': 0,
      '03-the-visionary': 0,
      '04-the-philosophy': 0,
      '05-the-craft': 0,
      '06-collection-experience': 0,
      'estate-closing': 0,
    },
  },
};

export function setGlobalScrollProgress(progress: number, velocity = 0): void {
  scrollBridge.current.globalProgress = Number.isFinite(progress)
    ? clamp(progress, 0, 1)
    : 0;
  scrollBridge.current.velocity = Number.isFinite(velocity) ? velocity : 0;
}

export function setOpeningProgress(progress: number): void {
  scrollBridge.current.openingProgress = Number.isFinite(progress)
    ? clamp(progress, 0, 1)
    : 0;
}

export function setNavbarRevealed(revealed: boolean): void {
  if (scrollBridge.current.navbarRevealed === revealed) {
    return;
  }

  scrollBridge.current.navbarRevealed = revealed;
  navbarRevealedListeners.forEach((listener) => listener(revealed));
}

export function subscribeNavbarRevealed(
  listener: NavbarRevealedListener,
): () => void {
  navbarRevealedListeners.add(listener);
  return () => {
    navbarRevealedListeners.delete(listener);
  };
}

export function setSectionProgress(
  sectionId: NarrativeSectionId,
  progress: number,
): void {
  scrollBridge.current.sectionProgress[sectionId] = Number.isFinite(progress)
    ? clamp(progress, 0, 1)
    : 0;
}

export function resetScrollVelocity(): void {
  scrollBridge.current.velocity = 0;
}

export function setActiveSection(sectionId: NarrativeSectionId): void {
  if (scrollBridge.current.activeSection === sectionId) {
    return;
  }

  scrollBridge.current.activeSection = sectionId;
  activeSectionListeners.forEach((listener) => listener(sectionId));
}

export function subscribeActiveSection(
  listener: ActiveSectionListener,
): () => void {
  activeSectionListeners.add(listener);
  return () => {
    activeSectionListeners.delete(listener);
  };
}
