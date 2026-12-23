import { useEffect, useState } from 'react';
import {
  scrollBridge,
  subscribeActiveSection,
  subscribeNavbarRevealed,
} from '@/animation/scrollBridge';
import { CHAPTERS } from '@/chapters';
import { useSmoothScroll } from '@/app/providers/SmoothScrollProvider';
import type { NarrativeSectionId } from '@/types/experience';
import styles from './Navigation.module.css';

export function Navigation() {
  const [activeSection, setActiveSection] = useState<NarrativeSectionId>(
    () => scrollBridge.current.activeSection,
  );
  const [revealed, setRevealed] = useState<boolean>(
    () => scrollBridge.current.navbarRevealed,
  );
  const { scrollToSection } = useSmoothScroll();

  useEffect(() => {
    const unsubSection = subscribeActiveSection(setActiveSection);
    const unsubRevealed = subscribeNavbarRevealed(setRevealed);
    return () => {
      unsubSection();
      unsubRevealed();
    };
  }, []);

  return (
    <header
      className={
        revealed ? `${styles.header} ${styles.headerRevealed}` : styles.header
      }
    >
      <button
        type="button"
        onClick={() => scrollToSection('01-grand-cru')}
        className={
          revealed ? `${styles.brand} ${styles.brandVisible}` : styles.brand
        }
        aria-label="Return to Domaine d'Auvenay opening"
      >
        Domaine d&apos;Auvenay
      </button>

      <nav
        aria-label="Chapters"
        className={
          revealed ? `${styles.nav} ${styles.navVisible}` : styles.nav
        }
      >
        <ol className={styles.chapterList}>
          {CHAPTERS.map((chapter) => {
            const isActive = activeSection === chapter.id;
            return (
              <li key={chapter.id}>
                <button
                  type="button"
                  onClick={() => scrollToSection(chapter.id)}
                  className={
                    isActive
                      ? `${styles.chapterButton} ${styles.chapterButtonActive}`
                      : styles.chapterButton
                  }
                  aria-current={isActive ? 'location' : undefined}
                  title={`${chapter.number} — ${chapter.title}`}
                  tabIndex={revealed ? 0 : -1}
                >
                  {chapter.number}
                </button>
              </li>
            );
          })}
        </ol>
      </nav>
    </header>
  );
}
