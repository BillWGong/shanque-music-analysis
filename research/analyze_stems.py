from pathlib import Path
import json
import numpy as np
import librosa as lr
from scipy.ndimage import gaussian_filter1d

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'research/analysis'
folder=next((ROOT/'research/stems/htdemucs').iterdir())
hop=256; sr=22050
result={'hop_seconds':hop/sr}
for name in ['drums','bass','vocals','other']:
 y,_=lr.load(folder/(name+'.wav'),sr=sr)
 S=np.abs(lr.stft(y,n_fft=2048,hop_length=hop))
 rms=lr.feature.rms(S=S)[0]
 onset=lr.onset.onset_strength(S=lr.amplitude_to_db(S,ref=np.max),sr=sr,hop_length=hop)
 ots=lr.onset.onset_detect(onset_envelope=onset,sr=sr,hop_length=hop,units='time')
 entry={'rms':rms.round(7).tolist(),'onsets':ots.round(5).tolist(),'flux':onset.round(4).tolist()}
 if name=='drums':
  tempo, beats=lr.beat.beat_track(onset_envelope=onset,sr=sr,hop_length=hop,start_bpm=122,trim=False)
  entry['beats']=lr.frames_to_time(beats,sr=sr,hop_length=hop).round(5).tolist(); entry['tempo']=float(tempo[0])
  for a,b in [(0,35),(35,52),(52,85),(85,115),(115,148),(148,178),(178,198)]:
   idx=np.arange(len(rms))*hop/sr; print(name,a,b,float(np.sqrt(np.mean(rms[(idx>=a)&(idx<b)]**2))),flush=True)
 if name in ['vocals','bass']:
  ys=lr.resample(y,orig_sr=sr,target_sr=11025)
  f0,vf,vp=lr.pyin(ys,sr=11025,fmin=65 if name=='vocals' else 35,fmax=700 if name=='vocals' else 330,frame_length=1024,hop_length=128,fill_na=np.nan)
  midi=lr.hz_to_midi(f0); conf=(vp>=.55)&vf
  # Unvoiced/ambiguous estimates are gaps, never invented notes.
  entry['pitch_midi']=[round(float(v),3) if c and np.isfinite(v) else None for v,c in zip(midi,conf)]
  entry['pitch_probability']=vp.round(4).tolist()
 entry['chroma']=lr.feature.chroma_stft(S=S**2,sr=sr,hop_length=hop).round(4).tolist()
 result[name]=entry
 (OUT/'stems.json').write_text(json.dumps(result,separators=(',',':')))
 print('done',name,flush=True)
print('complete',flush=True)
