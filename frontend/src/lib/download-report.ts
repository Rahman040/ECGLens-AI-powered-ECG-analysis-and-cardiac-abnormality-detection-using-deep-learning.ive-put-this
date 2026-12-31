export async function downloadReport(
  recordId: number | string,
  format: 'pdf' | 'csv' | 'json',
  patientRef: string,
) {
  const token = localStorage.getItem('token');
  const apiBase = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  const response = await fetch(`${apiBase}/api/ecg/report/${format}/${recordId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error(`Report download failed (HTTP ${response.status}).`);

  const mime = {pdf: 'application/pdf', csv: 'text/csv', json: 'application/json'}[format];
  if (!response.headers.get('Content-Type')?.startsWith(mime)) throw new Error('Unexpected report format.');
  patientRef = patientRef.replace(/[^A-Za-z0-9_.-]/g, '_');
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = `Report_${patientRef}_${recordId}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
