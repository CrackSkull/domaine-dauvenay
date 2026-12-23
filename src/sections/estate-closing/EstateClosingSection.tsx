import { useEffect, useRef } from 'react';
import { mountEstateClosingMotion } from './estateClosing.motion';
import styles from './EstateClosingSection.module.css';

export function EstateClosingSection() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!sectionRef.current) return;
    return mountEstateClosingMotion(sectionRef.current);
  }, []);

  return (
    <section
      id="estate-closing"
      ref={sectionRef}
      className={styles.section}
      aria-labelledby="estate-closing-heading"
    >
      <div className={styles.inner}>
        <p className={styles.label}>Closing Sequence</p>
        <h2 id="estate-closing-heading" className={styles.title}>
          Domaine d&apos;Auvenay Estate
        </h2>
        <div className={styles.artworkFrame}>
          Structural placeholder for the estate-building closing sequence. The
          eventual estate illustration must be sourced from the authentic
          Domaine d&apos;Auvenay bottle-label artwork.
        </div>
      </div>
    </section>
  );
}
