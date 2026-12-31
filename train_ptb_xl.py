"""Offline weak-label research only. No independent validation of existing weights."""
from offline import offline_run, ptb_indices
if __name__ != '__main__':
    raise RuntimeError('Offline training scripts cannot be imported')
run = offline_run()

import os
import ast
import json
import numpy as np
import pandas as pd
import wfdb
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.signal import resample, butter, filtfilt, iirnotch, find_peaks
import pywt
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import classification_report, confusion_matrix

METADATA_DIR = 'ptb_xl_temp'
OUTPUTS_DIR = run / 'outputs'
PLOTS_DIR = run / 'plots'


def bandpass_filter(sig, lowcut=0.5, highcut=40, fs=360, order=4):
    nyquist = 0.5 * fs
    low = lowcut / nyquist
    high = highcut / nyquist
    b, a = butter(order, [low, high], btype='band')
    return filtfilt(b, a, sig)

def notch_filter(sig, freq=50, fs=360, Q=30):
    b, a = iirnotch(freq, Q, fs)
    return filtfilt(b, a, sig)

def wavelet_denoise(sig, wavelet='db4', level=4):
    coeffs = pywt.wavedec(sig, wavelet, level=level)
    sigma = np.median(np.abs(coeffs[-1])) / 0.6745
    threshold = sigma * np.sqrt(2 * len(sig))
    denoised_coeffs = [pywt.threshold(c, threshold, mode='soft') for c in coeffs]
    return pywt.waverec(denoised_coeffs, wavelet)

def preprocess_signal(lead_ii_signal, fs_original):
    num_samples_360 = int(len(lead_ii_signal) * 360 / fs_original)
    sig_resampled = resample(lead_ii_signal, num_samples_360)
    bp = bandpass_filter(sig_resampled, fs=360)
    notch = notch_filter(bp, fs=360)
    wt = wavelet_denoise(notch)[:len(notch)]
    norm = MinMaxScaler().fit_transform(wt.reshape(-1, 1)).flatten()
    return norm

def run_fine_tuning():
    csv_path = os.path.join(METADATA_DIR, 'ptbxl_database.csv')
    if not os.path.exists(csv_path):
        print(f"[ERROR] PTB-XL database CSV not found at {csv_path}!")
        return
        
    df = pd.read_csv(csv_path)
    
    def parse_scp(val):
        try:
            return ast.literal_eval(val)
        except:
            return {}
            
    df['scp_dict'] = df['scp_codes'].apply(parse_scp)
    
    targets = {
        'N': 'NORM',
        'L': 'CLBBB',
        'R': 'CRBBB',
        'V': 'PVC',
        'A': 'PAC'
    }
    
    selected_records = []
    
    # Select up to 30 unambiguous records per proxy class
    for label, code in targets.items():
        matching = df[df['scp_dict'].apply(lambda d: d.get(code, 0.0) == 100.0 and
            sum(d.get(target, 0.0) == 100.0 for target in targets.values()) == 1)]
        # Sample up to 30 records
        limit = 30
        sampled = matching.head(limit).copy()
        sampled['proxy_label'] = label
        selected_records.append(sampled)
        print(f"[INFO] Selected {len(sampled)} records for class: {label}")
        
    eval_df = pd.concat(selected_records).reset_index(drop=True)
    
    eval_df = eval_df.drop_duplicates('ecg_id', keep=False)
    if eval_df[['patient_id', 'strat_fold']].isna().any().any():
        raise ValueError('Patient and fold metadata required.')
    # 2. Download files dynamically
    print("\n[INFO] Checking/downloading signal records from PhysioNet...")
    for idx, row in eval_df.iterrows():
        base_path = row['filename_lr']
        dat_file = f"{base_path}.dat"
        hea_file = f"{base_path}.hea"
        
        local_dat = os.path.join(METADATA_DIR, dat_file)
        local_hea = os.path.join(METADATA_DIR, hea_file)
        
        if not os.path.exists(local_dat) or not os.path.exists(local_hea):
            try:
                os.makedirs(os.path.dirname(local_dat), exist_ok=True)
                wfdb.dl_files('ptb-xl', dl_dir=METADATA_DIR, files=[dat_file, hea_file])
            except Exception as e:
                print(f"   Failed to download record {row['ecg_id']}: {e}")

    # 3. Extract beats and compile dataset
    print("\n[INFO] Extracting and segmenting beats from signals...")
    X_list = []
    y_list = []
    folds, patients = [], []
    
    for idx, row in eval_df.iterrows():
        local_path = os.path.join(METADATA_DIR, row['filename_lr'])
        if not os.path.exists(f"{local_path}.dat"):
            continue
            
        record = wfdb.rdrecord(local_path)
        lead_ii = record.p_signal[:, 1]
        
        norm_sig = preprocess_signal(lead_ii, record.fs)
        
        # Locate R-peaks
        height_thresh = max(0.4, 0.5 * np.max(norm_sig))
        r_peaks, _ = find_peaks(norm_sig, distance=150, height=height_thresh)
        if len(r_peaks) == 0:
            r_peaks, _ = find_peaks(norm_sig, distance=150, height=0.25)
            
        for r_peak in r_peaks:
            start = r_peak - 128
            end = r_peak + 128
            if start >= 0 and end <= len(norm_sig):
                beat = norm_sig[start:end]
                if not np.all(np.isfinite(beat)) or np.max(np.abs(beat)) == 0:
                    continue
                beat = beat.astype('float32') / np.max(np.abs(beat))
                X_list.append(beat)
                y_list.append(row['proxy_label'])
                folds.append(row['strat_fold'])
                patients.append(row['patient_id'])
                
    X_all = np.array(X_list)[..., np.newaxis]
    y_all = np.array(y_list)
    print(f"[INFO] Extracted {len(X_all)} total beats.")
    
    # Encode classes
    class_map = {'A': 0, 'L': 1, 'N': 2, 'R': 3, 'V': 4}
    y_encoded = np.array([class_map[lbl] for lbl in y_all])
    
    import tensorflow as tf
    y_categorical = tf.keras.utils.to_categorical(y_encoded, num_classes=5)
    
    train, val, test = ptb_indices(folds, patients)
    X_train, X_val, X_test = X_all[train], X_all[val], X_all[test]
    y_train, y_val, y_test = y_categorical[train], y_categorical[val], y_categorical[test]
    if len(set(y_encoded[train])) != 5:
        raise ValueError('Need training data for all classes')
    from queue_manager import model
    if model is None:
        raise RuntimeError('Missing model')
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=0.0003),
                  loss='categorical_crossentropy', metrics=['accuracy'])

    # Compute class weights for balancing
    from sklearn.utils.class_weight import compute_class_weight
    y_train_indices = np.argmax(y_train, axis=1)
    class_weights = compute_class_weight(
        'balanced',
        classes=np.unique(y_train_indices),
        y=y_train_indices
    )
    class_weight_dict = dict(enumerate(class_weights))
    
    # 5. Run Fine-Tuning
    print("\n[INFO] Fine-tuning the network on PTB-XL beats...")
    model.fit(
        X_train, y_train,
        epochs=25,
        batch_size=32,
        validation_data=(X_val, y_val),
        class_weight=class_weight_dict,
        verbose=1
    )
    
    # Save fine-tuned weights
    model.save(str(run / 'models' / 'experimental.keras'))
    
    # 6. Evaluate on the Test Split
    print("\n[INFO] Evaluating on fold 10 recording-label proxies (prior model exposure unknown)...")
    test_loss, test_acc = model.evaluate(X_test, y_test, verbose=0)
    print(f"[RESULT] Proxy agreement: {test_acc*100:.2f}%")
    
    # Run predictions
    y_pred_probs = model.predict(X_test, verbose=0)
    y_pred = np.argmax(y_pred_probs, axis=1)
    y_true_indices = np.argmax(y_test, axis=1)
    
    classes_labels = ['A', 'L', 'N', 'R', 'V']
    class_names = ['PAC (Atrial)', 'LBBB', 'Normal', 'RBBB', 'PVC (Ventricular)']
    
    cm = confusion_matrix(y_true_indices, y_pred, labels=[0, 1, 2, 3, 4])
    report = classification_report(y_true_indices, y_pred, labels=[0, 1, 2, 3, 4], target_names=class_names, output_dict=True)
    
    # Plot and save confusion matrix
    plt.figure(figsize=(7, 5.5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=classes_labels, yticklabels=classes_labels)
    plt.title(f'PTB-XL proxy matrix (agreement: {test_acc*100:.2f}%)')
    plt.ylabel('Recording proxy')
    plt.xlabel('Predicted Class')
    
    cm_path = os.path.join(OUTPUTS_DIR, 'ptbxl_confusion_matrix.png')
    plt.savefig(cm_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    # Save to plots directory too
    plt.figure(figsize=(7, 5.5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=classes_labels, yticklabels=classes_labels)
    plt.title(f'PTB-XL proxy matrix (agreement: {test_acc*100:.2f}%)')
    plt.ylabel('Recording proxy')
    plt.xlabel('Predicted Class')
    plt.savefig(os.path.join(PLOTS_DIR, 'ptbxl_confusion_matrix.png'), dpi=300, bbox_inches='tight')
    plt.close()
    
    # Format and save metrics to JSON
    metrics = {
        'overallAccuracy': float(test_acc),
        'totalTestRecords': len(y_test),
        'perClassMetrics': {},
        'confusionMatrix': cm.tolist()
    }
    
    for idx, c in enumerate(classes_labels):
        name = class_names[idx]
        metrics['perClassMetrics'][c] = {
            'className': name,
            'precision': float(report[name]['precision']),
            'recall': float(report[name]['recall']),
            'f1Score': float(report[name]['f1-score']),
            'support': int(report[name]['support'])
        }
        
    metrics['limitations'] = 'Recording-level proxies. Prior model exposure unknown.'
    np.savez(run / 'predictions.npz', proxy=y_true_indices, predicted=y_pred, folds=folds)
    metrics_path = os.path.join(OUTPUTS_DIR, 'ptbxl_metrics.json')
    with open(metrics_path, 'w') as f:
        json.dump(metrics, f, indent=4)
        
    print(f"[SUCCESS] Metrics and plots updated at {metrics_path}.")
    print("\n" + "="*80 + "\n")

if __name__ == '__main__':
    run_fine_tuning()
