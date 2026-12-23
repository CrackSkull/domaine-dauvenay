import type { ChapterMeta } from '@/types/experience';

export const CHAPTERS: readonly ChapterMeta[] = [
  {
    id: '01-grand-cru',
    number: '01',
    title: 'The Grand Cru',
  },
  {
    id: '02-the-land',
    number: '02',
    title: 'The Land',
  },
  {
    id: '03-the-visionary',
    number: '03',
    title: 'The Visionary',
  },
  {
    id: '04-the-philosophy',
    number: '04',
    title: 'The Philosophy',
  },
  {
    id: '05-the-craft',
    number: '05',
    title: 'The Craft',
  },
  {
    id: '06-collection-experience',
    number: '06',
    title: 'The Collection & The Experience',
  },
] as const;
