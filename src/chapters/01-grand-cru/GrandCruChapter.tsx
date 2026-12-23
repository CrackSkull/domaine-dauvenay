import { useEffect, useRef } from 'react';
import { mountGrandCruMotion } from './grandCru.motion';
import styles from './GrandCruChapter.module.css';

export function GrandCruChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);
  const brandIntroRef = useRef<HTMLDivElement | null>(null);
  const chapterRevealRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (
      !sectionRef.current ||
      !brandIntroRef.current ||
      !chapterRevealRef.current
    ) {
      return;
    }

    return mountGrandCruMotion({
      section: sectionRef.current,
      brandIntro: brandIntroRef.current,
      chapterReveal: chapterRevealRef.current,
    });
  }, []);

  return (
    <section
      id="01-grand-cru"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-01-heading"
    >
      <div className={styles.stickyStage}>
        {/* Stage A: Brand identity as the sole typographic focal point */}
        <div ref={brandIntroRef} className={styles.brandIntro}>
          <h1 id="chapter-01-heading" className={styles.wordmark}>
            Domaine d&apos;Auvenay
          </h1>
          <div className={styles.scrollCue} aria-hidden="true">
            <span className={styles.scrollCueLine} />
          </div>
        </div>

        {/* Stage D: Chapter 01 typography positioned in the quiet right-hand negative space */}
        <div ref={chapterRevealRef} className={styles.chapterReveal}>
          <p className={styles.chapterLabel}>Chapter 01</p>
          <h2 className={styles.chapterTitle}>The Grand Cru</h2>
          <span className={styles.chapterRule} aria-hidden="true" />
          <p className={styles.chapterNote}>
            A quiet architectural prelude to the estate&apos;s rarest expression.
          </p>
        </div>
      </div>
    </section>
  );
}
