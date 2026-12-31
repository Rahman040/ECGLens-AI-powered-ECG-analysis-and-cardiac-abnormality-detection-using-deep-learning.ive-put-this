'use client';


import type { AnalysisResult } from '@/lib/types';
import PatientSidebar from './PatientSidebar';
import ECGCanvas from './ECGCanvas';
import DetectedPatterns from './DetectedPatterns';

interface AnalysisDashboardProps {
  result: AnalysisResult | null;
  onViewResults: () => void;
  processingStatus?: string;
}

export default function AnalysisDashboard({ result, onViewResults, processingStatus }: AnalysisDashboardProps) {
  const analysisComplete = Boolean(result);
  const showPatient = analysisComplete;
  const showWaveform = analysisComplete;
  const showFindings = analysisComplete;
  const statusText = !result
    ? (processingStatus || 'Processing ECG recording...')
    : analysisComplete
      ? 'Analysis complete'
      : 'Building analysis...';

  return (
    <div className="flex-1 flex flex-col min-h-0">
      {/* Status bar */}
      <div className="h-9 border-b border-border bg-surface px-6 flex items-center justify-between flex-shrink-0">
        <div className="flex items-center gap-3">
          {!analysisComplete ? (
            <>
              <div className="w-2 h-2 rounded-full bg-primary animate-pulse" />
              <span className="text-xs font-medium text-text-secondary">{statusText}</span>
            </>
          ) : (
            <>
              <div className="w-2 h-2 rounded-full bg-success" />
              <span className="text-xs font-medium text-text-secondary">Analysis complete</span>
            </>
          )}
        </div>

        {analysisComplete && (
          <button onClick={onViewResults} className="text-xs font-semibold text-primary hover:text-primary-hover" id="view-results-btn">
            View Results →
          </button>
        )}
      </div>

      {/* Three-column layout */}
      <div className="flex-1 flex min-h-0">
  <div className="w-64 flex-shrink-0">
    <PatientSidebar
      patient={showPatient ? result?.patient || null : null}
      isLoading={!showPatient}
    />
  </div>

  <div className="flex-1 min-w-0">
    <ECGCanvas
      waveform={showWaveform ? result?.waveform || null : null}
      isLoading={!showWaveform}
    />
  </div>

  <div className="w-80 flex-shrink-0">
    <DetectedPatterns
      findings={showFindings ? result?.findings || null : null}
      isLoading={!showFindings}
    />
  </div>
</div>
    </div>
  );
}
