'use client';

import type { ECGFile } from '@/lib/types';

export default function FilePreview({ ecgFile, onRemove }: {ecgFile: ECGFile; onRemove: () => void}) {
  return <div className="flex justify-between gap-2 text-sm">
    <span>{ecgFile.name} · {ecgFile.size} bytes · awaiting validation</span>
    <button type="button" onClick={onRemove}>Remove</button>
  </div>;
}
