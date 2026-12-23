import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountTheLandMotion(element: HTMLElement): () => void {
  return bindSectionScrollTrigger('02-the-land', element);
}
