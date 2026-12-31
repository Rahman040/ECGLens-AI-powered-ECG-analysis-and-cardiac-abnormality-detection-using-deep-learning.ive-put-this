'use client';

import type { AnalysisResult, SeverityLevel } from '@/lib/types';
import { useState } from 'react';
import { downloadReport } from '@/lib/download-report';
import MonoValue from '@/components/ui/MonoValue';
import FindingCard from './FindingCard';
import ReportActions from './ReportActions';
import { FileText, Heart, Clock, Activity } from 'lucide-react';

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts';

interface ResultsModuleProps {
  result: AnalysisResult;
  onNewAnalysis: () => void;
}

const severityConfig: Record<SeverityLevel, {
  label: string;
  sublabel: string;
  color: string;
  dotClass: string;
}> = {
  normal: {
    label: 'Normal',
    sublabel: 'No significant abnormalities detected',
    color: '#1DB954',
    dotClass: 'bg-success',
  },
  borderline: {
    label: 'Borderline',
    sublabel: 'Findings that may require clinical follow-up',
    color: '#E6A817',
    dotClass: 'bg-warning',
  },
  abnormal: {
    label: 'Requires Attention',
    sublabel: 'Significant findings requiring clinical review',
    color: '#D32F2F',
    dotClass: 'bg-alert',
  },
};

export default function ResultsModule({ result, onNewAnalysis }: ResultsModuleProps) {
  const severity = severityConfig[result.overallSeverity] ?? {label: 'Unknown', dotClass: 'bg-gray-400'};
  const [downloadError, setDownloadError] = useState('');
  const recordId = result.recordId;

  const waveformData =
  result.waveform?.leads?.[0]?.samples?.map(
    (value: number, index: number) => ({
      index: +(index / result.waveform.sampleRate).toFixed(4),
      value,
    })
  ) || [];

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="max-w-3xl mx-auto px-6 py-8">
        {/* Header + Actions */}
        <div className="flex items-start justify-between mb-8">
          <div>
            <h1 className="text-lg font-bold text-text-primary mb-0.5" id="results-title">
              Analysis Report
            </h1>
            <p className="text-xs text-text-tertiary">
              <span className="mono-value">{result.patient.referenceId}</span>
              <span className="mx-1.5">·</span>
              {result.patient.name} · {result.timestamp} · {result.provenance}
            </p>
          </div>
          <ReportActions
            onNewAnalysis={onNewAnalysis}
            onDownloadPDF={recordId == null ? undefined : () => {
              setDownloadError('');
              downloadReport(recordId, 'pdf', result.patient.referenceId)
                .catch((err: Error) => setDownloadError(err.message));
            }}
          />
        </div>
        {downloadError && <p role="alert" className="mb-4 text-sm text-red-600">{downloadError}</p>}

        {/* ── Clinical Severity Gauge ──────────────────────── */}
        <div className="border border-border rounded-lg bg-white p-5 mb-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-wider">
              Rule-based severity · academic use
            </h2>
            <div className="flex items-center gap-1.5">
              <div className={`w-2 h-2 rounded-full ${severity.dotClass}`} />
              <span className="text-sm font-semibold text-text-primary">{severity.label}</span>
            </div>
          </div>

          {/* Summary text */}
          <p className="text-xs text-text-secondary leading-relaxed mt-4 pt-4 border-t border-border">
            {result.summary}
          </p>
        </div>

        {/* ── Key Metrics ──────────────────────────────────── */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 mb-6">
          {[
            { icon: <Heart className="w-3.5 h-3.5" />, label: 'Heart Rate', value: result.heartRate, unit: 'BPM' },
            { icon: <Clock className="w-3.5 h-3.5" />, label: 'R-R Interval', value: result.rrInterval, unit: 'ms' },
            { icon: <Activity className="w-3.5 h-3.5" />, label: 'QRS Duration', value: result.qrsDuration, unit: 'ms' },
            { icon: <FileText className="w-3.5 h-3.5" />, label: 'QT Interval', value: result.qtInterval, unit: 'ms' },
            { icon: <FileText className="w-3.5 h-3.5" />, label: 'QTc Interval', value: result.qtcInterval, unit: 'ms' },
            { icon: <Clock className="w-3.5 h-3.5" />, label: 'PR Interval', value: result.prInterval, unit: 'ms' },
            { icon: <Activity className="w-3.5 h-3.5" />, label: 'RR SD', value: result.hrv ?? '--', unit: 'ms' },
            { icon: <FileText className="w-3.5 h-3.5" />, label: 'ST Status', value: result.stStatus || 'Not assessed', unit: '' },
          ].map((metric) => (
            <div
              key={metric.label}
              className="border border-border rounded-lg bg-white p-3 hover:border-primary/30 transition-colors"
            >
              <div className="flex items-center gap-1.5 mb-2">
                <span className="text-text-tertiary">{metric.icon}</span>
                <span className="text-[10px] font-medium text-text-tertiary uppercase tracking-wider">
                  {metric.label}
                </span>
              </div>
              <MonoValue value={metric.value} unit={metric.unit} size="lg" />
            </div>
          ))}
        </div>
        
        {/* ── ECG Waveform ─────────────────────────────────── */}
        <div className="border border-border rounded-lg bg-white p-5 mb-6">
         <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-wider mb-4">
          ECG Waveform · {result.waveform?.leads?.[0]?.name} · {result.waveform?.sampleRate} Hz · seconds
        </h2>

        <div style={{ width: '100%', height: 300 }}>
         <ResponsiveContainer>
          <LineChart data={waveformData}>
           <XAxis dataKey="index" type="number" domain={[0, "dataMax"]} unit="s" />
           <YAxis hide />
           <Tooltip />
           <Line
            type="linear" isAnimationActive={false}
            dataKey="value"
            stroke="#2563eb"
            dot={false}
            strokeWidth={1.5}
           />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
        {/* ── Findings ─────────────────────────────────────── */}
        <div className="mb-8">
          <h2 className="text-xs font-semibold text-text-secondary uppercase tracking-wider mb-3">
            Detailed Findings
          </h2>
          <div className="space-y-2">
            {result.findings.map((finding, index) => (
              <FindingCard key={finding.id} finding={result.provenance?.startsWith('Legacy') ? {...finding, confidence:null} : finding} index={index} />
            ))}
          </div>
        </div>

        {/* ── Disclaimer ───────────────────────────────────── */}
        <div className="border-t border-border pt-4 pb-8">
          <p className="text-[10px] text-text-tertiary leading-relaxed">
            Academic prototype only. Legacy reports may contain synthetic data or estimated measurements.
          </p>
        </div>
      </div>
    </div>
  );
}
