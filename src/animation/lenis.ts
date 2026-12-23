import Lenis from 'lenis';
import { gsap, ScrollTrigger } from './gsap';
import { resetScrollVelocity, setGlobalScrollProgress } from './scrollBridge';

export interface SmoothScrollController {
  lenis: Lenis | null;
  scrollTo: (target: string | HTMLElement | number) => void;
  destroy: () => void;
}

function computeNativeScrollProgress(): number {
  const doc = document.documentElement;
  const maxScroll = doc.scrollHeight - window.innerHeight;
  if (maxScroll <= 0) return 0;
  return window.scrollY / maxScroll;
}

function getHeaderScrollOffset(): number {
  const header = document.querySelector('header');
  return header ? -header.getBoundingClientRect().height : 0;
}

function resolveScrollTarget(target: string | HTMLElement): HTMLElement | null {
  if (typeof target !== 'string') {
    return target;
  }

  if (target.startsWith('#')) {
    return document.getElementById(target.slice(1));
  }

  return document.getElementById(target) ?? document.querySelector(target);
}

export function createSmoothScroll(
  prefersReducedMotion: boolean,
): SmoothScrollController {
  if (prefersReducedMotion) {
    const handleNativeScroll = () => {
      setGlobalScrollProgress(computeNativeScrollProgress(), 0);
      ScrollTrigger.update();
    };

    window.addEventListener('scroll', handleNativeScroll, { passive: true });
    handleNativeScroll();

    return {
      lenis: null,
      scrollTo: (target) => {
        if (typeof target === 'number') {
          window.scrollTo({ top: target, behavior: 'auto' });
          return;
        }
        const element = resolveScrollTarget(target);
        element?.scrollIntoView({ behavior: 'auto', block: 'start' });
      },
      destroy: () => {
        window.removeEventListener('scroll', handleNativeScroll);
        resetScrollVelocity();
      },
    };
  }

  const lenis = new Lenis({
    lerp: 0.08,
    smoothWheel: true,
    syncTouch: false,
  });

  const handleLenisScroll = (instance: Lenis) => {
    setGlobalScrollProgress(instance.progress, instance.velocity);
    ScrollTrigger.update();
  };

  lenis.on('scroll', handleLenisScroll);

  const initialProgress =
    lenis.limit > 0 && Number.isFinite(lenis.progress)
      ? lenis.progress
      : computeNativeScrollProgress();
  setGlobalScrollProgress(initialProgress, 0);

  const handleTick = (time: number) => {
    lenis.raf(time * 1000);
  };

  gsap.ticker.add(handleTick);
  gsap.ticker.lagSmoothing(0);

  return {
    lenis,
    scrollTo: (target) => {
      if (typeof target === 'number') {
        lenis.scrollTo(target, { immediate: false });
        return;
      }

      const element = resolveScrollTarget(target);
      if (!element) return;

      lenis.scrollTo(element, {
        immediate: false,
        offset: getHeaderScrollOffset(),
      });
    },
    destroy: () => {
      gsap.ticker.remove(handleTick);
      lenis.off('scroll', handleLenisScroll);
      lenis.destroy();
      resetScrollVelocity();
    },
  };
}
