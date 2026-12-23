import { useEffect, useRef } from 'react';
import { mountTheVisionaryMotion } from './theVisionary.motion';
import styles from './TheVisionaryChapter.module.css';

export function TheVisionaryChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountTheVisionaryMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="03-the-visionary"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-03-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Chapter 03</p>
        <h2 id="chapter-03-heading" className={styles.title}>
          The Visionary
        </h2>
        <p className={styles.placeholderNote}>
          Structural placeholder — visual design and choreography pending.
        </p>
      </div>
    </section>
  );
}
