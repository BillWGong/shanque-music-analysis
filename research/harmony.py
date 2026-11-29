from pathlib import Path
import librosa as lr,numpy as np,json
R=Path(__file__).resolve().parents[1]
y,sr=lr.load(next((R/'assets').glob('*.wav')),sr=22050)
h=lr.effects.harmonic(y)
C=lr.feature.chroma_cqt(y=h,sr=sr,hop_length=512)
times=lr.frames_to_time(np.arange(C.shape[1]),sr=sr,hop_length=512)
names=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
templates=[]; labels=[]
for root in range(12):
 for typ,notes in [('maj',[0,4,7]),('min',[0,3,7]),('maj7',[0,4,7,11])]:
  v=np.zeros(12); v[(np.array(notes)+root)%12]=1; v/=np.linalg.norm(v); templates.append(v); labels.append(names[root]+typ)
T=np.array(templates)
rows=[]
for a in np.arange(3.23,194,1.9672):
 c=C[:,(times>=a+.15)&(times<a+1.75)].mean(axis=1); scores=T@c/np.linalg.norm(c); ii=np.argsort(scores)[-3:][::-1]
 rows.append({'start':round(float(a),3),'candidates':[(labels[i],round(float(scores[i]),3)) for i in ii], 'chroma':c.round(3).tolist()})
json.dump({'hop_seconds':512/sr,'chroma':C.round(4).tolist(),'chords_unverified':rows},open(R/'research/analysis/harmony.json','w'),ensure_ascii=False)
for row in rows[:25]: print(row['start'],row['candidates'])
print('mean chroma',dict(zip(names,np.round(C.mean(axis=1),3))))
