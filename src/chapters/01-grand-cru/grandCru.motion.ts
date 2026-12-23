import { gsap, ScrollTrigger } from '@/animation/gsap';
import {
  setActiveSection,
  setNavbarRevealed,
  setOpeningProgress,
  setSectionProgress,
} from '@/animation/scrollBridge';
import { getPrefersReducedMotion } from '@/utils/capabilities';
import { clamp } from '@/utils/math';

/**
 * Centralized timing and aperture parameters for Chapter 01 (480svh runway, 380svh scroll travel).
 * Stage F.1 pacing calibration:
 *   - Opening reveal (0.00 -> 0.50 = 190svh) preserves the exact physical scroll feel of the
 *     original 300svh opening (192svh), leaving the brand intro & wide hero untouched.
 *   - Brief wide-hero breath (0.50 -> 0.54 = ~15svh) before the close-up begins.
 *   - Deliberate close-up approach (0.54 -> 0.91 = ~141svh, +68% over Stage F's 84svh).
 *   - Quiet final hold (0.91 -> 1.00 = ~34svh) to appreciate the bottle before Chapter 02.
 */
export const CHAPTER_01_TIMELINE = {
  /** Aperture starts as a subtle preview near the bottom and expands to full-bleed. */
  apertureExpandStart: 0.0,
  apertureExpandEnd: 0.33,

  /** Large hero wordmark glides upward and fades out during early scroll. */
  wordmarkFadeStart: 0.02,
  wordmarkFadeEnd: 0.16,

  /** Compact navbar brand + chapter index appears once hero wordmark clears. */
  navbarRevealAt: 0.13,

  /** Chapter 01 title fades in once the bottle is prominently revealed in sunlight. */
  chapterTextInStart: 0.4,
  chapterTextInEnd: 0.5,

  /** Wide gallery Camera_Primary reveal (f=1 -> f=150) completes cleanly at 0.50. */
  cameraRevealEnd: 0.5,

  /** Stage F.1 deliberate close-up push-in after a brief breath on the wide hero. */
  closeupStart: 0.54,
  closeupEnd: 0.91,
} as const;

interface GrandCruMotionTargets {
  section: HTMLElement;
  brandIntro: HTMLElement;
  chapterReveal: HTMLElement;
}

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function setApertureCSS(
  topSvh: number,
  sideVw: number,
  bottomSvh: number,
): void {
  const root = document.documentElement.style;
  root.setProperty('--frame-top', `${topSvh.toFixed(3)}svh`);
  root.setProperty('--frame-right', `${sideVw.toFixed(3)}vw`);
  root.setProperty('--frame-bottom', `${bottomSvh.toFixed(3)}svh`);
  root.setProperty('--frame-left', `${sideVw.toFixed(3)}vw`);
}

export function mountGrandCruMotion({
  section,
  brandIntro,
  chapterReveal,
}: GrandCruMotionTargets): () => void {
  const prefersReduced = getPrefersReducedMotion();

  if (prefersReduced) {
    setOpeningProgress(1);
    setSectionProgress('01-grand-cru', 1);
    setNavbarRevealed(true);
    setApertureCSS(0, 0, 0);

    const activeTrigger = ScrollTrigger.create({
      trigger: section,
      start: 'top center',
      end: 'bottom center',
      onEnter: () => setActiveSection('01-grand-cru'),
      onEnterBack: () => setActiveSection('01-grand-cru'),
    });

    return () => {
      activeTrigger.kill();
    };
  }

  const ctx = gsap.context(() => {
    const applyProgress = (p: number) => {
      const clamped = clamp(p, 0, 1);
      setOpeningProgress(clamped);
      setSectionProgress('01-grand-cru', clamped);
      setNavbarRevealed(clamped >= CHAPTER_01_TIMELINE.navbarRevealAt);

      // Aperture expansion: Refined Option B (subtle framed preview at bottom -> full-bleed)
      const isCompact = window.innerWidth <= 768;
      const startTop = isCompact ? 70 : 72;
      const startSide = isCompact ? 4 : 8;
      const apertureT = clamp(
        (clamped - CHAPTER_01_TIMELINE.apertureExpandStart) /
          (CHAPTER_01_TIMELINE.apertureExpandEnd -
            CHAPTER_01_TIMELINE.apertureExpandStart),
        0,
        1,
      );
      const easedAperture = easeInOutCubic(apertureT);
      setApertureCSS(
        startTop * (1 - easedAperture),
        startSide * (1 - easedAperture),
        0,
      );

      // Stage A -> B: Brand wordmark glides upward and fades cleanly
      const brandT = clamp(
        (clamped - CHAPTER_01_TIMELINE.wordmarkFadeStart) /
          (CHAPTER_01_TIMELINE.wordmarkFadeEnd -
            CHAPTER_01_TIMELINE.wordmarkFadeStart),
        0,
        1,
      );
      gsap.set(brandIntro, {
        opacity: 1 - brandT,
        yPercent: -18 * brandT,
      });

      // Stage D: Chapter 01 typography emerges once bottle is revealed
      const chapterT = clamp(
        (clamped - CHAPTER_01_TIMELINE.chapterTextInStart) /
          (CHAPTER_01_TIMELINE.chapterTextInEnd -
            CHAPTER_01_TIMELINE.chapterTextInStart),
        0,
        1,
      );
      const easedChapter = easeInOutCubic(chapterT);
      gsap.set(chapterReveal, {
        opacity: easedChapter,
        y: 18 * (1 - easedChapter),
      });
    };

    const revealTrigger = ScrollTrigger.create({
      trigger: section,
      start: 'top top',
      end: 'bottom bottom',
      onUpdate: (self) => applyProgress(self.progress),
      onRefresh: (self) => applyProgress(self.progress),
    });

    ScrollTrigger.create({
      trigger: section,
      start: 'top center',
      end: 'bottom center',
      onEnter: () => setActiveSection('01-grand-cru'),
      onEnterBack: () => setActiveSection('01-grand-cru'),
    });

    // Sync immediately on mount (handles mid-page reloads)
    applyProgress(revealTrigger.progress);
  }, section);

  return () => {
    ctx.revert();
    setNavbarRevealed(false);
  };
}
