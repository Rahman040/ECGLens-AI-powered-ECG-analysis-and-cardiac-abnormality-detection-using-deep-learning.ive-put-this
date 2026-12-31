import type { UploadResponse, AnalysisStatus, AnalysisResult } from './types';

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function call(path: string, init: RequestInit = {}) {
  const response = await fetch(API_BASE + '/api/ecg/' + path, {
    ...init,
    headers: {...init.headers, Authorization: 'Bearer ' + localStorage.getItem('token')},
  });
  if (!response.ok) throw new Error('ECG request failed (HTTP ' + response.status + ')');
  return response.json();
}

export async function uploadFile(file: File, onProgress?: (n: number) => void): Promise<UploadResponse> {
  const body = new FormData();
  body.append('file', file);
  const {record,message} = await call('upload', {method:'POST', body});
  onProgress?.(100);
  return {fileId:String(record.id), message, detectedType:record.category, status:'accepted'};
}

export async function startAnalysis(fileId: string) {
  await call('analyze/batch', {method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({recordIds:[fileId]})});
  return {analysisId:fileId};
}

export async function getAnalysisStatus(id: string): Promise<AnalysisStatus> {
  const record = await call('status/' + encodeURIComponent(id));
  return {id, progress:record.progress, currentStep:record.errorMessage || record.status,
    status:record.status === 'failed' ? 'error' : record.status === 'processing' ? 'analyzing' : record.status};
}

export function getAnalysisResults(id: string): Promise<AnalysisResult> {
  return call('results/' + encodeURIComponent(id.replace(/^analysis_/, '')));
}
