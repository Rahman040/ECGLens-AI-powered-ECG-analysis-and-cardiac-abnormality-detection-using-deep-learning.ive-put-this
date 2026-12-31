# Baseline and first checkpoint

demo-preparation c57ed1f398d7336575e12e3b5566de6842822815 matched git ls-remote origin HEAD. Paths and lines refer to pre-edit working tree. Q means queue_manager.py process_record (60–153 load_ml_model, 952 onward generate_pdf_report), B means backend.py route starting at that line. TSX paths resolve under frontend/src/app or components per inventory. H high, M medium. Evidence is static except where observations are given. Proposed work pending at this checkpoint.

Local differences from upstream include demo-specific guards A01–05, A07, A11, C03–06, PDF helper E01/03/05, layout and score rendering, seed script, database and reports. Other cited defects are inherited unless noted. Authorship of uncommitted edits cannot be established. No existing browser fix counted as proven yet.

Baseline experiment used identical seed 100 bytes with sample.csv, LBBB.csv, demo name and disabled model. Flask resolved the original instance despite chdir. Four extra records and results were appended. Verified all original rows identical in all five tables and only those additions, archived post-state privately and restored exact original file from verified ZIP. No live samples used. Backup under the private local backup directory. Future tests require explicit engine checks.

| Issue ID | Reported issue | Verification status | Severity | File and line | Evidence | Proposed solution |
|---|---|---|---|---|---|---|
| A01 | QRS | PARTIALLY FIXED | High | queue_manager.py:370 process_record | RR × .12 gives 97.3 ms vs demo 77.8 | Use R onset to offset everywhere |
| A02 | PR | PARTIALLY FIXED | High | queue_manager.py:371 process_record | RR × .19 outside demo | P onset to QRS onset |
| A03 | QT | PARTIALLY FIXED | High | queue_manager.py:372 process_record | RR × .40 outside demo | QRS onset to T offset |
| A04 | QTc | PARTIALLY FIXED | High | queue_manager.py:373 process_record | Bazett applied to estimated QT | Use paired preceding RR in seconds |
| A05 | ST | PARTIALLY FIXED | High | queue_manager.py:668 process_record | Normal on ordinary sample | Not assessed |
| A06 | Rate | PARTIALLY FIXED | High | queue_manager.py:349 process_record | NeuroKit mean without sufficient beat guard | Use detected RR and verified frequency |
| A07 | HRV | PARTIALLY FIXED | High | queue_manager.py:357 process_record | Different ddof fallback | Report sample RR SD in ms and NN limitation |
| A08 | Peaks | CONFIRMED | High | queue_manager.py:345 process_record | Missing P/T counts copied from R | Only aligned detected peaks |
| A09 | Sampling | CONFIRMED | High | queue_manager.py:268 process_record | CSV fixed 360 Hz | Read metadata and disclose default |
| A10 | Quality | CONFIRMED | High | queue_manager.py:278 process_record | Second column by position, no finite guard | Validate column, length, variability and quality |
| A11 | Duration | CONFIRMED | High | queue_manager.py:774 process_record | 2000 samples marked 10 s vs actual 30 s, ResultsModule:57 cuts to 1000 | Keep samples and seconds aligned |
| B01 | Images | CONFIRMED | Critical | queue_manager.py:458 process_record | Generated lead | Reject |
| B02 | Filename | CONFIRMED | Critical | queue_manager.py:214 process_record | LBBB.csv unchanged for CSV but demo name changes measurements, image branch uses condition | Ignore names for analysis |
| B03 | validate_ecg_file PDF | CONFIRMED | High | validator.py:84 validate_ecg_file | Picker accepts, whitelist excludes, unreachable synthetic path Q436 | Explicitly reject |
| B04 | validate_ecg_file DICOM | CONFIRMED | Critical | validator.py:195 validate_ecg_file | No waveform decoder in digital branch Q265 | Reject |
| B05 | Formats | CONFIRMED | High | queue_manager.py:293 process_record | WFDB pair names lost, MAT flattened, Excel positional | Restrict to tested CSV |
| B06 | Synthetic | CONFIRMED | Critical | queue_manager.py:844 generate_synthetic_lead | generate_synthetic_lead and frontend/src/lib/ecg-utils.ts:334 mocks | Remove patient paths |
| C01 | Provenance | UNVERIFIED | High | queue_manager.py:106 load_ml_model | Loaded ecg_cnn_lstm.keras, no run manifest | Do not infer training history |
| C02 | Architecture | NOT A DEFECT | Medium | queue_manager.py:82 load_ml_model | Archive and label array agree A L N R V | Require exact mapping |
| C03 | Inference | PARTIALLY FIXED | High | queue_manager.py:400 process_record | 36 N predicted but ordinary findings omit N | Expose all counts |
| C04 | Missing-model | CONFIRMED | Critical | queue_manager.py:257 process_record | None still completed with 95% HR | Fail closed |
| C05 | Preprocessing | CONFIRMED | High | queue_manager.py:388 process_record | Global peak scaling vs train_ptb_xl.py:181,272 filters and per-window scaling | Align and compare |
| C06 | Scores | PARTIALLY FIXED | High | queue_manager.py:635 process_record | Multipliers outside demo | Only mean winning scores per class |
| C07 | Risk | CONFIRMED | High | queue_manager.py:764 process_record | Rules described as clinical conclusions | Remove predictive claims |
| D01 | annotations | PARTIALLY FIXED | Medium | main.py:526 module | X shape 43312 by 256 and labels verified, model linkage missing | Recheck annotation counts |
| D02 | Dashboard MIT | CONFIRMED | High | frontend/src/app/dashboard/page.tsx:402 DashboardPage | 98.81% literal and STATUS_REPORT.txt:200 range | Withdraw |
| D03 | Accuracy | PARTIALLY FIXED | High | outputs/ptbxl_metrics.json:2 | 316 diagonal of 385, no model binding | Label historical |
| D04 | Dashboard units | CONFIRMED | Medium | frontend/src/app/dashboard/page.tsx:327 DashboardPage | totalTestRecords is windows | Relabel |
| D05 | split | CONFIRMED | High | train.py:72 module | Segment split also train_ptb_xl.py:288 | Group by source |
| D06 | run_fine_tuning labels | CONFIRMED | High | train_ptb_xl.py:274 run_fine_tuning | Recording code repeated | Disclose proxies |
| D07 | run_fine_tuning validation | CONFIRMED | High | train_ptb_xl.py:319 run_fine_tuning | Test used in fit | Separate folds |
| D08 | Evaluation | CONFIRMED | Critical | backend.py:800 evaluate_ptbxl | Calls train_ptb_xl.py:325 saving active archive | Disable and isolate offline outputs |
| D09 | Dashboard comparison | CONFIRMED | High | frontend/src/app/dashboard/page.tsx:402 DashboardPage | 28% literal, unseen claim unsupported | Historical matrix only |
| E01 | Results PDF | PARTIALLY FIXED | High | frontend/src/components/results/ResultsModule.tsx:81 ResultsModule | Local helper wired, PDF generated, browser pending | Verify click |
| E02 | Share | CONFIRMED | Medium | frontend/src/components/results/ReportActions.tsx:46 ReportActions | No handler | Disable with explanation |
| E03 | Reports | PARTIALLY FIXED | High | frontend/src/app/reports/page.tsx:52 ReportsPage | Local helper with bearer, browser pending | Verify |
| E04 | History | CONFIRMED | High | frontend/src/components/portal/PatientDashboard.tsx:300 PatientDashboard | View only | Add direct download |
| E05 | Timeline | PARTIALLY FIXED | High | frontend/src/app/patients/page.tsx:107 PatientsPage | Helper wired locally, browser pending | Verify |
| E06 | Batch PDF | CONFIRMED | High | backend.py:554 get_batch_pdf_report | Separate rendering and access path | Reuse individual renderer |
| E07 | JSON | PARTIALLY FIXED | Medium | backend.py:699 get_json_report | No attachment, CSV omits QT | Include identity and QT |
| E08 | Filename | PARTIALLY FIXED | Medium | backend.py:547 get_pdf_report | Missing patient breaks name | Use record fallback |
| E09 | PDF | CONFIRMED | High | queue_manager.py:991 generate_pdf_report | Default age 40, raw Paragraph markup | Escape and use unavailable |
| E10 | Dashboard distribution | CONFIRMED | High | frontend/src/app/dashboard/page.tsx:154 DashboardPage | All noncritical counted normal | Group explicit statuses |
| E11 | Stats | PARTIALLY FIXED | Medium | backend.py:738 get_dashboard_stats | Queued plus processing correct, abnormal called critical | Count complete abnormal only |
| E12 | PDF parity | CONFIRMED | High | queue_manager.py:1017 generate_pdf_report | Normal ST fallback, QT omitted | Align exports and UI |
| E13 | Short intervals | NOT A DEFECT | Medium | queue_manager.py:650 process_record | Shortened PR and QTc Q705 already borderline, demo QTc observed | Retain regression |
| E14 | Controls | CONFIRMED | Medium | frontend/src/components/results/ReportActions.tsx:46 ReportActions | Disconnected Share and unsupported picker | Disable stale controls |
| F01 | Doctor | CONFIRMED | Critical | backend.py:204 register_doctor | Public route | Admin only |
| F02 | Defaults | CONFIRMED | Critical | backend.py:88 module | Automatic credentials and static fallback | Remove automatic seeding |
| F03 | Ownership | PARTIALLY FIXED | Critical | backend.py:478 compare_results | Single checks present, batch policy inconsistent | Common authorization |
| F04 | Route policy | PARTIALLY FIXED | Critical | backend.py:500 delete_records | Multi-record operations lack shared guard | Preauthorize full selection |
| F05 | Authentication | PARTIALLY FIXED | High | backend.py:47 token_required | Signed exp, password hash, stale role claims | Resolve user on request |
| F06 | Duplicate | CONFIRMED | Critical | backend.py:356 upload_file | Global lookup before patient | Scope digest |
| F07 | Upload | PARTIALLY FIXED | High | backend.py:341 upload_file | Client-derived temp name | Bound and randomize |
| F08 | Login | CONFIRMED | High | frontend/src/app/login/page.tsx:332 LoginPage | Compliance claim | Remove |
| F09 | AuditLog | CONFIRMED | High | models.py:136 AuditLog | Plain columns contradict login | Disclose |
| F10 | Configuration | PARTIALLY FIXED | High | backend.py:17 module | Wildcard CORS, debug off, dependency review incomplete | Restrict origins |
| G01 | tearDown | CONFIRMED | Critical | test_backend.py:46 tearDown | drop_all after late binding config | Force isolation before import |

## Verification addendum

The baseline table preserves initial assessments. Browser inspection later confirmed that My History is the shared reports route. E04 originally examined only the home ledger, so its broad download allegation was incorrect. E01, E03, E04 and E05 already had the authenticated download binding in this checkout. The shared renderer and direct home ledger needed separate work. The local code for PR and QTc already labeled short values borderline. See the final report for disposition. Source locations above refer to the pre-edit checkout. G01 was discovered locally and also exists upstream.
