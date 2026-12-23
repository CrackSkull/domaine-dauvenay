import { useEffect, useRef } from 'react';
import { mountCollectionExperienceMotion } from './collectionExperience.motion';
import styles from './CollectionExperienceChapter.module.css';

export function CollectionExperienceChapter() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountCollectionExperienceMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="06-collection-experience"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="chapter-06-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Chapter 06</p>
        <h2 id="chapter-06-heading" className={styles.title}>
          The Collection &amp; The Experience
        </h2>
        <p className={styles.placeholderNote}>
          Structural placeholder — visual design and choreography pending.
        </p>
      </div>
    </section>
  );
}
