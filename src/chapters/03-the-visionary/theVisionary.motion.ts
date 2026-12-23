import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountTheVisionaryMotion(element: HTMLElement): () => void {
  return bindSectionScrollTrigger('03-the-visionary', element);
}
