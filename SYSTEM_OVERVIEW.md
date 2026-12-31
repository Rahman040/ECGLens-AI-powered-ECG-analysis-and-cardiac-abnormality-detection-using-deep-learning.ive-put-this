# ECGenius architecture

The Next.js client uses NEXT_PUBLIC_API_URL to reach Flask. Staff and patient uploads use POST /api/ecg/upload with a bearer token. The validator checks CSV contents, the server binds a patient and checks duplicates, then POST /api/ecg/analyze/batch queues records. A daemon thread runs QueueManager.process_record. The UI polls GET /api/ecg/status/<id> and retrieves GET /api/ecg/results/<id> after completion.

SQLite stores accounts, patient references, record metadata, results, waveform JSON, findings and selective audit events. The source CSV stays in the upload directory. The app serves recorded measurements in authenticated exports. A shared renderer produces individual and merged PDFs. Dashboard aggregates are grouped by status and category. Online training is disabled.

[Input and measurements](README.md) · [Local startup](audit/DEMO_GUIDE.md) · [Permissions](audit/SECURITY_REVIEW.md) · [Offline experiments and limitations](audit/MODEL_VERIFICATION.md)
