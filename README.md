# ECGenius / ECGLens

Academic ECG analysis prototype built with Flask, SQLite, Next.js, NeuroKit2 and an existing CNN-LSTM. Use de-identified examples. Measurements and beat classifications are experimental. This system has no established clinical diagnostic or prospective cardiac-risk performance.

[Start or restart the local app](audit/DEMO_GUIDE.md) · [Audit results](audit/AUDIT_AFTER_FIXES.md) · [Tests](audit/TEST_RESULTS.md) · [Model evidence](audit/MODEL_VERIFICATION.md) · [Limitations](audit/KNOWN_LIMITATIONS.md) · [Access controls](audit/SECURITY_REVIEW.md)

## Set up a fresh clone

Use Python 3.11 and Node.js 20.9 or newer. Run these commands from the repository root in PowerShell.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe reset_passwords.py --init-admin localadmin
~~~

The last command prompts for a new local password. Use the [startup guide](QUICKSTART.md) to start the backend on port 8000 and the frontend on port 3000. Sign in as localadmin and upload a sample CSV from reports/upload_samples. The sample source and suggested files are in [the demonstration notes](reports/README.md).

The clone includes the original model artifacts and offline research datasets. A local SQLite database is created on first use. Generated reports and runtime data are excluded from the distribution.

## Input contract

Upload a UTF-8 CSV with a header and one numerical sample per row. Lead priority is MLII, II, Lead II, ECG, Signal, case-insensitive. Include a constant integer sampling_rate column in Hz (also fs, sample_rate or sampling_rate_hz). Missing frequency defaults to a disclosed 360 Hz assumption. Convert or verify time-based traces first. If Sample is provided it must increment by one. Supply 5–120 seconds, 100–1000 Hz, at most 100,000 rows, 32 columns and 10 MiB. Keep decimal points and comma delimiters. Do not simply rename other formats. Images, PDF, DICOM, spreadsheets, MAT and WFDB uploads are unsupported. PDF, JSON and CSV **exports** require authentication.

## Measurement and reporting

The worker cleans the selected source trace, detects R positions and uses DWT landmarks. PR is P onset to QRS onset, QRS spans onset to offset, QT spans QRS onset to T offset. QTc uses the median of paired Bazett corrections, QT milliseconds divided by the square root of the preceding RR in seconds. Fewer than two valid measurements for any required interval stops analysis. See [ECG terminology](https://pmc.ncbi.nlm.nih.gov/articles/PMC1122394/). Mean RR and sample RR standard deviation use all detected beats. Heart rate is 60 divided by mean RR seconds. ST is not assessed. Sparse or erroneous landmarks are possible.

The classifier receives complete 256-sample windows at 360 Hz. Scores are uncalibrated class averages. The strongest rule category is displayed. N is a beat class, not an overall health assessment. Legacy reports may contain estimated or synthetic data and are retained for provenance. Existing demo reports and sample manifests are under reports/. Preserve the five reserved live clips.

## Local checks

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v test_backend test_audit
.\.venv\Scripts\python.exe evaluate_ptb_xl.py
.\.venv\Scripts\python.exe verify_datasets.py
Set-Location frontend
.\node_modules\.bin\tsc.cmd --noEmit
npm.cmd run lint
npm.cmd run build
~~~

Use the existing Python 3.11 environment and frontend dependencies. Training is separate and disabled by default. No training is necessary to run the application. Keep the database, backups, logs, uploads and reports private. Never commit them.
