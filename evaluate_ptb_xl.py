"""Read-only consistency check of the historical report. No new evaluation."""
import json
from pathlib import Path
import numpy as np


def check_report():
    data = json.loads((Path(__file__).parent / 'outputs/ptbxl_metrics.json').read_text())
    matrix = np.asarray(data['confusionMatrix'])
    assert matrix.shape == (5, 5) and (matrix >= 0).all()
    assert matrix.sum() == data['totalTestRecords']
    assert np.isclose(matrix.trace()/matrix.sum(), data['overallAccuracy'])
    for i, code in enumerate('ALNRV'):
        row = data['perClassMetrics'][code]
        tp = matrix[i,i]
        n = matrix[i].sum()
        predicted = matrix[:,i].sum()
        assert n == row['support']
        assert np.allclose([tp/predicted, tp/n, 2*tp/(n+predicted)],
                           [row['precision'], row['recall'], row['f1Score']])
    print('Historical proxy windows only',matrix.trace(),matrix.sum(),matrix.trace()/matrix.sum())


if __name__ == '__main__':
    check_report()
