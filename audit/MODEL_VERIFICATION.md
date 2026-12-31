# Model and data evidence

## Active network

queue_manager.py load_ml_model builds the following Sequential model and maps weights in memory from model.weights.h5 within models/ecg_cnn_lstm.keras. The model config inside that archive agrees. There is no checkpoint or guessed-label fallback. The separate model_architecture.json is not the runtime definition.

* Input (batch, 256, 1). Three Conv1D blocks use ReLU, same padding and filters/kernel 64/5, 128/5, 256/3. Each has batch normalization, valid max pooling of 2 and dropout 0.2.
* A 128-unit tanh LSTM returns its final output, then dropout 0.3, Dense 64 ReLU, dropout 0.3, Dense 5 softmax.
* label_classes.npy indexes 0 A premature atrial, 1 L left bundle branch block, 2 N normal beat, 3 R right bundle branch block, 4 V premature ventricular. A label describes the highest-scoring window class. Scores average winning softmax values within each class and are uncalibrated. They do not measure diagnostic certainty.
* The 30-second 100 seed has 37 detected R positions, 36 complete windows and 36 N predictions, mean winning score 65.2%. Baseline ordinary CSV omitted N in findings. The source annotation count in seconds 10–40 was 36 N. This is an aggregate check, not adjudicated beat matching.

## Data reconstruction

verify_datasets.py reproduced all 43,312 rows of outputs/X.npy to absolute tolerance 4e-7 and all y labels in order. Source WFDB records from main.py were 100, 101, 106, 108, 109, 111, 114, 118, 119, 124, 200, 201, 207, 208, 209, 212, 213, 214, 231, 232. Counts were A 2,106, L 8,071, N 22,152, R 7,256, V 3,727. All 20 historical test recordings also had training segments. Reproduction used the local dataset files. No reserved upload was ingested.

The PTB-XL historical first-30-per-code selection gave 150 entries, 144 unique ECGs, 137 patients and 1,923 windows. Reconstructed stratified test support matched the saved matrix. All 133 test ECG IDs and all 126 test patient IDs occurred in training. Ground truth is a recording proxy for each window and the same ECG could be selected under multiple codes. The old training script passed test data to fit as validation. No original prediction vector or hash-bound run manifest established which checkpoint produced the report. Training on MIT-BIH followed by PTB-XL fine-tuning is plausible from code but unverified for the active file. No current-model accuracy was established.

## Saved experiment only

evaluate_ptb_xl.py recomputes every class metric from outputs/ptbxl_metrics.json. Diagonal 316/385 = 82.077922%, matching the stored float within rounding. Row order and prediction columns A L N R V. The 98.81%, 85–95% and approximately 28% claims lack traceable evidence for this archive.

| Proxy | Precision | Recall | F1 | Windows | Matrix row |
|---|---:|---:|---:|---:|---|
| A | 0.9508 | 0.7342 | 0.8286 | 79 | 58 1 12 2 6 |
| L | 0.7396 | 0.8353 | 0.7845 | 85 | 0 71 0 7 7 |
| N | 0.8228 | 0.9848 | 0.8966 | 66 | 1 0 65 0 0 |
| R | 0.8452 | 0.9103 | 0.8765 | 78 | 0 6 0 71 1 |
| V | 0.7846 | 0.6623 | 0.7183 | 77 | 2 18 2 4 51 |

## Preprocessing and future evaluation

MIT-BIH main.py takes channel zero at 360 Hz, fourth-order 0.5–40 Hz bandpass, 50 Hz notch Q30, db4 level 4 soft threshold proportional to sqrt(2 log n), whole-record min-max scaling and annotation centers. train.py uses these windows directly. The alternative train_model.py takes every tenth sample and scales by a maximum. PTB-XL takes lead II at index one, Fourier resamples to 360 Hz, similar filters but threshold proportional to sqrt(2n), min-max then per-beat peak scaling, and find_peaks. The runtime selects MLII before II, Lead II, ECG or Signal. NeuroKit cleans for peak timing and DWT delineation at source frequency. Model input alone is resampled by polyphase filtering to 360 Hz when necessary and scaled by absolute peak. Centers are rounded onto that grid. All use 128 samples before and 128 starting at the center.

Holding detected centers on clip 100, PTB-style preprocessing produced 33 V and 3 N, MIT-style 36 V, original and retained scaling 36 N. These short-clip trials do not identify optimal preprocessing. Resolve the run lineage and validate on genuinely independent recordings before changing scaling.

Offline runs require --offline-train and new output paths. MIT scripts require matching outputs/record_ids.npy from future extraction, absent from the old arrays. Group by patient where available, otherwise recording, verify class support, freeze splits and preprocessing before fitting. PTB uses [PhysioNet’s patient-aware folds](https://physionet.org/content/ptb-xl/1.0.2/) 1–8, 9 and 10. Do not start an independent evaluation from a checkpoint of unknown exposure. Use adjudicated beat labels for beat metrics or separately specified recording-level targets. Save dataset IDs, hashes, predictions, class support, split membership and configuration. No training was run.

## SHA-256 preservation

| File | Before | After |
|---|---|---|
| models/best_model.h5 | ccb8b937dec969b9491c1e3e695c5588f725f6435020d06235c6d9d909a91d2c | ccb8b937dec969b9491c1e3e695c5588f725f6435020d06235c6d9d909a91d2c |
| models/best_model.keras | 98be9079f17de78ad4e6d09143c818fbf90fd332d8dd18ab97fb1ee9f423ab96 | 98be9079f17de78ad4e6d09143c818fbf90fd332d8dd18ab97fb1ee9f423ab96 |
| models/ecg_cnn_lstm.keras | c2169da04a048042d0c82b12badcb1e9912891148e9fcc40ee1caf292d244ad1 | c2169da04a048042d0c82b12badcb1e9912891148e9fcc40ee1caf292d244ad1 |
| models/label_classes.npy | c76a0b66e838e1e66bd75eb5d0ac52279cb02e27b775ac1b1937290cc2c627a3 | c76a0b66e838e1e66bd75eb5d0ac52279cb02e27b775ac1b1937290cc2c627a3 |
| models/model_architecture.json | fc456e73cad7825aebccc88e0aa532516ea9d8a37161fd479f63a670e0d4354c | fc456e73cad7825aebccc88e0aa532516ea9d8a37161fd479f63a670e0d4354c |
