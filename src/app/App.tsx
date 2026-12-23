import { useEffect, useState } from 'react';
import { SmoothScrollProvider } from '@/app/providers/SmoothScrollProvider';
import { GrandCruChapter } from '@/chapters/01-grand-cru/GrandCruChapter';
import { TheLandChapter } from '@/chapters/02-the-land/TheLandChapter';
import { TheVisionaryChapter } from '@/chapters/03-the-visionary/TheVisionaryChapter';
import { ThePhilosophyChapter } from '@/chapters/04-the-philosophy/ThePhilosophyChapter';
import { TheCraftChapter } from '@/chapters/05-the-craft/TheCraftChapter';
import { CollectionExperienceChapter } from '@/chapters/06-collection-experience/CollectionExperienceChapter';
import { Footer } from '@/components/Footer/Footer';
import { Navigation } from '@/components/Navigation/Navigation';
import { WebGLFallback } from '@/components/WebGLFallback/WebGLFallback';
import { ExperienceCanvas } from '@/scene/ExperienceCanvas';
import { EstateClosingSection } from '@/sections/estate-closing/EstateClosingSection';
import {
  detectWebGLSupport,
  getPrefersReducedMotion,
  subscribeReducedMotion,
} from '@/utils/capabilities';
import styles from './App.module.css';

export function App() {
  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(() =>
    getPrefersReducedMotion(),
  );
  const [webglSupported] = useState<boolean>(() => detectWebGLSupport());

  useEffect(() => {
    return subscribeReducedMotion(setPrefersReducedMotion);
  }, []);

  return (
    <SmoothScrollProvider prefersReducedMotion={prefersReducedMotion}>
      <div className={styles.app}>
        {webglSupported ? (
          <div className={styles.canvasLayer} aria-hidden="true">
            <ExperienceCanvas prefersReducedMotion={prefersReducedMotion} />
          </div>
        ) : (
          <WebGLFallback />
        )}

        <Navigation />

        <main className={styles.contentLayer}>
          <GrandCruChapter />
          <TheLandChapter />
          <TheVisionaryChapter />
          <ThePhilosophyChapter />
          <TheCraftChapter />
          <CollectionExperienceChapter />
          <EstateClosingSection />
          <Footer />
        </main>
      </div>
    </SmoothScrollProvider>
  );
}
