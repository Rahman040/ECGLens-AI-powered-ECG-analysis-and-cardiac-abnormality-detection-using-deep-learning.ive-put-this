# Start and demonstrate ECGenius

Use de-identified data only. The app is an academic prototype. Existing patient associations in the staged MIT-BIH demonstration are fictional. Stop previous instances with Ctrl+C in their terminals. Sign out of any old session after changing servers. A restart without a configured signing key invalidates sessions, leaving accounts intact.

## Standard local instance

Run these commands in two separate PowerShell windows from your clone. A fresh clone starts with an empty SQLite database. Follow the README to provision an administrator. Logging in writes an audit entry. For a demonstration with no writes to that file, use the disposable option below instead.

~~~powershell
# From the repository root
Remove-Item Env:DATABASE_URL,Env:ECG_UPLOAD_DIR,Env:ECG_ORIGINS -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m flask --app backend run --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8000'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
~~~

Open [the demo](http://127.0.0.1:3000/login) with a local staff account. After uploading a demo sample, open Patients, select the fictional patient, and choose Download Report PDF. Reports → PDF, CSV or JSON. Dashboard shows rule flags and separately displays the historical PTB-XL experiment. Legacy records were not recalculated. The app has no public sharing links.

## Disposable demonstration and controlled reanalysis

This option starts a new database and upload directory, with a new result generated from a seed clip. It does not copy existing patient histories. For an old recording, use a de-identified copy of the original CSV with verified sampling metadata. Upload it in this disposable environment and compare the new export to the preserved report. Do not edit the old database row or replace old PDFs. A duplicate in the same patient history returns the existing record.

~~~powershell
# From the repository root
$env:ECG_TEST_PASSWORD = Read-Host 'Choose a temporary test-only password'
.\.venv\Scripts\python.exe audit_server.py
~~~

~~~powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8108'
npm.cmd run dev -- --hostname 127.0.0.1 --port 3107
~~~

Wait for Flask to print its listener, then open [the disposable portal](http://127.0.0.1:3107/login). Use reviewpatient and your temporary password. Open View Results, Download PDF, then My History. Sign out. Use reviewstaff with the same temporary password. Choose DEMO-MITBIH-100-seed.csv and DEMO-MITBIH-101-seed.csv under reports/upload_samples. Leave fictional references in place. Select Analyze Ingested Queue, wait for both to complete and try Export Batch PDF before leaving the queue. Compare Selected compares every complete item. Avoid all files ending in -live.csv.

Stop both processes with Ctrl+C. The disposable data stays under the printed, ignored instance/.demo-backups subdirectory for review. Clear the temporary environment variable with Remove-Item Env:ECG_TEST_PASSWORD. The initial database is never automatically seeded. For a new empty installation only, reset_passwords.py --init-admin USERNAME prompts for a local administrator password. Existing administrators may create doctors with an authenticated POST to /api/auth/register/doctor containing username and password.
