# Demonstration ECG samples

Use the [local setup guide](../QUICKSTART.md) and sign in with your own local staff account. Open Analysis and upload DEMO-MITBIH-100-seed.csv and DEMO-MITBIH-101-seed.csv under [upload_samples](upload_samples/). Use fictional patient details. After analysis, open a result or report to download a PDF. For batch export, stay on the queue screen after the analyses complete.

The files are 30-second, 360 Hz clips from the corresponding MIT-BIH Arrhythmia Database WFDB recordings in dataset/. They contain calibrated mV values and retain both source leads. The analyzer selects MLII when present. The -live.csv clips are reserved for demonstration. Automated regression tests use the non-reserved seed clips.

Original generated PDFs and the historical demonstration database are maintained locally. This distribution provides the input clips and generates new reports on demand.
