"""Output isolation and split controls for offline experiments."""
from pathlib import Path
import tempfile
import sys

import numpy as np


def offline_run():
    if sys.argv[1:] != ['--offline-train']:
        raise SystemExit('No training started. Requires --offline-train and an independent experimental protocol.')
    root = Path(__file__).resolve().parent / 'offline_runs'
    root.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=root))
    for folder in ('plots', 'models', 'outputs'):
        (run / folder).mkdir()
    print('Experimental outputs', run)
    return run


def grouped_indices(groups, labels):
    from sklearn.model_selection import GroupShuffleSplit
    groups = np.asarray(groups)
    if len(groups) != len(labels) or len(set(groups)) < 3:
        raise ValueError('Recording IDs required for every sample.')
    for pool, test in GroupShuffleSplit(n_splits=100, test_size=.15, random_state=42).split(labels, groups=groups):
        split = GroupShuffleSplit(n_splits=1, test_size=.18, random_state=43)
        train, val = next(split.split(pool, groups=groups[pool]))
        train, val = pool[train], pool[val]
        if set(labels[train]) == set(labels):
            return train, val, test
    raise ValueError('No grouped split with all classes available for training.')


def ptb_indices(folds, patients):
    folds = np.asarray(folds)
    if len(patients) != len(folds) or not np.isin(folds, range(1, 11)).all():
        raise ValueError('Missing PTB-XL fold metadata')
    parts = [np.flatnonzero(mask) for mask in (folds <= 8, folds == 9, folds == 10)]
    seen = set()
    for indices in parts:
        ids = set(np.asarray(patients)[indices])
        if not ids or seen.intersection(ids):
            raise ValueError('Empty partition or patient overlap')
        seen.update(ids)
    return parts
