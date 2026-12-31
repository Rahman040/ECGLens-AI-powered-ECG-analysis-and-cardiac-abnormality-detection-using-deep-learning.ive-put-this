"""Offline inspection using the same measurement implementation as the worker."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from queue_manager import analyze_csv


def analyze_ecg(file_path):
    result = analyze_csv(file_path)
    return {key: getattr(result, key) for key in (
        'heart_rate', 'rr_interval', 'pr_interval', 'qrs_duration', 'qt_interval',
        'qtc_interval', 'hrv_score', 'st_status', 'summary')}


if __name__ == '__main__':
    print(json.dumps(analyze_ecg(sys.argv[1]), indent=2))
