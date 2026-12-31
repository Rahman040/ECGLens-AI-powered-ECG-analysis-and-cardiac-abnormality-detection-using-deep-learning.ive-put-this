"""Disposable loopback fixture for browser tests. Run from the project root."""
import tempfile,os,pathlib,io
if __name__ != '__main__':
    raise RuntimeError('Run as a standalone process')
root = pathlib.Path('instance/.demo-backups')
root.mkdir(parents=True, exist_ok=True)
d = pathlib.Path(tempfile.mkdtemp(dir=root)).resolve()
os.environ.update(DATABASE_URL='sqlite:///'+(d/'test.db').as_posix(),ECG_UPLOAD_DIR=str(d/'uploads'),ECG_ORIGINS='http://127.0.0.1:3107,http://localhost:3107')
password=os.environ['ECG_TEST_PASSWORD']
import backend as b
with b.app.app_context():
 assert pathlib.Path(b.db.engine.url.database)==d/'test.db' and pathlib.Path(b.UPLOAD_FOLDER)==d/'uploads'
 c=b.app.test_client()
 u=b.User(username='reviewstaff',role='doctor');u.set_password(password);b.db.session.add(u);b.db.session.commit()
 registration = c.post('/api/auth/register/patient',json=dict(username='reviewpatient',password=password,name='Audit Example',age=30,sex='Other'))
 assert registration.status_code == 201
 token=c.post('/api/auth/login',json=dict(username='reviewpatient',password=password)).json['token']
 h=dict(Authorization='Bearer '+token)
 sample=pathlib.Path('reports/upload_samples/DEMO-MITBIH-100-seed.csv')
 r=c.post('/api/ecg/upload',headers=h,data=dict(file=(io.BytesIO(sample.read_bytes()),'audit.csv')))
 assert r.status_code == 201
 key=r.json['record']['id']
 b.queue_manager.process_record(key)
 rec=b.db.session.get(b.ECGRecord,key)
 assert rec.status == 'complete', rec.error_message
 if rec.result:
  print(rec.result.to_dict()['waveform']['beatCounts'])
  pdf=c.get('/api/ecg/report/pdf/'+str(key),headers=h)
  print(pdf.status_code)
  (d/'test.pdf').write_bytes(pdf.data)
 print(d)
b.app.run(host='127.0.0.1',port=8108,debug=False)