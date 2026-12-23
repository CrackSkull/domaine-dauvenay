import { bindSectionScrollTrigger } from '@/animation/sectionTrigger';

export function mountEstateClosingMotion(element: HTMLElement): () => void {
  return bindSectionScrollTrigger('estate-closing', element);
}
