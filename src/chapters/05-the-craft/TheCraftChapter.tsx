import { useEffect, useRef } from 'react';
import { mountTheCraftMotion } from './theCraft.motion';
import styles from './TheCraftChapter.module.css';

export function TheCraftChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountTheCraftMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="05-the-craft"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-05-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Chapter 05</p>
        <h2 id="chapter-05-heading" className={styles.title}>
          The Craft
        </h2>
        <p className={styles.placeholderNote}>
          Structural placeholder — visual design and choreography pending.
        </p>
      </div>
    </section>
  );
}
