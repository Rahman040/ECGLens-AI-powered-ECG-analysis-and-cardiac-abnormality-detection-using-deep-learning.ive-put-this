"""Shared CSV contract for ingestion and background processing."""
import csv
import os
import numpy as np


def read_signal(path):
    if not 0 < os.path.getsize(path) <= 10 * 1024**2:
        raise ValueError('Provide a nonempty CSV up to 10 MiB.')
    with open(path, 'rb') as file:
        if file.read(5) == b'%PDF-':
            raise ValueError('File signature indicates PDF. Provide digital ECG CSV.')
    with open(path, encoding='utf-8-sig', newline='') as stream:
        rows = csv.reader(stream, strict=True)
        try:
            names = [x.strip().strip("'").lower() for x in next(rows, [])]
            if not names or len(names) != len(set(names)) or len(names) > 32:
                raise ValueError('Expected distinct CSV headers.')
            lead = next((x for x in ('mlii', 'ii', 'lead ii', 'ecg', 'signal') if x in names), None)
            if not lead:
                raise ValueError('Name the ECG column MLII, II, Lead II, ECG or Signal.')
            rates = set(names) & {'fs', 'sampling_rate', 'sample_rate', 'sampling_rate_hz'}
            if len(rates) > 1:
                raise ValueError('Use one sampling_rate column in Hz.')
            rate = next(iter(rates), None)
            samples = []
            fs = previous = None
            for row in rows:
                if len(row) != len(names) or len(samples) >= 100000:
                    raise ValueError('Check missing samples, column count and 100000 row limit.')
                data = dict(zip(names, row))
                try:
                    hz = float(data[rate]) if rate else 360.0
                    value = float(data[lead])
                    index = int(data['sample']) if 'sample' in names else len(samples)
                except (ValueError, OverflowError):
                    raise ValueError('Expected numeric ECG and frequency with integer Sample indices.') from None
                if not 100 <= hz <= 1000 or not hz.is_integer():
                    raise ValueError('Use a constant integer sampling_rate from 100 to 1000 Hz.')
                if (fs and fs != hz) or (previous is not None and index != previous + 1):
                    raise ValueError('Inconsistent sample rate or missing samples.')
                previous, fs = index, int(hz)
                samples.append(value)
        except csv.Error as exc:
            raise ValueError('Malformed CSV.') from exc
    signal = np.asarray(samples)
    if not fs or not 5 * fs <= len(signal) <= 120 * fs:
        raise ValueError('Provide 5 to 120 seconds of ECG.')
    if not np.isfinite(signal).all() or np.max(abs(signal)) > 1e10 or np.ptp(signal) < 1e-9:
        raise ValueError('Missing, non-finite or constant signal.')
    if np.std(np.diff(signal)) > np.std(signal):
        raise ValueError('Excess high-frequency noise. Check lead and sampling rate.')
    return signal, fs, lead.upper(), 'CSV metadata' if rate else 'assumed 360 Hz'


def validate_ecg_file(path, name):
    if not name.lower().endswith('.csv'):
        raise ValueError('Only digital ECG CSV is supported.')
    read_signal(path)
    return 'digital-signal'
