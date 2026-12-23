export type ChapterId =
  | '01-grand-cru'
  | '02-the-land'
  | '03-the-visionary'
  | '04-the-philosophy'
  | '05-the-craft'
  | '06-collection-experience';

export type NarrativeSectionId = ChapterId | 'estate-closing';

export interface ChapterMeta {
  id: ChapterId;
  number: string;
  title: string;
}

export interface ScrollBridgeState {
  /** Normalized global page scroll progress (0 to 1). */
  globalProgress: number;
  /** Current Lenis scroll velocity (0 when reduced motion or native scroll). */
  velocity: number;
  /** Normalized Chapter 01 opening reveal progress (0 to 1 across 300svh runway). */
  openingProgress: number;
  /** Whether the compact chapter navigation bar has been revealed past the hero wordmark. */
  navbarRevealed: boolean;
  /** Currently active narrative section ID. */
  activeSection: NarrativeSectionId;
  /** Normalized per-section scroll progress (0 to 1). */
  sectionProgress: Record<NarrativeSectionId, number>;
}
