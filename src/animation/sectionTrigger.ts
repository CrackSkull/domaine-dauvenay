import { ScrollTrigger } from './gsap';
import { setActiveSection, setSectionProgress } from './scrollBridge';
import type { NarrativeSectionId } from '@/types/experience';

export function bindSectionScrollTrigger(
  sectionId: NarrativeSectionId,
  triggerElement: HTMLElement,
): () => void {
  const progressTrigger = ScrollTrigger.create({
    trigger: triggerElement,
    start: 'top bottom',
    end: 'bottom top',
    onUpdate: (self) => {
      setSectionProgress(sectionId, self.progress);
    },
  });

  const activeTrigger = ScrollTrigger.create({
    trigger: triggerElement,
    start: 'top center',
    end: 'bottom center',
    onEnter: () => setActiveSection(sectionId),
    onEnterBack: () => setActiveSection(sectionId),
  });

  return () => {
    progressTrigger.kill();
    activeTrigger.kill();
  };
}
