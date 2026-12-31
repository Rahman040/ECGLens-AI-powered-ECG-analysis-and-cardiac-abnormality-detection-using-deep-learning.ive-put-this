"""Populate the local ECGenius database from the repository's MIT-BIH fixtures."""

import hashlib
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / 'instance' / 'ecgenius.db'
REPORTS = ROOT / 'reports'
RATE = 360
START_SECONDS = 10
DURATION_SECONDS = 30

# The order is the order of ingestion. Repeated patients get separate reports.
PATIENTS = (
    ('DEMO-ECG-001', 'Aarav Kulkarni', 29, 'Male', ('100', '200')),
    ('DEMO-ECG-002', 'Meera Iyer', 34, 'Female', ('101', '201')),
    ('DEMO-ECG-003', 'Kabir Bhatia', 41, 'Male', ('106',)),
    ('DEMO-ECG-004', 'Ananya Das', 46, 'Female', ('108',)),
    ('DEMO-ECG-005', 'Rohan Banerjee', 52, 'Male', ('109',)),
    ('DEMO-ECG-006', 'Nandini Rao', 57, 'Female', ('111', '207')),
    ('DEMO-ECG-007', 'Vikram Menon', 63, 'Male', ('114',)),
    ('DEMO-ECG-008', 'Farah Siddiqui', 68, 'Female', ('118',)),
    ('DEMO-ECG-009', 'Harpreet Singh', 74, 'Male', ('119',)),
    ('DEMO-ECG-010', 'Lakshmi Narayanan', 81, 'Female', ('124',)),
)
LIVE_RECORDS = ('208', '209', '212', '231', '232')


def backup_database():
    if not DATABASE.is_file():
        raise FileNotFoundError(DATABASE)
    directory = DATABASE.parent / '.demo-backups'
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = directory / f'ecgenius-before-demo-{stamp}.db'
    with closing(sqlite3.connect(f'{DATABASE.as_uri()}?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(backup)) as destination:
            source.backup(destination)
            if destination.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                raise RuntimeError('SQLite backup failed its integrity check.')
    print(f'Backup: {backup}', flush=True)


def write_if_changed(path, content):
    if path.is_file() and path.read_bytes() == content:
        return
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_bytes(content)
    temporary.replace(path)


def export_sample(record_id, purpose):
    import numpy as np
    import wfdb

    start = START_SECONDS * RATE
    stop = start + DURATION_SECONDS * RATE
    original = wfdb.rdrecord(str(ROOT / 'dataset' / record_id), sampfrom=start, sampto=stop)
    signal = original.p_signal
    if (original.fs != RATE or original.units != ['mV'] * original.n_sig
            or signal.shape != (stop - start, original.n_sig) or not np.isfinite(signal).all()):
        raise ValueError(f'Unexpected sampling rate, units or waveform in MIT-BIH record {record_id}.')

    # ECGenius analyzes the first signal column. Use MLII even when WFDB lists it second.
    leads = ['MLII', *(lead for lead in original.sig_name if lead != 'MLII')]
    channels = [original.sig_name.index(lead) for lead in leads]
    rows = [','.join(['Sample', *leads])]
    for index, values in enumerate(signal[:, channels]):
        rows.append(','.join([str(index), *(repr(float(value)) for value in values)]))
    filename = REPORTS / 'upload_samples' / f'DEMO-MITBIH-{record_id}-{purpose}.csv'
    write_if_changed(filename, ('\n'.join(rows) + '\n').encode('ascii'))
    return filename


def require(response, expected):
    if response.status_code != expected:
        raise RuntimeError(f'{response.request.path}: HTTP {response.status_code}: {response.get_json()}')
    return response


def seed():
    os.chdir(ROOT)
    # Explicitly target the local SQLite database, even if DATABASE_URL is set in the shell.
    os.environ['DATABASE_URL'] = f'sqlite:///{DATABASE.as_posix()}'
    backup_database()

    import queue_manager
    from backend import app, generate_token, patient_digest
    from models import db, ECGRecord, User
    from validator import validate_ecg_file

    if queue_manager.model is None or queue_manager.label_classes is None:
        raise RuntimeError('The existing CNN-LSTM and its labels must load before seeding.')

    (REPORTS / 'upload_samples').mkdir(parents=True, exist_ok=True)
    (REPORTS / 'generated_reports').mkdir(exist_ok=True)
    samples = {source: export_sample(source, 'seed')
               for _, _, _, _, sources in PATIENTS for source in sources}
    live_samples = [export_sample(source, 'live') for source in LIVE_RECORDS]

    with app.app_context():
        doctor = (User.query.filter_by(role='doctor').order_by(User.id).first()
                  or User.query.filter_by(role='admin').order_by(User.id).first())
        if doctor is None:
            raise RuntimeError('An existing doctor or admin account is required.')
        headers = {'Authorization': f'Bearer {generate_token(doctor)}'}
        for sample in [*samples.values(), *live_samples]:
            validate_ecg_file(sample, sample.name)
        db.session.remove()

    client = app.test_client()
    existing_patients = require(client.get('/api/patients', headers=headers), 200).get_json()
    patients_by_ref = {patient['referenceId']: patient for patient in existing_patients}
    jobs = []
    for reference, name, age, sex, sources in PATIENTS:
        expected = {'referenceId': reference, 'name': f'{name} (Demo)', 'age': age, 'sex': sex}
        patient = patients_by_ref.get(reference)
        if patient is None:
            patient = require(client.post('/api/patients', headers=headers, json=expected), 201).get_json()
        elif any(patient[field] != value for field, value in expected.items()):
            raise RuntimeError(f'Existing patient {reference} does not match the demo manifest.')
        jobs.extend((patient, source) for source in sources)

    failures = []
    complete = 0
    # Interleave first reports so the extra recordings appear later in the timelines.
    primary_sources = {sources[0] for _, _, _, _, sources in PATIENTS}
    jobs.sort(key=lambda job: job[1] not in primary_sources)
    for patient, source in jobs:
        path = samples[source]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        reference = patient['referenceId']
        try:
            with app.app_context():
                record = ECGRecord.query.filter_by(patient_id=patient['id']).filter(
                    ECGRecord.file_hash.in_([digest, patient_digest(patient['id'], digest)])).first()
                if record and (record.patient_id != patient['id'] or record.filename != path.name):
                    raise RuntimeError(f'CSV is already linked to another record (ID {record.id}).')
                record_id = record.id if record else None
                db.session.remove()
            if record_id is None:
                with path.open('rb') as upload:
                    response = client.post('/api/ecg/upload', headers=headers, data={
                        'file': (upload, path.name), 'patientReferenceId': reference,
                    })
                record_id = require(response, 200 if response.status_code == 200 else 201).get_json()['record']['id']
            with app.app_context():
                record = db.session.get(ECGRecord, record_id)
                if record.status != 'complete' or record.result is None:
                    # Run the worker's processing method synchronously so failures are visible.
                    queue_manager.QueueManager().process_record(record_id)
                    if record.status != 'complete':
                        raise RuntimeError(record.error_message or f'Unexpected status: {record.status}')

            analysis = require(client.get(f'/api/ecg/results/{record_id}', headers=headers), 200).get_json()
            if not any(f['id'].startswith('f_arr_') and f['confidence'] is not None
                       for f in analysis['findings']):
                raise RuntimeError('The stored result does not include CNN-LSTM predictions.')
            pdf = require(client.get(f'/api/ecg/report/pdf/{record_id}', headers=headers), 200).data
            if not pdf.startswith(b'%PDF-'):
                raise RuntimeError('The report endpoint did not return a PDF.')
            destination = REPORTS / 'generated_reports' / f'{reference}-MITBIH-{source}.pdf'
            if not destination.exists():
                write_if_changed(destination, pdf)
            complete += 1
            print(f'{reference} | MIT-BIH {source} | record {record_id} | complete', flush=True)
        except (OSError, RuntimeError, ValueError) as exc:
            failures.append(f'{reference} | MIT-BIH {source} | {exc}')

    with app.app_context():
        def is_used(sample):
            digest = hashlib.sha256(sample.read_bytes()).hexdigest()
            return any(rec.file_hash in (digest, patient_digest(rec.patient_id, digest))
                       for rec in ECGRecord.query.all())
        unused = [sample.name for sample in live_samples if not is_used(sample)]
    stats = require(client.get('/api/dashboard/stats', headers=headers), 200).get_json()
    print(f'Demo PDFs: {complete}/{len(jobs)}. Unused live samples: {len(unused)}/{len(live_samples)}.')
    print(f'Dashboard: {stats["totalECGs"]} ECGs, {stats["completedAnalyses"]} complete, '
          f'{stats["pendingAnalyses"]} pending, {stats["criticalCases"]} critical.')
    for failure in failures:
        print(f'FAILED: {failure}')
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(seed())
