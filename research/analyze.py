from pathlib import Path
import json, re, sys
import numpy as np
import librosa as lr
import soundfile as sf
from scipy.ndimage import gaussian_filter1d

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/analysis'; OUT.mkdir(exist_ok=True)
audio=next((ROOT/'assets').glob('*.wav'))
sr=22050; hop=256
y,_=lr.load(audio,sr=sr)
print('loaded',len(y)/sr,flush=True)
on=lr.onset.onset_strength(y=y,sr=sr,hop_length=hop)
tempo,beats=lr.beat.beat_track(onset_envelope=on,sr=sr,hop_length=hop,trim=False)
ot=lr.onset.onset_detect(onset_envelope=on,sr=sr,hop_length=hop,units='time',backtrack=False)
S=np.abs(lr.stft(y,n_fft=2048,hop_length=hop))
rms=lr.feature.rms(S=S)[0]
ch=lr.feature.chroma_stft(S=S**2,sr=sr,hop_length=hop)
times=lr.frames_to_time(np.arange(len(rms)),sr=sr,hop_length=hop)
features={'duration':sf.info(audio).duration,'samples':sf.info(audio).frames,'sample_rate':sf.info(audio).samplerate,'hop_seconds':hop/sr,'tempo_estimate':float(tempo[0]),'beats':lr.frames_to_time(beats,sr=sr,hop_length=hop).round(5).tolist(),'onsets':ot.round(5).tolist(),'times':times.round(5).tolist(),'rms':rms.round(6).tolist(),'chroma':ch.round(4).tolist()}
for lo,hi,label in [(40,180,'low'),(180,1000,'mid'),(1000,6000,'high')]:
 f=lr.fft_frequencies(sr=sr,n_fft=2048); v=np.sqrt(np.mean(S[(f>=lo)&(f<hi)]**2,axis=0)); features[label]=v.round(5).tolist()
lyrics=[]
lrc=ROOT/'research/supplied.lrc'
for line in (lrc.read_text().splitlines() if lrc.exists() else []):
 m=re.match(r'\[(\d+):(\d+\.\d+)\](.*)',line)
 if m: lyrics.append({'time':int(m[1])*60+float(m[2]),'text':m[3].strip()})
features['lrc']=lyrics
(OUT/'mix.json').write_text(json.dumps(features,ensure_ascii=False,separators=(',',':')))
np.savez_compressed(OUT/'spectral.npz',chroma=ch,spectrum=S[:,::4],times=times[::4])
print('tempo',tempo,'beats',len(beats),'onsets',len(ot),flush=True)
for a,b in zip([0,3,19,35,52,68,85,100,115,131,148,163,178,194],[3,19,35,52,68,85,100,115,131,148,163,178,194,198]):
 idx=(times>=a)&(times<b); c=ch[:,idx].mean(axis=1); print(a,b,'rms',round(float(rms[idx].mean()),3),'chroma',np.round(c,2),flush=True)
