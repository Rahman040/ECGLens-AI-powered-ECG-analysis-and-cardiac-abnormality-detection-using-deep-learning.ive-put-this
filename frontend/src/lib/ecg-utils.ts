import type { FileCategory } from './types';

export function detectFileCategory(fileName: string): FileCategory {
  if (!fileName.toLowerCase().endsWith('.csv')) throw new Error('CSV only');
  return 'digital-signal';
}

export function getAcceptedFileTypes() {
  return { 'text/csv': ['.csv'] };
}

export function msToPixels(ms: number, pixelsPerSecond: number): number {
  return (ms / 1000) * pixelsPerSecond;
}

export function mvToPixels(mv: number, pixelsPerMv: number): number {
  return mv * pixelsPerMv;
}
