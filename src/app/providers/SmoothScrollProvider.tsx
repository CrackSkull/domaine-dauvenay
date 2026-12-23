import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import { ScrollTrigger } from '@/animation/gsap';
import {
  createSmoothScroll,
  type SmoothScrollController,
} from '@/animation/lenis';

interface SmoothScrollContextValue {
  scrollToSection: (sectionId: string) => void;
}

const SmoothScrollContext = createContext<SmoothScrollContextValue>({
  scrollToSection: () => {},
});

interface SmoothScrollProviderProps {
  prefersReducedMotion: boolean;
  children: ReactNode;
}

export function SmoothScrollProvider({
  prefersReducedMotion,
  children,
}: SmoothScrollProviderProps) {
  const controllerRef = useRef<SmoothScrollController | null>(null);

  useEffect(() => {
    const controller = createSmoothScroll(prefersReducedMotion);
    controllerRef.current = controller;

    const refreshId = window.requestAnimationFrame(() => {
      ScrollTrigger.refresh();
    });

    return () => {
      window.cancelAnimationFrame(refreshId);
      controller.destroy();
      controllerRef.current = null;
    };
  }, [prefersReducedMotion]);

  const scrollToSection = useCallback((sectionId: string) => {
    const targetElement = document.getElementById(sectionId);
    if (!targetElement) return;
    controllerRef.current?.scrollTo(targetElement);
  }, []);

  const contextValue = useMemo(
    () => ({ scrollToSection }),
    [scrollToSection],
  );

  return (
    <SmoothScrollContext.Provider value={contextValue}>
      {children}
    </SmoothScrollContext.Provider>
  );
}

export function useSmoothScroll(): SmoothScrollContextValue {
  return useContext(SmoothScrollContext);
}
