import os
import json
from pathlib import Path
from xml.sax.saxutils import escape
import queue
import io
import threading
import traceback
import numpy as np
import neurokit2 as nk
from scipy.signal import resample_poly
from models import db, ECGRecord, AnalysisResult
from validator import read_signal


def measure_intervals(waves, r_peaks, sampling_rate, coverage=None):
    """Measure positive intervals between corresponding NeuroKit landmarks."""
    r_peaks = np.asarray(r_peaks)
    rr_seconds = np.r_[np.nan, np.diff(r_peaks) / sampling_rate]
    p_onsets = np.asarray(waves['ECG_P_Onsets'])
    qrs_onsets = np.asarray(waves['ECG_R_Onsets'])
    qrs_offsets = np.asarray(waves['ECG_R_Offsets'])
    t_offsets = np.asarray(waves['ECG_T_Offsets'])
    previous = np.r_[-1, r_peaks[:-1]]
    following = np.r_[r_peaks[1:], np.inf]
    p_onsets = np.where(p_onsets > previous, p_onsets, np.nan)
    t_offsets = np.where(t_offsets < following, t_offsets, np.nan)
    qrs_onsets = np.where(qrs_onsets > previous, qrs_onsets, np.nan)
    qrs_offsets = np.where(qrs_offsets < following, qrs_offsets, np.nan)
    if 'ECG_P_Peaks' in waves:
        p = np.asarray(waves['ECG_P_Peaks'])
        p_onsets = np.where((p_onsets < p) & (p < qrs_onsets), p_onsets, np.nan)
    if 'ECG_T_Peaks' in waves:
        t = np.asarray(waves['ECG_T_Peaks'])
        t_offsets = np.where((qrs_offsets < t) & (t < t_offsets), t_offsets, np.nan)
    ordered_qrs = (qrs_onsets < r_peaks) & (qrs_offsets > r_peaks)
    pr = np.where((p_onsets < qrs_onsets) & (qrs_onsets < r_peaks),
                  (qrs_onsets - p_onsets) * 1000 / sampling_rate, np.nan)
    qrs = np.where(ordered_qrs, (qrs_offsets - qrs_onsets) * 1000 / sampling_rate, np.nan)
    qt = np.where(ordered_qrs & (t_offsets > qrs_offsets),
                  (t_offsets - qrs_onsets) * 1000 / sampling_rate, np.nan)
    intervals = {'pr_interval': pr, 'qrs_duration': qrs, 'qt_interval': qt,
                 'qtc_interval': qt / np.sqrt(rr_seconds)}
    measured = {}
    for key, values in intervals.items():
        valid = values[np.isfinite(values) & (values > 0)]
        if valid.size < 2:
            raise ValueError(f'Fewer than two usable beats for {key}. Check lead and quality.')
        if coverage is not None:
            coverage[key] = int(valid.size)
        measured[key] = round(float(np.median(valid)), 1)
    return measured

# Global variables for the TensorFlow model
model = None
label_classes = None

def load_ml_model():
    """Load the deep learning model if TensorFlow is available"""
    global model, label_classes
    try:
        import tensorflow as tf
        import zipfile
        import h5py

        root = Path(__file__).resolve().parent / 'models'
        label_classes = np.load(root / 'label_classes.npy', allow_pickle=False)
        if label_classes.tolist() != list('ALNRV'):
            raise ValueError('Unexpected class mapping')
        num_classes = len(label_classes)

        # Build programmatic architecture matching ecg_cnn_lstm.keras
        print("[ML] Defining model architecture...")
        from tensorflow.keras.models import Sequential
        from tensorflow.keras.layers import Conv1D, BatchNormalization, MaxPooling1D, Dropout, LSTM, Dense, Input

        m = Sequential([
            Input(shape=(256, 1)),
            Conv1D(64, kernel_size=5, activation='relu', padding='same', name='conv1d'),
            BatchNormalization(name='batch_normalization'),
            MaxPooling1D(pool_size=2, name='max_pooling1d'),
            Dropout(0.2, name='dropout'),
            Conv1D(128, kernel_size=5, activation='relu', padding='same', name='conv1d_1'),
            BatchNormalization(name='batch_normalization_1'),
            MaxPooling1D(pool_size=2, name='max_pooling1d_1'),
            Dropout(0.2, name='dropout_1'),
            Conv1D(256, kernel_size=3, activation='relu', padding='same', name='conv1d_2'),
            BatchNormalization(name='batch_normalization_2'),
            MaxPooling1D(pool_size=2, name='max_pooling1d_2'),
            Dropout(0.2, name='dropout_2'),
            LSTM(128, return_sequences=False, name='lstm'),
            Dropout(0.3, name='dropout_3'),
            Dense(64, activation='relu', name='dense'),
            Dropout(0.3, name='dropout_4'),
            Dense(num_classes, activation='softmax', name='dense_1')
        ])

        m.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])

        # Load weights manually from ecg_cnn_lstm.keras
        with zipfile.ZipFile(root / 'ecg_cnn_lstm.keras') as archive:
            weights = io.BytesIO(archive.read('model.weights.h5'))
        with h5py.File(weights, 'r') as f:
            def set_layer_weights(layer_name, weight_dataset_names):
                layer = m.get_layer(layer_name)
                w_list = []
                for dname in weight_dataset_names:
                    dataset_path = f"layers/{layer_name}/vars/{dname}"
                    if layer_name == 'lstm':
                        dataset_path = f"layers/lstm/cell/vars/{dname}"
                    w_list.append(np.array(f[dataset_path]))
                layer.set_weights(w_list)

            set_layer_weights('conv1d', ['0', '1'])
            set_layer_weights('batch_normalization', ['0', '1', '2', '3'])
            set_layer_weights('conv1d_1', ['0', '1'])
            set_layer_weights('batch_normalization_1', ['0', '1', '2', '3'])
            set_layer_weights('conv1d_2', ['0', '1'])
            set_layer_weights('batch_normalization_2', ['0', '1', '2', '3'])
            set_layer_weights('lstm', ['0', '1', '2'])
            set_layer_weights('dense', ['0', '1'])
            set_layer_weights('dense_1', ['0', '1'])

        model = m
    except Exception as exc:
        model = label_classes = None
        print(f'[ML] Inference unavailable: {exc}')


# Load model on startup
load_ml_model()


class QueueManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, app=None):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(QueueManager, cls).__new__(cls)
                cls._instance.initialized = False
        return cls._instance

    def __init__(self, app=None):
        if self.initialized:
            return
        self.app = app
        self.q = queue.Queue()
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
        self.initialized = True
        print("[QUEUE] Background Job Queue Manager started.")

    def add_job(self, record_id):
        self.q.put(record_id)
        print(f"[QUEUE] Job added to queue: Record {record_id}")

    def _worker(self):
        while True:
            record_id = self.q.get()
            try:
                with self.app.app_context():
                    self.process_record(record_id)
            except Exception as e:
                print(f"[ERROR] Error in worker thread for record {record_id}: {e}")
                traceback.print_exc()
            finally:
                self.q.task_done()

    def process_record(self, record_id):
        record = db.session.get(ECGRecord, record_id)
        if not record or record.result or record.status not in ('queued', 'failed'):
            return
        try:
            record.status, record.progress = 'processing', 10
            db.session.commit()
            if record.category != 'digital-signal' or not record.filename.lower().endswith('.csv'):
                raise ValueError('Only digital ECG CSV is supported.')
            result = analyze_csv(record.file_path)
            result.record_id = record.id
            db.session.add(result)
            record.status, record.progress, record.error_message = 'complete', 100, None
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            record = db.session.get(ECGRecord, record_id)
            if record and not record.result:
                record.status, record.progress = 'failed', 0
                record.error_message = str(exc) if isinstance(exc, ValueError) else 'Analysis unavailable. Check signal quality and model.'
                db.session.commit()


def predict_beats(signal, fs, peaks):
    """Retain deployed peak scaling. Both candidate training filters failed the annotation check."""
    if model is None or label_classes is None:
        raise ValueError('CNN-LSTM unavailable. No analysis generated.')
    x = resample_poly(signal, 360, fs) if fs != 360 else signal
    x = x / np.max(np.abs(x))
    centers = np.rint(peaks * 360 / fs).astype(int)
    beats = [x[r-128:r+128] for r in centers if 128 <= r <= len(x)-128]
    if not beats or any(np.ptp(b) == 0 for b in beats):
        raise ValueError('Insufficient usable beat windows.')
    batch = np.asarray(beats, dtype=np.float32)
    scores = model.predict(batch[..., None], verbose=0)
    if (scores.shape != (len(beats), 5) or not np.isfinite(scores).all()
            or np.any(scores < 0) or not np.allclose(scores.sum(axis=1), 1, atol=1e-5)):
        raise ValueError('Invalid CNN-LSTM output.')
    return scores


def analyze_csv(path):
    signal, fs, lead, source = read_signal(path)
    clean = nk.ecg_clean(signal, sampling_rate=fs)
    _, info = nk.ecg_peaks(clean, sampling_rate=fs)
    peaks = np.asarray(info['ECG_R_Peaks'], dtype=int)
    rr = np.diff(peaks) / fs
    if len(rr) < 2 or np.any(rr <= 0) or peaks[0] < 0 or peaks[-1] >= len(signal):
        raise ValueError('Insufficient ordered R peaks.')
    _, waves = nk.ecg_delineate(clean, peaks, sampling_rate=fs, method='dwt')
    for key, values in waves.items():
        values = np.asarray(values, dtype=float)
        if len(values) != len(peaks):
            raise ValueError('Unaligned waveform landmarks.')
        values[(values < 0) | (values >= len(signal))] = np.nan
        waves[key] = values
    coverage = {}
    intervals = measure_intervals(waves, peaks, fs, coverage)
    sparse = any(count * 2 < len(peaks) for count in coverage.values())
    hr = round(60 / rr.mean(), 1)
    waveform = dict(intervalBeatCounts=coverage, sampleRate=fs, samplingSource=source, duration=len(signal)/fs,
                    pipeline='CSV v2 / peak scaling / experimental', leads=[dict(name=lead, samples=signal.tolist())],
                    rPeaks=peaks.tolist())
    for letter in 'PQST':
        points = waves['ECG_' + letter + '_Peaks']
        valid = ((points < peaks) & (points > np.r_[-1, peaks[:-1]]) if letter in 'PQ'
                 else (points > peaks) & (points < np.r_[peaks[1:], len(signal)]))
        waveform[letter.lower() + 'Peaks'] = points[valid].astype(int).tolist()
    scores = predict_beats(signal, fs, peaks)
    classes = label_classes[scores.argmax(axis=1)]
    findings = []

    def add(key, term, detail, level, score=None):
        findings.append(dict(id='f_'+key, category='rhythm' if score is not None else 'interval',
                             clinicalTerm=term, plainLanguage=detail, severity=level,
                             confidence=score, affectedLeads=[lead], details=detail))

    labels = dict(A='Premature atrial beat', L='Left bundle branch block', N='Normal beat',
                  R='Right bundle branch block', V='Premature ventricular beat')
    waveform['beatCounts'] = {}
    for code, name in labels.items():
        mask = classes == code
        count = int(mask.sum())
        waveform['beatCounts'][code] = count
        if count:
            score = round(float(scores[mask].max(axis=1).mean()) * 100, 1)
            add('arr_'+code, f'{name} class ({code})',
                f'{count} of {len(classes)} windows. Mean uncalibrated winning model score.',
                'normal' if code == 'N' else 'borderline' if code == 'A' else 'abnormal', score)
    status = 'Below rule range' if hr < 60 else 'Above rule range' if hr > 100 else 'Within rule range'
    add('hr', 'Heart rate', f'{hr} BPM. {status}.', 'normal' if 60 <= hr <= 100 else 'borderline')
    for key, name, value, low, high in [
            ('pr', 'PR', intervals['pr_interval'], 120, 200),
            ('qtc', 'QTc', intervals['qtc_interval'], 350, 460),
            ('qrs', 'QRS', intervals['qrs_duration'], 70, 120)]:
        prefix = 'Shortened ' if value < low else 'Prolonged ' if value > high else ''
        add(key, prefix + name, f'{value} ms. Prototype rule range {low}-{high} ms.',
            'borderline' if prefix else 'normal')
    levels = ['normal', 'borderline', 'abnormal']
    rank = max(levels.index(f['severity']) for f in findings)
    warning = 'Sparse landmarks. Some intervals use fewer than half the beats. ' if sparse else ''
    return AnalysisResult(**intervals, heart_rate=float(hr), rr_interval=round(float(rr.mean())*1000, 1),
                          hrv_score=round(float(rr.std(ddof=1))*1000, 1), st_status='Not assessed',
                          heart_rate_status=status, overall_severity=levels[rank], severity_score=[15, 50, 85][rank],
                          summary=f'{warning}Academic prototype. {lead}, {fs} Hz ({source}). QTc by Bazett. '
                                  'RR sample SD includes all detected beats. Rule-based severity only. '
                                  'Scores are uncalibrated. No diagnosis or risk prediction.',
                          findings_json=json.dumps(findings), waveform_json=json.dumps(waveform, allow_nan=False))


def generate_pdf_report(result, patient):
    """Generates a medical PDF report from AnalysisResult and Patient models"""
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36,
                            bottomMargin=36, invariant=1, title='ECGenius Academic ECG Report')
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#2563eb'),
        spaceAfter=15
    )
    section_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1f2937'),
        spaceBefore=10,
        spaceAfter=6
    )
    body_style = styles['Normal']

    # Title
    story.append(Paragraph("ECGenius Academic ECG Report", title_style))
    story.append(Spacer(1, 10))

    # Patient Info Table
    patient_data = [
        [Paragraph("<b>Patient Name:</b>", body_style), Paragraph(escape(patient.name) if patient else "Unknown", body_style),
         Paragraph("<b>Patient ID:</b>", body_style), Paragraph(escape(patient.reference_id) if patient else "N/A", body_style)],
        [Paragraph("<b>Age / Sex:</b>", body_style), Paragraph(f"{patient.age if patient and patient.age else 'Unknown'} / {escape(patient.sex) if patient else 'Other'}", body_style),
         Paragraph("<b>Analysis (UTC):</b>", body_style), Paragraph(result.created_at.strftime("%Y-%m-%d %H:%M"), body_style)]
    ]
    t = Table(patient_data, colWidths=[100, 160, 100, 160])
    t.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('PADDING', (0,0), (-1,-1), 6),
        ('BACKGROUND', (0,0), (0,-1), colors.whitesmoke),
        ('BACKGROUND', (2,0), (2,-1), colors.whitesmoke),
    ]))
    story.append(t)
    story.append(Spacer(1, 15))

    story.append(Paragraph(f"Record {result.record_id} | {escape(result.provenance)} | Academic use only", body_style))
    # Assessment Summary
    story.append(Paragraph("Overall Assessment", section_style))
    sev_color = '#10b981' if result.overall_severity == 'normal' else '#f59e0b' if result.overall_severity == 'borderline' else '#ef4444'
    story.append(Paragraph(f"<b>Severity:</b> <font color='{sev_color}'>{result.overall_severity.upper()}</font> (rule category only)", body_style))
    story.append(Paragraph(f"<b>Summary:</b> {escape(result.summary)}", body_style))
    story.append(Spacer(1, 15))

    # Metrics Table
    story.append(Paragraph("Waveform Measurements", section_style))
    metrics_data = [
        ["Heart Rate", f"{result.heart_rate} BPM", "QRS Duration", f"{result.qrs_duration} ms"],
        ["R-R Interval", f"{result.rr_interval} ms", "PR Interval", f"{result.pr_interval} ms"],
        ["QT Interval", f"{result.qt_interval} ms", "Record", str(result.record_id)],
        ["QTc Interval", f"{result.qtc_interval} ms", "RR SD (ms)", f"{result.hrv_score if result.hrv_score is not None else '--'} ms"],
        ["ST Status", f"{result.st_status or 'Not assessed'}", "Heart Rate Status", Paragraph(escape(result.heart_rate_status or 'Unavailable'), body_style)]
    ]
    t_metrics = Table(metrics_data, colWidths=[130, 130, 130, 130])
    t_metrics.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('PADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,0), (0,-1), colors.whitesmoke),
        ('BACKGROUND', (2,0), (2,-1), colors.whitesmoke),
    ]))
    story.append(t_metrics)
    story.append(Spacer(1, 15))

    # Findings
    story.append(Paragraph("Detailed Findings", section_style))
    findings = json.loads(result.findings_json)
    for idx, f in enumerate(findings):
        f_sev_color = '#10b981' if f['severity'] == 'normal' else '#f59e0b' if f['severity'] == 'borderline' else '#ef4444'
        confidence = f" (Uncalibrated score: {f['confidence']}%)" if not result.provenance.startswith('Legacy') and f.get('confidence') is not None else ''
        story.append(Paragraph(f"<b>{idx+1}. {escape(f['clinicalTerm'])}</b> - <font color='{f_sev_color}'>{f['severity'].upper()}</font>{confidence}", body_style))
        story.append(Paragraph(f"<i>Details:</i> {escape(f.get('details', '') or f['plainLanguage'])}", body_style))
        story.append(Spacer(1, 6))

    def set_report_date(canvas, _document):
        stamp = result.created_at.strftime('D:%Y%m%d%H%M%SZ')
        canvas.setDateFormatter(lambda *_parts: stamp)

    doc.build(story, onFirstPage=set_report_date)
    buffer.seek(0)
    return buffer.getvalue()

