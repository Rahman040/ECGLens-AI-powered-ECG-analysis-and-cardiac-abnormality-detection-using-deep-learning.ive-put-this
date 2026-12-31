/** Measurements and classifications must come from the authenticated worker. */
export function analyzeWaveform(): never {
  throw new Error('Local analysis disabled. Upload digital ECG CSV for processing.');
}
