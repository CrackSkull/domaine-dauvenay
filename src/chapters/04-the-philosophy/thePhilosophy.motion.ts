import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountThePhilosophyMotion(element: HTMLElement): () => void {
  return bindSectionScrollTrigger('04-the-philosophy', element);
}
