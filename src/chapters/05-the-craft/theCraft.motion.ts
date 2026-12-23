import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountTheCraftMotion(element: HTMLElement): () => void {
  return bindSectionScrollTrigger('05-the-craft', element);
}
