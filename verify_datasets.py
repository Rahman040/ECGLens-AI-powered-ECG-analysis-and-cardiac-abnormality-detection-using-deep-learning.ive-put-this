"""Read-only reconstruction of historical selection and partition overlap.
Only extract the four preprocessing function definitions from each trusted source.
Run from the checkout root. No network, model loading, fitting or output writes.
"""
import ast, numpy as np, wfdb, pywt
from scipy.signal import butter, filtfilt, iirnotch
from sklearn.preprocessing import MinMaxScaler
from pathlib import Path
from collections import Counter
tree=ast.parse(Path('main.py').read_text(encoding='utf8'))
for n in tree.body:
 if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='RECORDS': records=ast.literal_eval(n.value)
 if isinstance(n,ast.FunctionDef) and n.name in ('bandpass_filter','notch_filter','wavelet_denoise','preprocess_signal'):exec(compile(ast.Module([n],type_ignores=[]),'main.py','exec'))
x=np.load('outputs/X.npy',mmap_mode='r');y=np.load('outputs/y.npy')
i=0;groups=[]
for r in records:
 a=wfdb.rdann('dataset/'+r,'atr');d=wfdb.rdrecord('dataset/'+r)
 if r=='100':print(Counter(c for j,c in zip(a.sample,a.symbol) if 3600<=j<14400))
 sig=preprocess_signal(d.p_signal[:,0],d.fs)
 pairs=[(j,c) for j,c in zip(a.sample,a.symbol) if c in 'ALNRV' and 128<=j<=len(sig)-128]
 k=i+len(pairs)
 assert np.array_equal(y[i:k],[c for j,c in pairs])
 assert np.allclose(x[i:k],np.array([sig[j-128:j+128] for j,c in pairs]),rtol=0,atol=4e-7)
 groups.extend([r]*len(pairs));i=k
print(i)
assert i==len(x)==len(y)
from sklearn.model_selection import train_test_split
train,temp,_,labels=train_test_split(groups,y,test_size=.30,stratify=y,random_state=42)
val,test=train_test_split(temp,test_size=.5,stratify=labels,random_state=42)
print('MIT shared recordings',len(set(train)&set(test)),len(set(test)))
import pandas as pd, numpy as np,ast,pywt,wfdb
from pathlib import Path
from scipy.signal import resample,butter,filtfilt,iirnotch,find_peaks
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
df=pd.read_csv('ptb_xl_temp/ptbxl_database.csv')
df['scp_dict']=df.scp_codes.apply(ast.literal_eval)
sel=[]
for i,c in enumerate(['NORM','CLBBB','CRBBB','PVC','PAC']):
 sub=df[df.scp_dict.apply(lambda d:d.get(c,0)==100)].head(30).copy()
 sub['label']=[2,1,3,4,0][i];sel.append(sub)
rows=pd.concat(sel)
print(len(rows),rows.ecg_id.nunique(),rows.patient_id.nunique(),rows.strat_fold.value_counts().to_dict())
for n in ast.parse(Path('train_ptb_xl.py').read_text(encoding='utf8')).body:
 if isinstance(n,ast.FunctionDef) and n.name in ('preprocess_signal','bandpass_filter','notch_filter','wavelet_denoise'):
  exec(compile(ast.Module([n],type_ignores=[]),'train_ptb_xl.py','exec'))
windows=[]
for row in rows.itertuples():
 path='ptb_xl_temp/'+row.filename_lr
 if not Path(path+'.dat').exists():continue
 r=wfdb.rdrecord(path);sig=preprocess_signal(r.p_signal[:,1],r.fs)
 peaks=find_peaks(sig,distance=150,height=max(0.4,.5*np.max(sig)))[0]
 if not len(peaks):peaks=find_peaks(sig,distance=150,height=.25)[0]
 windows.extend((row.ecg_id,row.patient_id,row.label) for p in peaks if 128<=p<=len(sig)-128)
w=np.asarray(windows,dtype=int)
a,b=train_test_split(w,test_size=.2,random_state=42,stratify=w[:,2])
print(len(w),len(b),np.bincount(b[:,2]),[(len(set(a[:,j])&set(b[:,j])),len(set(b[:,j]))) for j in (0,1)])