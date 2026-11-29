from pathlib import Path
import json
import numpy as np
import soundfile as sf
from scipy.signal import butter,sosfiltfilt,find_peaks
from scipy.ndimage import gaussian_filter1d

R=Path(__file__).resolve().parent
P=R.parent; (P/'data').mkdir(exist_ok=True)
m=json.loads((R/'analysis/mix.json').read_text()); s=json.loads((R/'analysis/stems.json').read_text())
if 'other' not in s: raise RuntimeError('Wait for stem analysis to finish')
h=s['hop_seconds']; times=np.arange(len(m['rms']))*h
data={'duration':m['duration'],'samples':m['samples'],'sample_rate':m['sample_rate'],'fps':60,'hop':h}
for name in ['drums','bass','vocals','other']:
 a=s[name]
 env=gaussian_filter1d(np.array(a['rms']),3)
 data[name]={'energy':np.round(env,6).tolist(),'onsets':a['onsets']}
 if 'pitch_midi' in a:
  p=np.array([np.nan if v is None else v for v in a['pitch_midi']]); prob=np.array(a['pitch_probability'])
  if name=='bass': p[(p>56)|(p<28)|(prob<.8)]=np.nan
  else: p[(p>80)|(p<45)|(prob<.65)]=np.nan
  # Discard isolated detections shorter than 70 ms. Keep gaps in the artwork.
  good=np.isfinite(p); edges=np.diff(np.r_[False,good,False].astype(int));
  for a0,b0 in zip(np.where(edges==1)[0],np.where(edges==-1)[0]):
   if b0-a0<6:p[a0:b0]=np.nan
  data[name]['pitch']=[round(float(v),3) if np.isfinite(v) else None for v in p]
  data[name]['pitch_confidence']=a['pitch_probability']
data['mix_energy']=np.round(gaussian_filter1d(np.array(m['rms']),4),6).tolist()
folder=next((R/'stems/htdemucs').iterdir())
dr,sr=sf.read(folder/'drums.wav');dr=dr.mean(axis=1)
for label,lo,hi in [('low_hits',35,160),('high_hits',700,6500)]:
 filt=sosfiltfilt(butter(3,[lo,hi],btype='bandpass',fs=sr,output='sos'),dr)
 w=round(sr*.002); energy=np.sqrt(np.mean(filt[:len(filt)//w*w].reshape(-1,w)**2,axis=1)); energy=gaussian_filter1d(energy,1)
 flux=np.maximum(0,energy-np.roll(energy,5)); peaks,_=find_peaks(flux,prominence=np.percentile(flux,95)*.35,distance=40)
 peaks=peaks[(peaks*w/sr>98)&(flux[peaks]>.006)]
 data[label]=[{'time':round(float((i-3)*w/sr),5),'strength':round(float(flux[i]),5)} for i in peaks]
# A local pulse fitted to the stable final ensemble, used only in the late rhythm scene.
b=np.array(m['beats']); b=b[(b>150)&(b<190)]; fit=np.polyfit(np.arange(len(b)),b,1)
data['pulse']={'period':float(fit[0]),'anchor':float(fit[1]),'bpm':float(60/fit[0]),'valid_from':148,'valid_to':194,'median_residual_ms':float(np.median(np.abs(b-np.polyval(fit,np.arange(len(b)))))*1000)}
# Coarse envelope strips are loudness/continuity drawings, never claimed as transcribed notes.
data['continuity']={}
for name in ['other','bass','drums','vocals']:
 env=np.array(data[name]['energy']); step=4
 data['continuity'][name]=np.round(env[::step],6).tolist()
data['continuity_hop']=h*4
(P/'data/audio.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
stats={}
for a,b in [(0,3.2),(3.2,35.4),(35.4,52.4),(52.4,84.2),(84.2,99.3),(99.3,115),(115,147.5),(147.5,178.4),(178.4,194.7),(194.7,m['duration'])]:
 idx=(times>=a)&(times<b); stats[f'{a}-{b}']={'mix_rms':float(np.sqrt(np.mean(np.array(m['rms'])[idx]**2))),**{n:float(np.sqrt(np.mean(np.array(s[n]['rms'])[idx]**2))) for n in ['vocals','bass','drums','other']}}
(R/'analysis/summary.json').write_text(json.dumps({'sections':stats,'pulse':data['pulse']},indent=2))
print(json.dumps({'pulse':data['pulse'],'hits':[len(data['low_hits']),len(data['high_hits'])]},indent=2))
# Compare voiced pitch distributions in the opening lines, without forcing time alignment.
v=np.array([np.nan if v is None else v for v in data['vocals']['pitch']])
for a,b in [(3.25,10.7),(52.38,59.89),(115.06,122.9),(178.45,185)]:
 q=v[int(a/h):int(b/h)]; vals=q[np.isfinite(q)]; print('phrase',a,b,'coverage',round(len(vals)/len(q),2),'range',np.percentile(vals,[5,50,95]) if len(vals) else [])
