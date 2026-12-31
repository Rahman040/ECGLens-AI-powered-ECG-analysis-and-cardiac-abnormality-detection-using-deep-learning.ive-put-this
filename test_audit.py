"""Local integration tests. test_backend binds an isolated database before importing Flask."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PyPDF2 import PdfReader
from test_backend import app, db, User, ECGRecord
import queue_manager as worker
from backend import generate_token
from validator import read_signal


class AcademicTests(unittest.TestCase):
    def setUp(self):
        ctx = app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.assertEqual(db.engine.url.database, ':memory:')
        db.create_all()
        self.addCleanup(db.drop_all)
        self.addCleanup(db.session.remove)
        self.client = app.test_client()
        self.clip = Path('reports/upload_samples/DEMO-MITBIH-100-seed.csv').read_bytes()
        for username in ('alpha', 'beta'):
            response = self.client.post('/api/auth/register/patient', json=dict(
                username=username, password='fixture-only', name=username + ' & Study', age=35))
            self.assertEqual(response.status_code, 201)
        db.session.add(User(username='staff', role='doctor', password_hash='unused'))
        db.session.commit()
        self.a, self.b, self.staff = [dict(Authorization='Bearer ' + generate_token(
            User.query.filter_by(username=name).one())) for name in ('alpha','beta','staff')]

    def upload(self, headers, name='sample.csv', code=201):
        response = self.client.post('/api/ecg/upload', headers=headers,
                                    data={'file': (io.BytesIO(self.clip), name)})
        self.assertEqual(response.status_code, code, response.json)
        if code == 400:
            self.assertIn('error', response.json)
            return
        return response.json['record']['id']

    def test_patient_policy_and_downloads(self):
        a = self.upload(self.a)
        self.assertEqual(a, self.upload(self.a, 'LBBB.csv', 200))
        b = self.upload(self.b, 'STEMI_PVC_ischemia_long_qt_RBBB.csv')
        self.assertNotEqual(a, b)
        for key in (a, b):
            worker.QueueManager().process_record(key)
        get = self.client.get
        post = self.client.post
        report = get(f'/api/ecg/results/{a}', headers=self.a)
        self.assertEqual(report.status_code, 200, db.session.get(ECGRecord,a).error_message)
        d = report.json
        self.assertEqual(d['findings'], get(f'/api/ecg/results/{b}', headers=self.b).json['findings'])
        wave = d['waveform']
        print('Seed 100', wave['beatCounts'], d['heartRate'], d['qrsDuration'], d['qtcInterval'])
        self.assertEqual(sum(wave['beatCounts'].values()), 36)
        self.assertEqual(wave['duration'], 30)
        self.assertEqual(len(wave['leads'][0]['samples']), 10800)
        self.assertEqual(d['stStatus'], 'Not assessed')
        rr = np.diff(wave['rPeaks']) / 360
        self.assertAlmostEqual(d['hrv'], np.std(rr, ddof=1)*1000, delta=.051)
        self.assertAlmostEqual(d['heartRate'], 60/rr.mean(), delta=.051)
        for key in 'pqrst':
            self.assertTrue(all(0<=i<10800 for i in wave[key+'Peaks']))
        for finding in d['findings']:
            if not finding['id'].startswith('f_arr_'):
                self.assertIsNone(finding['confidence'])
            if 'Shortened' in finding['clinicalTerm']:
                self.assertEqual(finding['severity'], 'borderline')
        for path in ('status','results','report/pdf','report/csv','report/json'):
            self.assertEqual(get(f'/api/ecg/{path}/{b}', headers=self.a).status_code, 403)
        for path in ('results/compare','analyze/batch','delete','report/batch/pdf'):
            self.assertEqual(post('/api/ecg/'+path, headers=self.a, json=dict(recordIds=[a,b])).status_code,403)
        self.assertEqual([r['id'] for r in get('/api/ecg/records', headers=self.a).json], [a])
        self.assertEqual(get('/api/patients/'+str(User.query.filter_by(username='beta').one().patient_id)+'/timeline',headers=self.a).status_code,403)
        for fmt, mime in [('pdf','application/pdf'),('csv','text/csv'),('json','application/json')]:
            response = get(f'/api/ecg/report/{fmt}/{a}', headers=self.a)
            self.assertEqual(response.mimetype,mime)
            self.assertIn('attachment',response.headers['Content-Disposition'])
            if fmt == 'pdf':
                text = ''.join(p.extract_text() for p in PdfReader(io.BytesIO(response.data)).pages)
                for expected in ('alpha & Study', 'Not assessed',str(d['qtcInterval']),str(d['qtInterval'])):
                    self.assertIn(expected,text)
            elif fmt == 'csv':
                self.assertIn(str(d['qrsDuration']),response.text)
            else:
                self.assertEqual(response.json,d)
        batch = post('/api/ecg/report/batch/pdf', headers=self.staff,json=dict(recordIds=[a,b]))
        text = ''.join(p.extract_text() for p in PdfReader(io.BytesIO(batch.data)).pages)
        for name in ('alpha','beta'):
            self.assertIn(name,text)
        stats = get('/api/dashboard/stats', headers=self.staff).json
        self.assertEqual(stats['completedAnalyses'],2)
        self.assertEqual(stats['severityDistribution'][d['overallSeverity']],2)

    def test_model_and_staff_policy(self):
        post = self.client.post
        self.assertEqual(post('/api/auth/register/doctor',json={}).status_code,401)
        self.assertEqual(post('/api/auth/register/doctor',headers=self.staff,json={}).status_code,403)
        self.assertEqual(post('/api/ptbxl/evaluate',headers=self.staff).status_code,410)
        self.assertEqual(post('/api/ptbxl/evaluate',headers=self.a).status_code,403)
        for path in ('dashboard/stats','dashboard/audit','patients','ptbxl/metrics','ptbxl/confusion-matrix'):
            self.assertEqual(self.client.get('/api/'+path,headers=self.a).status_code,403)
        key=self.upload(self.a)
        with patch.object(worker,'model',None):
            worker.QueueManager().process_record(key)
        record=db.session.get(ECGRecord,key)
        self.assertEqual(record.status,'failed')
        self.assertIsNone(record.result)
        self.assertIn('unavailable',record.error_message)

    def test_contract(self):
        for ext in ('png','jpg','jpeg','pdf','dcm','dicom','xlsx','dat','hea','mat'):
            self.upload(self.a,'test.'+ext,400)
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'input.csv'
            for contents in ('','ECG\n1\n','wrong\n1\n','ECG\n'+'2\n'*2000,
                             'ECG\n'+'1\n2\n'*1000,'ECG\n'+'1\n'*2000+'nan\n',
                             'ECG\n'+'1\n'*2000+'inf\n','ECG\n1\n\n2\n'):
                p.write_text(contents)
                with self.assertRaises(ValueError):
                    read_signal(p)
            p.write_bytes(b'ECG,sampling_rate\n'+b''.join(
                line.split(b',')[1]+b',250\n' for line in self.clip.splitlines()[1:]))
            self.assertEqual(read_signal(p)[1],250)

    def test_interval_units(self):
        r=np.array([100,300,500,700])
        waves=dict(ECG_P_Onsets=r-40,ECG_R_Onsets=r-10,ECG_R_Offsets=r+10,ECG_T_Offsets=r+70)
        self.assertEqual(worker.measure_intervals(waves,r,200),
                         dict(pr_interval=150,qrs_duration=100,qt_interval=400,qtc_interval=400))
        waves['ECG_T_Offsets']=r-1
        with self.assertRaises(ValueError):
            worker.measure_intervals(waves,r,200)

    def test_splits_and_metrics(self):
        from offline import grouped_indices, ptb_indices
        from evaluate_ptb_xl import check_report
        check_report()
        groups = np.repeat(np.arange(20),5)
        train, val, test = grouped_indices(groups, np.tile(np.arange(5),20))
        self.assertFalse(set(groups[train]) & set(groups[test]))
        self.assertFalse(set(groups[val]) & set(groups[test]))
        self.assertFalse(set(groups[val]) & set(groups[train]))
        self.assertEqual([len(x) for x in ptb_indices([1,8,9,10],[1,2,3,4])],[2,1,1])
        with self.assertRaises(ValueError):
            ptb_indices([1,9,10],[1,2,1])

    def test_session_and_roles(self):
        self.assertEqual(self.client.post('/api/auth/logout', headers=self.a).status_code, 204)
        self.assertEqual(self.client.get('/api/ecg/records', headers=self.a).status_code, 401)
        self.assertEqual(self.client.get('/api/ecg/records', headers=self.b).status_code, 200)
        self.assertEqual(self.client.post('/api/auth/register/patient',json=dict(
            name='Sample',age='invalid',username='gamma',password='fictional')).status_code,400)

    def test_rate_conversion(self):
        from scipy.signal import resample_poly
        with tempfile.TemporaryDirectory() as directory:
            signal = np.loadtxt(io.BytesIO(self.clip), skiprows=1, delimiter=',')[:,1]
            low = resample_poly(signal, 25, 36)
            p = Path(directory)/'resampled.csv'
            np.savetxt(p, np.column_stack((low, np.full(len(low),250))), delimiter=',',
                       header='ECG,sampling_rate', comments='')
            result = worker.analyze_csv(p)
            import json
            wave = json.loads(result.waveform_json)
            self.assertEqual(wave['duration'],30)
            self.assertEqual(wave['sampleRate'],250)
            self.assertAlmostEqual(result.heart_rate,74,delta=1)
            self.assertGreater(sum(wave['beatCounts'].values()),0)

    def test_dashboard_distribution(self):
        from models import AnalysisResult
        for idx, level in enumerate(('normal','borderline','abnormal',None,'queued','processing','failed')):
            record = ECGRecord(patient_id=1, filename='fixture.csv',file_hash=str(idx),
                               category='digital-signal',file_path='unused',status=level if idx>=4 else 'complete')
            db.session.add(record)
            if idx < 3:
                record.result=AnalysisResult(heart_rate=70,rr_interval=850,pr_interval=150,
                    qrs_duration=90,qt_interval=400,qtc_interval=420,overall_severity=level,
                    severity_score=0,summary='Test fixture',findings_json='[]',waveform_json='{}')
        db.session.commit()
        stats=self.client.get('/api/dashboard/stats',headers=self.staff).json
        self.assertEqual(stats['severityDistribution'],dict(normal=1,borderline=1,abnormal=1,unknown=1))
        self.assertEqual([stats[key] for key in ('totalECGs','pendingAnalyses','completedAnalyses',
                         'criticalCases','failedAnalyses')],[7,2,4,1,1])

    def test_short_pr_and_qtc(self):
        from unittest.mock import patch
        import json
        with patch.object(worker, 'measure_intervals', return_value=dict(
                pr_interval=105, qrs_duration=92, qt_interval=295, qtc_interval=330)):
            r = worker.analyze_csv('reports/upload_samples/DEMO-MITBIH-100-seed.csv')
        flags = {f['clinicalTerm']:f['severity'] for f in json.loads(r.findings_json)}
        self.assertEqual(flags['Shortened PR'],'borderline')
        self.assertEqual(flags['Shortened QTc'],'borderline')

    def test_record_preservation_and_legacy_duplicate(self):
        import hashlib
        key=self.upload(self.a)
        record=db.session.get(ECGRecord,key)
        record.file_hash=hashlib.sha256(self.clip).hexdigest()
        db.session.commit()
        self.assertEqual(key,self.upload(self.a,'renamed.csv',200))
        self.assertNotEqual(key,self.upload(self.b,'renamed.csv'))
        worker.QueueManager().process_record(key)
        original=record.result.created_at
        with patch.object(worker,'model',None):
            worker.QueueManager().process_record(key)
        self.assertEqual(record.result.created_at,original)
        self.assertEqual(record.status,'complete')
