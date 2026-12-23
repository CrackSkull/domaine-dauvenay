import { useEffect, useRef } from 'react';
import { mountThePhilosophyMotion } from './thePhilosophy.motion';
import styles from './ThePhilosophyChapter.module.css';

export function ThePhilosophyChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountThePhilosophyMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="04-the-philosophy"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-04-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Chapter 04</p>
        <h2 id="chapter-04-heading" className={styles.title}>
          The Philosophy
        </h2>
        <p className={styles.placeholderNote}>
          Structural placeholder — visual design and choreography pending.
        </p>
      </div>
    </section>
  );
}
