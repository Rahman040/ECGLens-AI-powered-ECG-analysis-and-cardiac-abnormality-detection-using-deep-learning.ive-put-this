# ECGenius technical audit outcome

The application is suitable for a controlled academic demonstration with the limitations below. Do not interpret classifications, interval flags or the historical matrix as validated clinical results.

## Scope and disposition

58 rows cover the 57 numbered findings and G01. Initial classifications were 33 confirmed, 22 partial, 2 not defects and 1 unverified. These are investigation counts, not independent root causes. Subsequent browser evidence moved four download wiring allegations to already fixed, including a correction to E04. Final classification totals are 40 repaired or safely disabled, 4 previously wired, 11 partly resolved, 2 contradicted and 1 unverified. Repaired means the stated software defect was addressed. It does not imply full clinical validation or a separate end-to-end test for every row.

[Before and source lines](AUDIT_BEFORE_FIXES.md) · [First checkpoint](INTERIM.md) · [Test evidence](TEST_RESULTS.md) · [Checksums and datasets](MODEL_VERIFICATION.md) · [Access policy](SECURITY_REVIEW.md) · [Limitations](KNOWN_LIMITATIONS.md) · [Restart and demo](DEMO_GUIDE.md)

## Preservation and exception

Read-only GitHub HEAD matched local demo-preparation at c57ed1f398d7336575e12e3b5566de6842822815. No push, reset, retraining or schema change. The private backup the private local backup directory contains the SQLite backup checked for integrity, a ZIP of local changes, untracked reports and model artifacts verified against a 51-file SHA-256 manifest, and a preserved post-baseline copy. The original database already differed from Git.

The first baseline run mistakenly used the original Flask instance despite copying the working directory. Four synthetic test records and results were appended. The original rows were unchanged in all five tables. After confirming those were the only additions, the exact pre-run database file was restored. Final SHA-256 and SQLite integrity checks passed, with four users, 12 patients, 15 ECGs, 15 results and 28 audit entries. All original PDF and sample hashes matched. No reserved live clips were uploaded. Subsequent database tests used explicit, checked isolated bindings.

## Findings

| ID | Final state | Evidence or limitation |
|---|---|---|
| A01 | REPAIRED | Ordered QRS offsets and onsets. Landmark unit test and real sweep. |
| A02 | REPAIRED | P onset, P peak and QRS onset checked. Seed 114 withheld. |
| A03 | REPAIRED | QRS onset and ordered T peak and offset. Median across usable beats. |
| A04 | REPAIRED | Paired Bazett, milliseconds and RR seconds. Known interval fixture. |
| A05 | REPAIRED | ST not assessed in new results, browser and PDF. |
| A06 | REPAIRED | 60 / mean detected RR seconds. Checked 360 and 250 Hz. |
| A07 | PARTIAL | All-beat sample SD in ms, correctly labeled. No NN-only classifier or validated SDNN. |
| A08 | REPAIRED | Bounded detected peaks only. No copied P/T counts. No reference delineation labels. |
| A09 | REPAIRED | Explicit sampling_rate column or disclosed default. 250 Hz test. |
| A10 | PARTIAL | Finite, length, noise and landmark guards. No validated quality detector. |
| A11 | REPAIRED | Entire selected lead in seconds. Peak bounds tested. Canvas uses same amplitude transform. |
| B01 | REPAIRED | Disabled image uploads. Extension tests. |
| B02 | REPAIRED | Same bytes under different names yielded identical findings. No condition parsing. |
| B03 | REPAIRED | PDF input explicitly rejected, PDF output independent. |
| B04 | REPAIRED | DICOM refused. No waveform decoder claimed. |
| B05 | REPAIRED | CSV only. Negative format matrix in test_contract. |
| B06 | REPAIRED | Synthetic worker path, mock generator, fallback analyzer and artificial thumbnail removed. |
| C01 | UNVERIFIED | Artifact identified but no run manifest. |
| C02 | NOT A DEFECT | Archive config and labels agree. See MODEL_VERIFICATION. |
| C03 | REPAIRED | All classes accounted for. 36/36 N shown in browser for seed 100. |
| C04 | REPAIRED | Worker failed with model unavailable and persisted no result. |
| C05 | PARTIAL | Rate conversion verified. Training filter divergence retained after annotation check. |
| C06 | REPAIRED | Mean per-class winning score. Measurements unscored. Legacy provenance warning. |
| C07 | REPAIRED | Rule categories labeled. Gauge removed. Compatibility score explicitly described. |
| D01 | PARTIAL | Data reconstructed, exact active training membership unknown. |
| D02 | REPAIRED | Historical unsupported numbers removed from active documentation and dashboard. |
| D03 | PARTIAL | Historical matrix reproduced arithmetically. Raw predictions and model binding unavailable. |
| D04 | REPAIRED | Sample unit now beat windows. Dashboard reviewed. |
| D05 | PARTIAL | Split helpers and recording groups implemented. Legacy leakage remains. No retraining. |
| D06 | PARTIAL | Proxies disclosed, no independent PTB beat labels. |
| D07 | PARTIAL | Separate validation implemented in code, no independent evaluation executed. |
| D08 | REPAIRED | Staff gets 410, patients 403. No-fit CLI guards exercised. Hashes unchanged. |
| D09 | REPAIRED | Read-only matrix and per-class report. Historical limitations displayed. |
| E01 | ALREADY FIXED | Authenticated Results button returned HTTP 200 in browser flow. |
| E02 | REPAIRED | Sharing unavailable observed disabled. No public link. |
| E03 | ALREADY FIXED | Staff Reports browser download event confirmed. |
| E04 | ALREADY FIXED | My History browser requests succeeded. Added separate patient-home button, persistence unverified. |
| E05 | ALREADY FIXED | Doctor timeline browser download event confirmed. Incomplete entries now disabled. |
| E06 | REPAIRED | Two uploads completed. Batch request 200. Merged content checked for both identities. |
| E07 | REPAIRED | CSV QT and identity, JSON attachment with full patient. MIME and content checked. |
| E08 | REPAIRED | Authenticated attachments, sanitized references, fallback names. Browser disk names not all checked. |
| E09 | REPAIRED | Removed placeholder PDF age and escaped fields. English sample rendered. |
| E10 | REPAIRED | Four explicit category counts. Seven-record controlled dashboard test. |
| E11 | REPAIRED | Status totals and abnormal count checked independently. |
| E12 | REPAIRED | New waveform, ST, intervals and counts checked across storage, HTTP, PDF and browser. |
| E13 | NOT A DEFECT | Prior labels already borderline. Added short-value rule test. |
| E14 | PARTIAL | Disabled Share and unsupported formats. No exhaustive coverage of all interaction states. |
| F01 | REPAIRED | Admin-only registration. Public and non-admin denial, admin success. |
| F02 | REPAIRED | No automatic credential provisioning. Original accounts unmodified. |
| F03 | REPAIRED | Synthetic A/B single and batch permissions tested. |
| F04 | REPAIRED | Role checks and preauthorization on all batch actions. See SECURITY_REVIEW. |
| F05 | PARTIAL | Session expiry and process-local revocation. Persistent or distributed logout unavailable. |
| F06 | REPAIRED | Scoped digests with same-patient legacy compatibility, renamed duplicates checked. |
| F07 | REPAIRED | CSV-only contract, request cap and randomized temporary handling. Negative upload tests. |
| F08 | REPAIRED | Compliance wording removed from application. |
| F09 | REPAIRED | Plain audit storage disclosed. No encryption claim. |
| F10 | PARTIAL | Local configuration and dependency compatibility checked. Vulnerability scan excluded. |
| G01 | REPAIRED | Test binding precedes import and requires memory engine. Backup comparison confirmed. |

## Change map

Paths below are relative to the checkout. The baseline inventory is inventory.txt. The before table has the original code locations.

| Files | Reason |
|---|---|
| backend.py, models.py | Authoritative roles, sessions, scoped records and hashes, historical markers, explicit dashboard counts, authenticated reports and disabled training |
| validator.py, queue_manager.py, waveform_metrics/main.py | Shared CSV contract, real landmarks and inference, quality gates, original duration, single PDF renderer and CLI parity |
| main.py, offline.py, train.py, train_model.py, train_ptb_xl.py | Preserve recording identifiers on future extraction, split by group or fold, explicit isolated output paths |
| evaluate_model.py, evaluate_ptb_xl.py, verify_datasets.py | Disable invalid holdout claim, check historical aggregate arithmetic and reproduce overlap |
| seed_demo_data.py | Scoped duplicate matching, updated validator, preserve existing generated PDFs |
| test_backend.py, test_audit.py, audit_server.py, uploads_test/e2e_api_test.py | Isolated fixtures, integration regressions and local HTTP workflow |
| scratch/test_login.py, scratch/debug_login.py, reset_passwords.py | Replace credential-bearing diagnostics with isolated checks and remove automatic default resets |
| run.py, Dockerfile, docker-compose.yml, .gitignore | Local binding, Python 3.11, limited container copies, read-only model mount, environment secret and ignored run outputs |
| frontend/src/app/layout.tsx, page.tsx, login/page.tsx | Accurate metadata, session rendering, visible errors, patient-only self-registration |
| frontend/src/app/dashboard/page.tsx, reports/page.tsx, patients/page.tsx | Real category distribution, historical matrix disclosure, provenance and download availability |
| frontend/src/components/dashboard/AnalysisDashboard.tsx, ECGCanvas.tsx | Remove result logging and staged rendering, align markers with waveform, respond to resize |
| frontend/src/components/portal/PatientDashboard.tsx, ComparativeWorkspace.tsx | Direct history download, patient upload contract, RR SD and legacy labels |
| frontend/src/components/results/ResultsModule.tsx, ReportActions.tsx, FindingCard.tsx | Time axis, QT, severity and score wording, disabled sharing |
| frontend/src/components/ui/AuthWrapper.tsx, Sidebar.tsx | Session rendering and logout |
| frontend/src/components/upload/BatchUploadZone.tsx, FilePreview.tsx, UploadZone.tsx | CSV-only picker, staff metadata, batch errors and removal of fake preview |
| frontend/src/lib/api.ts, download-report.ts, ecg-utils.ts, signal-analyzer.ts, types.ts | Correct API paths, checked MIME, removal of mock and fallback logic, provenance types |
| README.md, QUICKSTART.md, SYSTEM_OVERVIEW.md, STATUS_REPORT.txt, frontend/README.md, reports/README.md, audit/* | Replace stale instructions, document historical data, limitations and verification |

Pre-existing edits in DetectedPatterns.tsx, database and existing binary artifacts were retained. The app and tests use the prior download helper and existing weights. No broad dependency upgrades were made.

## Distribution

Preservation statements above refer to the audited local workspace. The publication snapshot excludes private databases, local audit logs, backups and generated patient reports. It includes model artifacts, source fixtures and audit findings with local paths redacted.
