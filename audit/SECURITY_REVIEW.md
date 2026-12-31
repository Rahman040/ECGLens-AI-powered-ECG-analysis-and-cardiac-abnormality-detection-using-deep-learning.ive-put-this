# Access and configuration review

Defensive implementation and functional checks only. No penetration testing, vulnerability discovery or certification. See test_audit.py for synthetic account policy checks. The baseline incident and recovery are documented in AUDIT_BEFORE_FIXES.md. Privileged roles continue to cover the whole local directory, as in the existing design. There is no clinician-to-patient assignment model.

| backend.py route or function | Enforced policy |
|---|---|
| health | Public status, no records. Database configured does not verify connectivity |
| login, register_patient | Public. Signup creates a new patient and linked patient user. Passwords use Werkzeug hashing |
| register, register_doctor | Administrator only. Generic staff route limits roles to doctor or admin |
| logout | Signed session only. Revokes its identifier in this running process |
| get_patients, create_patient | Doctor or admin |
| get_patient_timeline | Linked patient or staff |
| upload_file | Patient bound to account, staff selects a reference. New uploads get patient-scoped SHA-256 keys. Original raw digests are recognized for their patient only |
| get_status, get_results, PDF, CSV, JSON | Owner or staff. No public report links. No-store responses |
| get_all_records | Filtered to patient ID or staff directory |
| trigger_batch_analysis, compare_results, delete_records, get_batch_pdf_report | All IDs authorized before any action. Owner or staff, 1–100 IDs. Processing records cannot be deleted |
| get_dashboard_stats, get_ptbxl_metrics, get_ptbxl_confusion_matrix | Staff only |
| get_audit_logs | Admin only |
| evaluate_ptbxl | Staff receives 410, no execution |

Token validation uses HS256 with required expiry, string subject and random session ID. Current account and role are fetched from SQLite. Sessions last two hours. With no JWT_SECRET, restart changes the signing key. Logout clears local storage and attempts revocation. Process-local revocation is unsuitable for shared-key multi-worker deployments. The browser uses local storage, so use a dedicated local profile and sign out. Older tokens require a new login. Existing accounts and password hashes were preserved, including potentially weak historical demo credentials. Use separate installations and accounts outside the demo.

SQLite audit entries are plaintext and selective, including login outcomes, registration, successful uploads and deletion. They are not a complete access history. Historical logs, database, uploads, backups, exported files and Git history need private storage. The original database is already tracked. No history rewrite or push was performed. No encryption-at-rest, regulatory compliance or guaranteed protection is asserted.

First-party credential defaults were removed from startup, scratch utilities, reset tool, Compose and current instructions. The packaged backend copies selected sources and saved metrics, with models mounted read-only in Compose. Allowed web origins default to localhost and 127.0.0.1 on 3000. ECG_ORIGINS can select a comma-delimited list. Flask binds loopback in backend.py, debug off. Container publishing is restricted to loopback. Container startup was not tested. A new Compose installation needs deliberate database persistence and provisioning.

CSV parsing checks finite numerical data and structure rather than trusting MIME alone. The request cap is 11 MiB including form overhead, file cap 10 MiB. The application creates random private filenames and removes rejected or duplicate temporary files. Any abnormal process termination can still leave an orphan. Historical non-CSV attachments are preserved. The single-process job queue is not durable across restarts.

Dependency compatibility was checked locally with pip check, frontend compilation and actual inference. The requests warning and SciPy deprecation are recorded in TEST_RESULTS.md. No dependency upgrades, exploit research or dependency vulnerability scan were performed. Treat production readiness as unverified.
