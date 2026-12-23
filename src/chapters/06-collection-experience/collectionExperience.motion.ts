import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountCollectionExperienceMotion(
  element: HTMLElement,
): () => void {
  return bindSectionScrollTrigger('06-collection-experience', element);
}
