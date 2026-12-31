import os
import json
import datetime
import hashlib
import io
import csv
import secrets
import time
from threading import Lock
import tempfile
from werkzeug.utils import secure_filename
from sqlalchemy.exc import IntegrityError
from functools import wraps
from flask import Flask, request, jsonify, send_file, make_response
from flask_cors import CORS
from flask_migrate import Migrate
import jwt
from models import db, User, Patient, ECGRecord, AnalysisResult, AuditLog
from validator import validate_ecg_file
from queue_manager import QueueManager, generate_pdf_report

app = Flask(__name__)
CORS(app, origins=os.getenv('ECG_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(','))
app.config['MAX_CONTENT_LENGTH'] = 11 * 1024 * 1024
SECRET_KEY = os.getenv('JWT_SECRET') or secrets.token_hex(32)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///ecgenius.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize DB and Migrate
db.init_app(app)
migrate = Migrate(app, db)

# Ensure folders exist
UPLOAD_FOLDER = os.getenv('ECG_UPLOAD_DIR') or os.path.abspath('uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize Job Queue
queue_manager = QueueManager(app)

# Single-process session revocation, bounded by token lifetime.
revoked = {}
session_lock = Lock()


def generate_token(user):
    payload = {
        'sub': str(user.id),
        'jti': secrets.token_hex(16),
        'username': user.username,
        'role': user.role,
        'patientId': user.patient_id,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=2)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(' ')[1]

        if not token:
            return jsonify({'error': 'Authentication token required'}), 401

        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'], options={'require': ['exp', 'sub', 'jti']})
            with session_lock:
                if payload['jti'] in revoked:
                    return jsonify(error='Signed out'), 401
            request.session_claims = payload
            user = db.session.get(User, int(payload['sub']))
            if not user or user.username != payload.get('username') or user.role not in ('doctor', 'admin', 'patient') or (
                    user.role == 'patient' and not user.patient_id):
                return jsonify(error='Invalid account'), 401
            request.user = dict(user.to_dict(), sub=str(user.id))
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except (jwt.InvalidTokenError, ValueError, TypeError):
            return jsonify({'error': 'Token is invalid'}), 401

        return f(*args, **kwargs)
    return decorated

def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(request, 'user'):
                return jsonify({'error': 'Unauthorized'}), 401
            if request.user.get('role') not in allowed_roles:
                return jsonify({'error': 'Forbidden: Insufficient privileges'}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

def get_client_ip():
    return request.remote_addr

# ========== SEED DATABASE & STARTUP ==========

with app.app_context():
    db.create_all()

@app.after_request
def private_response(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


# ========== API ENDPOINTS ==========

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'ok',
        'service': 'ECG Analysis Platform',
        'database': 'configured',
        'queue': 'running' if queue_manager.worker_thread.is_alive() else 'unavailable'
    })

# --- AUTHENTICATION ---

@app.route('/api/auth/register', methods=['POST'])
@token_required
@role_required(['admin'])
def register():
    data = request.get_json()
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k].strip() for k in ('username','password')):
        return jsonify({'error': 'Missing username or password'}), 400

    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 400

    if data.get('role', 'doctor') not in ('doctor', 'admin'):
        return jsonify(error='Invalid staff role'), 400
    user = User(
        username=data['username'],
        role=data.get('role', 'doctor')
    )
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()

    # Log audit event
    log = AuditLog(
        ip_address=get_client_ip(),
        username=request.user['username'],
        event_type='register_user',
        description=f"Registered user '{user.username}' with role '{user.role}'"
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({'message': 'User registered successfully', 'user': user.to_dict()}), 201

def valid_age(age):
    return str(age).isascii() and str(age).isdigit() and len(str(age)) <= 3 and int(age) <= 130


def check_record_access(rec, user):
    if user.get('role') == 'patient':
        return rec.patient_id == user.get('patientId')
    return user.get('role') in ('admin', 'doctor')

@app.route('/api/auth/register/patient', methods=['POST'])
def register_patient():
    data = request.get_json()
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k].strip() for k in ('username','password','name')):
        return jsonify({'error': 'Missing username, password or patient name'}), 400

    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 400

    if not valid_age(data.get('age')):
        return jsonify(error='Enter a valid age in years.'), 400
    import random
    ref_id = f"PT-{random.randint(100000, 999999)}"
    while Patient.query.filter_by(reference_id=ref_id).first():
        ref_id = f"PT-{random.randint(100000, 999999)}"

    patient = Patient(
        reference_id=ref_id,
        name=data['name'],
        age=int(data['age']),
        sex=data.get('sex', 'Other')
    )
    db.session.add(patient)
    db.session.flush()

    user = User(
        username=data['username'],
        role='patient',
        patient_id=patient.id
    )
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()

    log = AuditLog(
        ip_address=get_client_ip(),
        username=user.username,
        event_type='register_patient',
        description=f"Registered patient user '{user.username}' linked to reference ID '{ref_id}'"
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({
        'message': 'Patient registered successfully',
        'user': user.to_dict(),
        'patient': patient.to_dict()
    }), 201

@app.route('/api/auth/register/doctor', methods=['POST'])
@token_required
@role_required(['admin'])
def register_doctor():
    data = request.get_json()
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k].strip() for k in ('username','password')):
        return jsonify({'error': 'Missing username or password'}), 400

    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 400

    user = User(
        username=data['username'],
        role='doctor'
    )
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()

    log = AuditLog(
        ip_address=get_client_ip(),
        username=request.user['username'],
        event_type='register_doctor',
        description=f"Registered doctor user '{user.username}'"
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({
        'message': 'Doctor registered successfully',
        'user': user.to_dict()
    }), 201

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k].strip() for k in ('username','password')):
        return jsonify({'error': 'Missing username or password'}), 400

    user = User.query.filter_by(username=data['username']).first()
    if not user or not user.check_password(data['password']):
        # Log auth failure
        log = AuditLog(
            ip_address=get_client_ip(),
            username=data['username'],
            event_type='failed_auth',
            description="Failed login attempt"
        )
        db.session.add(log)
        db.session.commit()
        return jsonify({'error': 'Invalid credentials'}), 401

    token = generate_token(user)

    # Log successful login
    log = AuditLog(
        ip_address=get_client_ip(),
        username=user.username,
        event_type='successful_login',
        description="Logged in successfully"
    )
    db.session.add(log)
    db.session.commit()

    return jsonify({
        'token': token,
        'user': user.to_dict()
    }), 200

@app.post('/api/auth/logout')
@token_required
def logout():
    with session_lock:
        now = time.time()
        for key in [k for k, expiry in revoked.items() if expiry <= now]:
            del revoked[key]
        revoked[request.session_claims['jti']] = request.session_claims['exp']
    return '', 204


# --- PATIENTS ---

@app.route('/api/patients', methods=['GET'])
@token_required
@role_required(['doctor', 'admin'])
def get_patients():
    patients = Patient.query.all()
    return jsonify([p.to_dict() for p in patients]), 200

@app.route('/api/patients', methods=['POST'])
@token_required
@role_required(['doctor', 'admin'])
def create_patient():
    data = request.get_json()
    if not isinstance(data, dict) or not valid_age(data.get('age')) or not all(isinstance(data.get(k), str) and data[k].strip() for k in ('name', 'referenceId')):
        return jsonify({'error': 'Missing patient name or reference ID'}), 400

    if Patient.query.filter_by(reference_id=data['referenceId']).first():
        return jsonify({'error': 'Patient reference ID already exists'}), 400

    p = Patient(
        reference_id=data['referenceId'],
        name=data['name'],
        age=int(data['age']),
        sex=data.get('sex', 'Other')
    )
    db.session.add(p)
    db.session.commit()
    return jsonify(p.to_dict()), 201

@app.route('/api/patients/<patient_id>/timeline', methods=['GET'])
@token_required
def get_patient_timeline(patient_id):
    p = Patient.query.filter_by(reference_id=patient_id).first()
    if not p and patient_id.isascii() and patient_id.isdigit() and len(patient_id) <= 18:
        p = db.session.get(Patient, int(patient_id))
    if not p:
        return jsonify({'error': 'Patient not found'}), 404

    if request.user.get('role') == 'patient':
        if p.id != request.user.get('patientId'):
            return jsonify({'error': 'Forbidden: Access to this timeline is denied.'}), 403

    records = ECGRecord.query.filter_by(patient_id=p.id).order_by(ECGRecord.created_at.desc()).all()
    timeline = []
    for r in records:
        res = r.result
        timeline.append({
            'recordId': r.id,
            'filename': r.filename,
            'date': (res.created_at if res else r.created_at).isoformat() + 'Z',
            'provenance': res.provenance if res else None,
            'status': r.status,
            'severity': res.overall_severity if res else 'unknown',
            'heartRate': res.heart_rate if res else None,
            'summary': res.summary if res else None
        })
    return jsonify({
        'patient': p.to_dict(),
        'timeline': timeline
    }), 200

# --- ECG OPERATIONS (UPLOAD, BATCH QUEUE) ---

@app.route('/api/ecg/upload', methods=['POST'])
@token_required
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    name = secure_filename(file.filename)[:255]
    if not name or not name.lower().endswith('.csv'):
        return jsonify(error='Only digital ECG CSV is supported. No image, PDF, DICOM or binary decoding.'), 400
    path = None
    retained = False
    try:
        with tempfile.NamedTemporaryFile(dir=UPLOAD_FOLDER, suffix='.csv', delete=False) as tmp:
            path = tmp.name
            file.save(tmp)
        category = validate_ecg_file(path, name)
        if request.user['role'] == 'patient':
            patient = db.session.get(Patient, request.user['patientId'])
            if not patient:
                return jsonify(error='Missing patient'), 403
        else:
            ref = request.form.get('patientReferenceId', '').strip() or 'PT-DEFAULT'
            if len(ref) > 50 or any(c in ref for c in '/\\?#'):
                return jsonify(error='Use a simple patient reference of up to 50 characters.'), 400
            patient = Patient.query.filter_by(reference_id=ref).first()
            if not patient:
                if ref != 'PT-DEFAULT' and not valid_age(request.form.get('patientAge')):
                    return jsonify(error='Enter an age for the new patient.'), 400
                patient = Patient(reference_id=ref, name=request.form.get('patientName') or 'Unspecified',
                                  age=int(request.form.get('patientAge') or 0),
                                  sex=request.form.get('patientSex') or 'Other')
                db.session.add(patient)
                db.session.flush()
        with open(path, 'rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        scoped = patient_digest(patient.id, digest)
        existing = ECGRecord.query.filter_by(patient_id=patient.id).filter(
            ECGRecord.file_hash.in_([digest, scoped])).first()
        if existing:
            return jsonify(message='Duplicate ECG file detected.', record=existing.to_dict(), patient=patient.to_dict(), duplicate=True), 200
        record = ECGRecord(patient_id=patient.id, filename=name, file_hash=scoped,
                           file_path=path, category=category, status='queued', progress=0)
        db.session.add(record)
        db.session.add(AuditLog(ip_address=request.remote_addr, username=request.user['username'],
                                event_type='upload_ecg', description='Uploaded ECG CSV'))
        db.session.commit()
        retained = True
        return jsonify(record=record.to_dict(), patient=patient.to_dict(), message='Uploaded. Submit for analysis.'), 201
    except ValueError as exc:
        db.session.rollback()
        return jsonify(error=str(exc)), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify(error='Concurrent upload. Retry.'), 409
    finally:
        if path and not retained and os.path.isfile(path):
            os.unlink(path)


def patient_digest(patient_id, digest):
    return hashlib.sha256(f'patient:{patient_id}:{digest}'.encode()).hexdigest()


def authorized_batch(func):
    @wraps(func)
    def wrapped():
        data = request.get_json(silent=True)
        ids = data.get('recordIds') if isinstance(data, dict) else None
        if not isinstance(ids, list) or not 1 <= len(ids) <= 100 or any(
                not str(i).isascii() or not str(i).isdigit() or len(str(i)) > 18 for i in ids):
            return jsonify(error='Select 1 to 100 records'), 400
        ids = list(dict.fromkeys(map(int, ids)))
        for key in ids:
            record = db.session.get(ECGRecord, key)
            if not record or not check_record_access(record, request.user):
                return jsonify(error='Record unavailable'), 403
        return func(ids)
    return wrapped


@app.route('/api/ecg/analyze/batch', methods=['POST'])
@token_required
@authorized_batch
def trigger_batch_analysis(ids):

    triggered = []

    for r_id in ids:
        rec = db.session.get(ECGRecord, r_id)
        if rec and not rec.result and rec.status in ['queued', 'failed']:
            rec.status = 'queued'
            rec.progress = 0
            rec.error_message = None
            db.session.commit()

            # Send to queue manager
            queue_manager.add_job(rec.id)
            triggered.append(rec.id)

    return jsonify({
        'message': f"Triggered analysis for {len(triggered)} records.",
        'triggeredRecordIds': triggered
    }), 200

@app.route('/api/ecg/status/<record_id>', methods=['GET'])
@token_required
def get_status(record_id):
    rec = db.session.get(ECGRecord, record_id)
    if not rec:
        return jsonify({'error': 'Record not found'}), 404
    if not check_record_access(rec, request.user):
        return jsonify({'error': 'Forbidden: Access to this record is denied.'}), 403
    return jsonify(rec.to_dict()), 200

@app.route('/api/ecg/results/<record_id>', methods=['GET'])
@token_required
def get_results(record_id):
    rec = db.session.get(ECGRecord, record_id)
    if not rec:
        return jsonify({'error': 'Record not found'}), 404
    if not check_record_access(rec, request.user):
        return jsonify({'error': 'Forbidden: Access to this record is denied.'}), 403

    res = rec.result
    if not res:
        return jsonify({'error': 'Analysis result is not ready or failed.'}), 400

    patient = db.session.get(Patient, rec.patient_id)

    response_data = res.to_dict()
    response_data['patient'] = patient.to_dict() if patient else dict(name='Unknown', referenceId='Unknown', age=None, sex='Unknown')

    return jsonify(response_data), 200

@app.route('/api/ecg/results/compare', methods=['POST'])
@token_required
@authorized_batch
def compare_results(ids):

    comparisons = []

    for r_id in ids:
        rec = db.session.get(ECGRecord, r_id)
        if rec and rec.result:
            res = rec.result
            patient = db.session.get(Patient, rec.patient_id)
            item = res.to_dict()
            item['patient'] = patient.to_dict() if patient else dict(name='Unknown', referenceId='Unknown')
            comparisons.append(item)

    return jsonify(comparisons), 200

@app.route('/api/ecg/delete', methods=['POST'])
@token_required
@authorized_batch
def delete_records(ids):

    deleted = []
    paths = set()

    for r_id in ids:
        rec = db.session.get(ECGRecord, r_id)
        if rec:
            if rec.status == 'processing':
                db.session.rollback()
                return jsonify(error='Analysis in progress'), 409
            path = os.path.realpath(rec.file_path)
            if os.path.dirname(path) == os.path.realpath(UPLOAD_FOLDER):
                paths.add(path)

            db.session.delete(rec)
            deleted.append(r_id)

            # Log deletion
            log = AuditLog(
                ip_address=get_client_ip(),
                username=request.user['username'],
                event_type='delete_ecg',
                description=f'Deleted record {r_id}'
            )
            db.session.add(log)

    db.session.commit()
    for path in paths:
        if os.path.isfile(path) and not ECGRecord.query.filter_by(file_path=path).first():
            try:
                os.remove(path)
            except OSError:
                app.logger.warning('File cleanup pending for deleted record')
    return jsonify({'message': f"Deleted {len(deleted)} records", 'deletedRecordIds': deleted}), 200

# --- CLINICAL REPORTS GENERATION ---

@app.route('/api/ecg/report/pdf/<record_id>', methods=['GET'])
@token_required
def get_pdf_report(record_id):
    rec = db.session.get(ECGRecord, record_id)
    if not rec:
        return jsonify(error='No such record'), 404
    if not check_record_access(rec, request.user):
        return jsonify(error='Record unavailable'), 403
    if not rec.result:
        return jsonify(error='Record results not available'), 404

    patient = db.session.get(Patient, rec.patient_id)
    pdf_data = generate_pdf_report(rec.result, patient)

    return send_file(
        io.BytesIO(pdf_data),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"Report_{secure_filename(patient.reference_id) if patient else 'Unknown'}_{rec.id}.pdf"
    )

@app.route('/api/ecg/report/batch/pdf', methods=['POST'])
@token_required
@authorized_batch
def get_batch_pdf_report(ids):


    from PyPDF2 import PdfReader, PdfWriter
    output = io.BytesIO()
    writer = PdfWriter()
    for key in ids:
        rec = db.session.get(ECGRecord, key)
        if not rec.result:
            return jsonify(error='Analysis incomplete'), 409
        reader = PdfReader(io.BytesIO(generate_pdf_report(rec.result, rec.patient)))
        for page in reader.pages:
            writer.add_page(page)
    writer.write(output)
    output.seek(0)
    return send_file(output, mimetype='application/pdf', as_attachment=True, download_name='Batch_Report.pdf')


@app.route('/api/ecg/report/csv/<record_id>', methods=['GET'])
@token_required
def get_csv_report(record_id):
    rec = db.session.get(ECGRecord, record_id)
    if not rec:
        return jsonify(error='No such record'), 404
    if not check_record_access(rec, request.user):
        return jsonify(error='Record unavailable'), 403
    if not rec.result:
        return jsonify(error='Record results not available'), 404

    res = rec.result
    output = io.StringIO()
    writer = csv.writer(output)

    # Headers and details
    writer.writerow(["ECG Analysis Export Report"])
    writer.writerow(["Record ID", rec.id])
    writer.writerow(["Patient reference", "'" + rec.patient.reference_id if rec.patient else "Unknown"])
    writer.writerow(["Patient name", "'" + rec.patient.name if rec.patient else "Unknown"])
    writer.writerow(["Source", res.provenance])
    writer.writerow(["QT Interval (ms)", res.qt_interval])
    writer.writerow(["Date Generated", res.created_at.isoformat()])
    writer.writerow(["Heart Rate (BPM)", res.heart_rate])
    writer.writerow(["Average RR Interval (ms)", res.rr_interval])
    writer.writerow(["PR Interval (ms)", res.pr_interval])
    writer.writerow(["QRS Duration (ms)", res.qrs_duration])
    writer.writerow(["QTc Interval (ms)", res.qtc_interval])
    writer.writerow(["RR SD (ms)", res.hrv_score])
    writer.writerow(["ST Segment Status", res.st_status])
    writer.writerow(["Severity Level", res.overall_severity])
    writer.writerow(["Severity method", "Prototype rule category" if not res.provenance.startswith("Legacy") else "Unverified"])
    writer.writerow(["Summary", res.summary])

    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = f"attachment; filename=Report_{rec.id}.csv"
    response.headers["Content-type"] = "text/csv"
    return response

@app.route('/api/ecg/report/json/<record_id>', methods=['GET'])
@token_required
def get_json_report(record_id):
    rec = db.session.get(ECGRecord, record_id)
    if not rec:
        return jsonify(error='No such record'), 404
    if not check_record_access(rec, request.user):
        return jsonify(error='Record unavailable'), 403
    if not rec.result:
        return jsonify(error='Record results not available'), 404

    response = jsonify(dict(rec.result.to_dict(), patient=rec.patient.to_dict() if rec.patient else None))
    response.headers['Content-Disposition'] = f'attachment; filename=Report_{rec.id}.json'
    return response

@app.route('/api/ecg/records', methods=['GET'])
@token_required
def get_all_records():
    if request.user.get('role') == 'patient':
        patient_id = request.user.get('patientId')
        records = ECGRecord.query.filter_by(patient_id=patient_id).order_by(ECGRecord.created_at.desc()).all()
    else:
        records = ECGRecord.query.order_by(ECGRecord.created_at.desc()).all()
    results = []
    for r in records:
        patient = db.session.get(Patient, r.patient_id)
        res = r.result
        results.append({
            'id': r.id,
            'filename': r.filename,
            'createdAt': r.created_at.isoformat() + 'Z',
            'analyzedAt': res.created_at.isoformat() + 'Z' if res else None,
            'provenance': res.provenance if res else None,
            'status': r.status,
            'category': r.category,
            'severity': res.overall_severity if res else 'unknown',
            'patientName': patient.name if patient else 'Unknown',
            'patientRef': patient.reference_id if patient else 'N/A'
        })
    return jsonify(results), 200

# --- DOCTOR PORTAL & SECURITY STATS ---

@app.route('/api/dashboard/stats', methods=['GET'])
@token_required
@role_required(['doctor', 'admin'])
def get_dashboard_stats():
    total_ecgs = ECGRecord.query.count()
    pending = ECGRecord.query.filter_by(status='queued').count() + ECGRecord.query.filter_by(status='processing').count()
    completed = ECGRecord.query.filter_by(status='complete').count()

    distribution = dict.fromkeys(('normal', 'borderline', 'abnormal', 'unknown'), 0)
    for severity, count in db.session.query(AnalysisResult.overall_severity, db.func.count(ECGRecord.id)).select_from(
            ECGRecord).outerjoin(AnalysisResult).filter(ECGRecord.status == 'complete').group_by(
                AnalysisResult.overall_severity).all():
        distribution[severity if severity in distribution else 'unknown'] += count
    critical = distribution['abnormal']

    # Recent Uploads
    recent_records = ECGRecord.query.order_by(ECGRecord.created_at.desc()).limit(5).all()
    recent = []
    for r in recent_records:
        patient = db.session.get(Patient, r.patient_id)
        res = r.result
        recent.append({
            'id': r.id,
            'filename': r.filename,
            'status': r.status,
            'createdAt': r.created_at.isoformat() + 'Z',
            'analyzedAt': res.created_at.isoformat() + 'Z' if res else None,
            'provenance': res.provenance if res else None,
            'patientName': patient.name if patient else 'Unknown'
        })

    return jsonify({
        'totalECGs': total_ecgs,
        'pendingAnalyses': pending,
        'completedAnalyses': completed,
        'criticalCases': critical,
        'severityDistribution': distribution,
        'failedAnalyses': ECGRecord.query.filter_by(status='failed').count(),
        'recentUploads': recent
    }), 200

@app.route('/api/dashboard/audit', methods=['GET'])
@token_required
@role_required(['admin'])
def get_audit_logs():
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(100).all()
    return jsonify([l.to_dict() for l in logs]), 200

# --- PTB-XL DATASET EVALUATION ENDPOINTS ---

@app.route('/api/ptbxl/metrics', methods=['GET'])
@token_required
@role_required(['doctor', 'admin'])
def get_ptbxl_metrics():
    metrics_path = os.path.join('outputs', 'ptbxl_metrics.json')
    if os.path.exists(metrics_path):
        with open(metrics_path, 'r') as f:
            try:
                metrics = json.load(f)
                metrics['sampleUnit'] = 'beat windows with recording-level proxy labels'
                metrics['limitations'] = 'Historical segment split, test used for validation, active model linkage unknown'
                return jsonify(metrics), 200
            except Exception as e:
                return jsonify({'error': f"Failed to parse metrics: {str(e)}"}), 500
    else:
        # Default structured empty metrics response
        return jsonify({
            'overallAccuracy': None,
            'totalTestRecords': 0,
            'perClassMetrics': {},
            'confusionMatrix': []
        }), 200

@app.route('/api/ptbxl/evaluate', methods=['POST'])
@token_required
@role_required(['doctor', 'admin'])
def evaluate_ptbxl():
    return jsonify(error='Disabled. Historical metrics only. Training is offline.'), 410


@app.route('/api/ptbxl/confusion-matrix', methods=['GET'])
@token_required
@role_required(['doctor', 'admin'])
def get_ptbxl_confusion_matrix():
    cm_path = os.path.join(os.getcwd(), 'outputs', 'ptbxl_confusion_matrix.png')
    if os.path.exists(cm_path):
        return send_file(cm_path, mimetype='image/png')
    else:
        return jsonify({'error': 'Confusion matrix image not found.'}), 404

if __name__ == '__main__':
    print("ECG Analysis Platform Backend Starting...")
    print("API Base: http://localhost:8000")
    print("=" * 60)
    app.run(debug=False, host='127.0.0.1', port=int(os.getenv('PORT', '8000')))

