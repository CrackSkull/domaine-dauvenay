import { useEffect, useRef } from 'react';
import { mountTheLandMotion } from './theLand.motion';
import styles from './TheLandChapter.module.css';

export function TheLandChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountTheLandMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="02-the-land"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-02-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Chapter 02</p>
        <h2 id="chapter-02-heading" className={styles.title}>
          The Land
        </h2>
        <p className={styles.placeholderNote}>
          Structural placeholder — visual design and choreography pending.
        </p>
      </div>
    </section>
  );
}
