# Interim audit · first 20 minutes

Checkpoint 17:24 UTC. See AUDIT_BEFORE_FIXES.md for each allegation and original line references. No demo uploads consumed. All original report, seed, model, label and database hashes rechecked. See baseline for the four unintended test inserts and verified restoration before changes.

| Scope | Completed at checkpoint | Pending |
|---|---|---|
| A01–11 | Measured landmarks, Bazett, detected RR SD, CSV rate metadata, ST unavailable, length and bounds guards, canvas alignment | Broader quality and frequency tests, reference validation of intervals |
| B01–06 | CSV-only ingestion, no filename-driven generation, negative format tests | Review dormant utilities and documentation |
| C01–07 | Active archive inspected, actual inference, unavailable model failure, class counts, uncalibrated scores, rule labels | Provenance unknown. Two candidate filter chains badly disagreed with seed 100 annotations, retained original scaling |
| D01–09 | Reproduced 43312 labels and windows, verified 316/385 matrix and class metrics, disabled online training, isolated offline scripts and added group splits | No independent holdout, training intentionally not executed, no checkpoint-to-report manifest |
| E01–14 | Single and merged PDF contents, CSV and JSON via Flask tests. Disabled Share. Added direct history download, corrected charts | Browser clicks and live HTTP test, final production build and lint rerun |
| F01–10 | Admin gate, account lookup, role and record checks, patient-scoped duplicate handling, temporary files, origin controls, removed public claims | Further configuration cleanup, session lifecycle, dependency compatibility. Offensive work excluded |
| G | 13 adapted existing and 5 additional tests passed, isolated Flask and Next servers started, TypeScript produced no diagnostics. First build passed on intermediate revision. Lint found prefer-const, edit applied | Retest final changes, finish security and demo documentation, record limitations |

The 30-second MIT-BIH 100 seed produced 36 N windows, 74.0 BPM, QRS 95.8 ms and QTc 232.8 ms after changes. These are software outputs, not verified physiological values. Inspect the short QTc flag critically. No training or writes to the GitHub remote.
