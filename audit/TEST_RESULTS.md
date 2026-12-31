# Execution record

Commands below are relative to the repository root. Python 3.11.9 in .venv, Flask 3.0.0, NeuroKit2 0.2.9, WFDB 4.3.1, NumPy 1.26.4, tensorflow-cpu and Keras 2.14.0, PyJWT 2.8.0, ReportLab 4.1.0, PyPDF2 3.0.1. Node 24.15.0, Next 16.2.6 and React 19.2.4. No dependencies were replaced.

| Command or check | Observed result |
|---|---|
| git ls-remote origin HEAD | c57ed1f398d7336575e12e3b5566de6842822815, also local HEAD. Initial sandbox DNS denial retried read-only |
| .\.venv\Scripts\python.exe -m unittest -v test_backend test_audit | 13 pre-existing tests adapted for isolation, admin creation and real CSV, plus 10 regressions. Final combined run used the unittest loader on the same modules, 23 passed in 15.013 s. No reserved uploads. Earlier negative-format helper incorrectly read a record from HTTP 400, fixed and rerun |
| .\.venv\Scripts\python.exe scratch/test_login.py and scratch/debug_login.py | Both updated isolated wrappers returned 0, one test each, already counted above |
| .\.venv\Scripts\python.exe verify_datasets.py | 43,312 MIT rows and labels matched. PTB reconstruction 1,923 windows and 385 test samples. Overlap counts in model report |
| .\.venv\Scripts\python.exe evaluate_ptb_xl.py | Saved totals, per-class metrics and matrix arithmetic agree. No evaluation of new data |
| train.py, train_model.py, train_ptb_xl.py without flags, evaluate_model.py | Four expected exit code 1 refusals before fitting or writing model outputs. py_compile passed on Python application, test and training scripts |
| .\.venv\Scripts\python.exe -m pip check | No broken requirements reported. Requests issued a dependency compatibility warning about urllib3 and charset detection. SciPy emitted a NumPy scalar conversion deprecation in signal processing |
| In frontend, .\node_modules\.bin\tsc.cmd --noEmit, npm.cmd run lint, npm.cmd run build | Final exit codes 0, 0, 0. Production build generated eight static pages. Multiple lockfiles warning. Intermediate JSX and effect lint failures corrected |
| git diff --check | Passed. Database integrity_check returned ok. SHA-256 matched original database, five model-related files, existing PDF files and sample CSVs |

## Functional evidence

Tests cover both roles, independent A/B accounts, mixed-batch denial for comparison, deletion, analysis and PDF, scoped lists, status, results, timeline, exports, logout, model disabled, deduplication across names and patients including old hashes, non-overwrite of completed results, short PR/QTc rule handling, known landmark units, grouped splits, 250 Hz resampling and all dashboard buckets. Dashboard fixture of seven records gave four complete, two pending, one failed, one flagged abnormal, with one each of normal, borderline, abnormal and unknown among completed records. The duration and RR checks derive expectations from the actual stored peaks. The forced short-interval rule test uses controlled values only in the test process.

The baseline run accidentally appended four rows and four results in the demo file because changing working directory did not change Flask's instance binding. All five original tables were compared row by row, the post-run database was retained privately, and the original bytes were restored from the archived copy. No tests using drop_all ran there. Subsequent database tests use sqlite:///:memory: selected before import and check the engine. Browser and live tests used an explicit disposable SQLite path, a separate upload directory and synthetic credentials.

Live test after restarting outside sandbox loopback isolation, with the disposable server from DEMO_GUIDE.md running and the same temporary password in a separate terminal:

~~~powershell
$env:ECG_TEST_URL = 'http://127.0.0.1:8108'
$env:ECG_TEST_USER = 'reviewstaff'
$env:ECG_TEST_PASSWORD = Read-Host 'Temporary test password'
.\.venv\Scripts\python.exe uploads_test/e2e_api_test.py
~~~

Initial connection attempts timed out or preceded model readiness. The successful run observed login 200, upload 201, queue 200, processing at 10%, complete at 100%, results 200 and PDF 200 with PDF signature. In-process tests separately extracted patient identity, ST and interval text using PyPDF2, checked MIME and attachment headers, JSON equality, CSV measurements and both identities in merged PDF. Poppler rendered the single PDF for visual inspection. Symbol and ArialUnicode substitution warnings appeared, with no overlap seen on the inspected English sample.

Browser on 3107 with isolated Flask on 8108 showed patient login, one linked record, View Results, 29.9972 s last sample, 36 N, 65.2% score, 74 BPM, 37.4 ms RR SD, QTc 232.8 ms marked shortened and borderline, ST not assessed, and sharing disabled. Clicked Results PDF and My History PDF/CSV/JSON with successful server responses, no extra tab observed. Patient-home direct download attempt lost the browser continuation and remains unverified. Staff submitted seed 100 and 101 in one queue. Both reached 100%. Batch export returned 200. Staff Reports and timeline each yielded a completed browser download event. Staff dashboard showed 4 total, 4 completed, 0 pending, 0 abnormal and historical class metrics. Sign-out returned to login. Final session revocation and additional UI changes were checked by backend tests and build, without a second full browser pass.

## Formats and seed sweep

Digital UTF-8 comma-separated CSV is the only upload format enabled. A real 360 Hz seed was analyzed, and resampling it to 250 Hz with metadata retained 30 seconds and HR within 1 BPM. Negative extension checks submitted the same valid CSV under PNG, JPG, JPEG, PDF, DCM, DICOM, XLSX, DAT, HEA and MAT names. All were refused. Renamed PDF signature, arbitrary text and executable fixture rejected. No native decoding claimed. Local WFDB files are used by offline verification only.

Read-only worker sweep on reports/upload_samples/*-seed.csv. Twelve completed. Record 114 produced an explicit failure. The columns after the filename are BPM, QRS, PR, QT, QTc in ms and predicted window counts. None are clinical reference values.

~~~text
DEMO-MITBIH-100-seed.csv 74.0 95.8 177.8 206.9 232.8 {'A': 0, 'L': 0, 'N': 36, 'R': 0, 'V': 0}
DEMO-MITBIH-101-seed.csv 70.8 162.5 119.4 429.2 465.0 {'A': 2, 'L': 0, 'N': 32, 'R': 0, 'V': 0}
DEMO-MITBIH-106-seed.csv 71.3 145.8 56.9 452.8 478.8 {'A': 12, 'L': 0, 'N': 23, 'R': 0, 'V': 0}
DEMO-MITBIH-108-seed.csv 55.4 205.6 119.4 640.3 565.5 {'A': 8, 'L': 0, 'N': 19, 'R': 0, 'V': 0}
DEMO-MITBIH-109-seed.csv 93.5 316.7 56.9 375.0 472.6 {'A': 5, 'L': 0, 'N': 40, 'R': 1, 'V': 0}
DEMO-MITBIH-111-seed.csv 69.3 233.3 172.2 472.2 500.6 {'A': 0, 'L': 0, 'N': 33, 'R': 1, 'V': 0}
DEMO-MITBIH-114-seed.csv FAILED Fewer than two usable beats for pr_interval. Check lead and quality.
DEMO-MITBIH-118-seed.csv 72.8 166.7 111.1 288.9 320.8 {'A': 0, 'L': 0, 'N': 28, 'R': 7, 'V': 0}
DEMO-MITBIH-119-seed.csv 66.4 97.2 134.7 447.2 452.7 {'A': 1, 'L': 0, 'N': 28, 'R': 3, 'V': 0}
DEMO-MITBIH-124-seed.csv 50.1 127.8 163.9 508.3 459.3 {'A': 1, 'L': 0, 'N': 0, 'R': 24, 'V': 0}
DEMO-MITBIH-200-seed.csv 85.4 184.7 77.8 443.1 560.0 {'A': 31, 'L': 1, 'N': 10, 'R': 0, 'V': 0}
DEMO-MITBIH-201-seed.csv 88.0 233.3 80.6 436.1 552.9 {'A': 10, 'L': 0, 'N': 33, 'R': 0, 'V': 0}
DEMO-MITBIH-207-seed.csv 58.1 130.6 155.6 161.1 135.9 {'A': 6, 'L': 1, 'N': 13, 'R': 9, 'V': 0}
~~~
