"""Single-film renderer. Audio analysis and editorial decisions live in data/.
All scene functions are pure with respect to frame time; no random motion.
"""
from pathlib import Path
from functools import lru_cache
import argparse, bisect, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parent
DATA=json.loads((ROOT/'data/audio.json').read_text())
STORY=json.loads((ROOT/'data/storyboard.json').read_text())['scenes']
W,H=1920,1080; FPS=60; DUR=DATA['duration']; HOP=DATA['hop']
PAPER=(232,228,215); INK=(39,47,43); GREEN=(91,107,88); RUST=(151,91,65); PALE=(169,174,152)
SONG=os.environ.get('SHANQUE_SERIF','/System/Library/Fonts/Supplemental/Songti.ttc')
SANS=os.environ.get('SHANQUE_SANS','/System/Library/Fonts/STHeiti Light.ttc')

def ease(x):
 x=max(0.,min(1.,float(x)));return x*x*(3-2*x)
def mix(a,b,p):return tuple(round(x*(1-p)+y*p) for x,y in zip(a,b))
def color(c,alpha=1):return mix(PAPER,c,alpha)
@lru_cache(100)
def font(size,serif=False):
 return ImageFont.truetype(SONG if serif else SANS,size,index=3 if serif and 'Songti' in SONG else 0)
@lru_cache(200)
def text_img(text,size,c,serif=False):
 f=font(size,serif);box=f.getbbox(text); im=Image.new('RGBA',(box[2]-box[0]+8,box[3]-box[1]+8));
 ImageDraw.Draw(im).text((4-box[0],4-box[1]),text,font=f,fill=c);return im
def text(im,s,xy,size=38,c=INK,serif=False,alpha=1,anchor='left'):
 a=text_img(s,size,c,serif)
 if alpha<1:
  a=a.copy();a.putalpha(a.getchannel('A').point(lambda v:round(v*alpha)))
 x,y=xy
 if anchor=='center':x-=a.width/2
 im.paste(a,(round(x),round(y)),a)

# Fixed paper grain: a material texture, not a signal or a simulated musical event.
rng=np.random.default_rng(2820)
grain=rng.normal(0,.65,(H,W,1))
BG=Image.fromarray(np.uint8(np.clip(np.array(PAPER)[None,None,:]+grain,0,255)))
COVER_PATH=ROOT/'assets/cover.jpg'
COVER=Image.open(COVER_PATH).convert('RGB').resize((620,620),Image.Resampling.LANCZOS) if COVER_PATH.exists() else None
for n in ['bass','vocals','drums','other']:
 DATA[n]['energy']=np.array(DATA[n]['energy'])
 DATA[n]['onsets']=np.array(DATA[n]['onsets'])
 if 'pitch' in DATA[n]:DATA[n]['pitch']=np.array([np.nan if v is None else v for v in DATA[n]['pitch']])
for n in ['low_hits','high_hits']: DATA[n]=[(a['time'],a['strength']) for a in DATA[n]]
DATA['mix_energy']=np.array(DATA['mix_energy'])

def energy(name,t):
 arr=DATA[name]['energy'] if name!='mix' else DATA['mix_energy'];i=max(0,min(len(arr)-1,t/HOP));j=int(i);p=i-j
 return float(arr[j]*(1-p)+arr[min(j+1,len(arr)-1)]*p)
def stroke(draw,pts,c,width=3):
 if len(pts)>1:draw.line(pts,fill=c,width=width,joint='curve')
def pitch(draw,name,a,b,box,now=None,c=INK,alpha=1,lo=43,hi=72,reference=False):
 """Actual voiced estimates only. No connections over unvoiced/ambiguous gaps."""
 x0,y0,x1,y1=box;p=DATA[name]['pitch'];end=b if now is None else min(b,now)
 if end<=a:return
 ids=np.arange(max(0,round(a/HOP)),min(len(p),round(end/HOP)),2);pts=[];last=None
 for i in ids:
  v=p[i];tm=i*HOP
  if not np.isfinite(v) or (last is not None and abs(v-last)>3.5):
   stroke(draw,pts,color(c,alpha),3 if reference else 5);pts=[]
  if np.isfinite(v):pts.append((x0+(tm-a)/(b-a)*(x1-x0),y1-(v-lo)/(hi-lo)*(y1-y0)))
  last=v if np.isfinite(v) else None
 stroke(draw,pts,color(c,alpha),3 if reference else 5)
 if now is not None and a<now<b:
  i=min(len(p)-1,max(0,round(now/HOP)));v=p[i]
  if np.isfinite(v):
   x=x0+(now-a)/(b-a)*(x1-x0);y=y1-(v-lo)/(hi-lo)*(y1-y0);draw.ellipse((x-6,y-6,x+6,y+6),fill=color(c,alpha))
def onset_marks(draw,name,a,b,base,x0=160,x1=1760,now=None,c=GREEN,height=45,alpha=1):
 ots=DATA[name]['onsets'];i=bisect.bisect_left(ots,a);j=bisect.bisect_right(ots,min(b,now) if now is not None else b)
 for ot in ots[i:j]:
  x=x0+(ot-a)/(b-a)*(x1-x0);val=energy(name,ot)
  size=height*(.35+min(1,val/.08)*.65);age=(now-ot) if now is not None else 2
  k=alpha*(.48+.52*math.exp(-max(0,age)*4))
  draw.line((x,base-size,x,base),fill=color(c,k),width=3)
def ribbon(draw,name,t,base,amp=100,span=12,c=GREEN,alpha=1,x0=140,x1=1780,offset=0):
 """A loudness imprint with horizontal time; not represented as pitch notation."""
 a=t-span;b=t;points=[]
 for tm in np.linspace(a,b,230):
  val=energy(name,max(0,tm));norm=min(1.3,val/.1)
  points.append((x0+(tm-a)/span*(x1-x0),base-amp*norm))
 poly=[(x0,base)]+points+[(x1,base)]
 draw.polygon(poly,fill=color(c,.13*alpha))
 for k in range(5):
  pts=[(x,base+(y-base)*(1-k*.14)+offset) for x,y in points]
  stroke(draw,pts,color(c,alpha*(.62-k*.08)),2)
def hit_map(draw,t,a,b,ylo=675,yhi=440,alpha=1,grid=False):
 x0,x1=150,1770
 if grid:
  pulse=DATA['pulse'];period=pulse['period'];anchor=pulse['anchor']
  k=math.floor((a-anchor)/period)
  while anchor+k*period<=b:
   tm=anchor+k*period;x=x0+(tm-a)/(b-a)*(x1-x0)
   if x>=x0:
    draw.ellipse((x-3,553,x+3,559),fill=color(INK,.28*alpha))
   k+=1
 for n,y,c in [('low_hits',ylo,INK),('high_hits',yhi,GREEN)]:
  for tm,s in DATA[n]:
   if a<=tm<=min(t,b):
    x=x0+(tm-a)/(b-a)*(x1-x0);r=4+min(1,s/.1)*13;age=max(0,t-tm)
    strength=alpha*(.32+.68*math.exp(-age*1.4))
    draw.ellipse((x-r,y-r*.6,x+r,y+r*.6),fill=color(c,strength))
    if age<.25:draw.line((x,y-20,x,y+20),fill=color(c,strength),width=2)

def opening(im,d,t):
 p=1
 if COVER is not None:im.paste(COVER,(1110,220))
 text(im,'山雀',(195,345),170,INK,True,alpha=p)
 text(im,'万能青年旅店',(207,573),43,INK,alpha=p)
 text(im,'《冀西南林路行》',(203,655),32,GREEN,alpha=p)

def melody(im,d,t,kind):
 span=10;a=max(3.15,t-span);b=a+span
 pitch(d,'vocals',a,b,(160,280,1760,640),now=t,lo=44,hi=66)
 onset_marks(d,'other',a,b,790,now=t,height=62,c=GREEN)
 text(im,'歌声',(160,251),27,GREEN)
 text(im,'拨弦的起音',(160,824),27,GREEN)
 if kind=='rhythm':
  # Briefly show how voice gaps and accompaniment attacks share the same time.
  ribbon(d,'vocals',t,680,amp=45,span=span,c=INK,alpha=.4,x0=160,x1=1760)

def roots(im,d,t):
 grow=ease((t-35.4)/2.2)
 ribbon(d,'other',t,505,amp=92,span=11,c=GREEN)
 pitch(d,'bass',t-11,t,(155,625,1770,819),lo=31,hi=55,c=INK,alpha=grow)
 ribbon(d,'bass',t,839,amp=90,span=11,c=INK,alpha=.52*grow,x0=155,x1=1770)
 onset_marks(d,'other',t-11,t,552,now=t,c=GREEN,alpha=.5,height=30)
 text(im,'延音与起音',(155,300),27,GREEN)
 text(im,'低音',(155,864),27,INK,alpha=grow)

def compare(im,d,t,register=False):
 if register:
  a,b=5.85,10.10;c,e=117.7,122.1
  box=(300,330,1710,810);lo,hi=46,73
  pitch(d,'vocals',a,b,box,c=GREEN,alpha=.5,lo=lo,hi=hi,reference=True)
  pitch(d,'vocals',c,e,box,now=t,c=INK,lo=lo,hi=hi)
  text(im,'最初的句尾',(155,807),28,GREEN)
  text(im,'此刻的句尾',(155,345),28,INK)
  # A vertical double arrow is a relational annotation, not a pitch estimate.
  if t>122:
   alpha=ease((t-122)/.6);x=1750;y0=425;y1=690
   d.line((x,y0,x,y1),fill=color(GREEN,.6*alpha),width=2)
   d.line((x-6,y0+10,x,y0,x+6,y0+10),fill=color(GREEN,.6*alpha),width=2)
   d.line((x-6,y1-10,x,y1,x+6,y1-10),fill=color(GREEN,.6*alpha),width=2)
 else:
  a,b=3.25,10.30;c,e=52.38,59.43
  if t>=60.1:a,b=10.95,18.5;c,e=60.1,67.65
  pitch(d,'vocals',a,b,(370,300,1740,500),c=GREEN,alpha=.55,lo=44,hi=65,reference=True)
  pitch(d,'vocals',c,e,(370,590,1740,790),now=t,c=INK,lo=44,hi=65)
  text(im,'第一段',(155,383),32,GREEN,True)
  text(im,'第二段',(155,673),32,INK,True)

def duet(im,d,t):
 a=t-10;b=t
 pitch(d,'vocals',a,b,(190,305,1750,570),lo=43,hi=65,c=INK)
 pitch(d,'bass',a,b,(190,635,1750,812),lo=31,hi=55,c=GREEN)
 text(im,'歌声',(155,288),27,INK)
 text(im,'低音',(155,853),27,GREEN)

def space(im,d,t):
 ribbon(d,'other',t,610,amp=210,span=15,c=GREEN,x0=180,x1=1750)
 ribbon(d,'bass',t,810,amp=90,span=15,c=INK,alpha=.8,x0=180,x1=1750)
 onset_marks(d,'other',t-15,t,660,now=t,c=INK,height=44,alpha=.65,x0=180,x1=1750)
 text(im,'延续',(180,330),28,GREEN)
 text(im,'起音',(180,700),28,INK)

def hits(im,d,t,interlock=False):
 if interlock:
  # A cyclic view of measured hit phases; four equal pulses, no asserted downbeat.
  pulse=DATA['pulse'];period=pulse['period'];cycle=period*4;anchor=pulse['anchor'];cx,cy=1175,630
  for n,r,c,label in [('low_hits',205,INK,'低处的击打'),('high_hits',310,GREEN,'高处的击打')]:
   d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=color(c,.22),width=2)
   for tm,s in DATA[n]:
    if t-7.8<=tm<=t:
     angle=2*math.pi*((tm-anchor)%cycle)/cycle-math.pi/2
     x=cx+r*math.cos(angle);y=cy+r*math.sin(angle);age=t-tm
     rr=3+min(1,s/.1)*14;opacity=.12+.88*math.exp(-age*.65)
     d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=color(c,opacity))
  for i in range(4):
   angle=i*math.pi/2-math.pi/2;r=126;x=cx+r*math.cos(angle);y=cy+r*math.sin(angle)
   phase=((t-anchor)/period)%4;delta=min(abs(phase-i),4-abs(phase-i));rr=5+8*max(0,1-delta*4)
   d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=color(INK,.35+.65*max(0,1-delta*4)))
  text(im,'等时脉搏',(cx,cy-14),25,INK,anchor='center')
  text(im,'高处的击打',(155,413),31,GREEN)
  text(im,'低处的击打',(155,548),31,INK)
  d.line((155,477,730,477),fill=color(GREEN,.45),width=2)
  d.line((155,612,892,612),fill=color(INK,.45),width=2)
  return
 span=8;a=t-span;b=t
 hit_map(d,t,a,b,grid=interlock)
 text(im,'高处的击打',(153,330),29,GREEN)
 text(im,'低处的击打',(153,765),29,INK)
 if not interlock:
  ribbon(d,'bass',t,890,amp=55,span=span,c=INK,alpha=.6)
 else:text(im,'等时脉搏',(153,560),25,PALE)

def ensemble(im,d,t,last=False):
 a=t-13;b=t
 ribbon(d,'vocals',t,465,amp=105,span=13,c=INK,alpha=.85)
 ribbon(d,'other',t,620,amp=112,span=13,c=GREEN)
 ribbon(d,'bass',t,802,amp=118,span=13,c=INK)
 onset_marks(d,'drums',a,b,875,now=t,c=RUST,height=56,alpha=.8,x0=140,x1=1780)
 text(im,'持续的声音',(140,310),27,INK)
 text(im,'低音',(140,712),27,GREEN)
 text(im,'击打',(140,910),27,RUST)

def sustain(im,d,t):
 ribbon(d,'vocals',t,520,amp=170,span=15,c=INK,alpha=.9)
 ribbon(d,'other',t,650,amp=115,span=15,c=GREEN)
 hit_map(d,t,t-15,t,ylo=811,yhi=722,alpha=.7)
 text(im,'持续的声音',(150,307),29,INK)
 text(im,'击打',(150,875),29,GREEN)

def ending(im,d,t):
 p=1-ease((t-194.7)/(DUR-194.7));
 ribbon(d,'other',t,590,amp=90*p,span=10,c=GREEN,alpha=p)
 ribbon(d,'bass',t,690,amp=80*p,span=10,c=INK,alpha=p)
 hit_map(d,t,t-10,t,ylo=760,yhi=600,alpha=p*.6)

def draw_scene(s,t):
 im=BG.copy();d=ImageDraw.Draw(im);k=s['kind']
 if k=='opening':opening(im,d,t)
 elif k in ['melody','rhythm']:melody(im,d,t,k)
 elif k=='roots':roots(im,d,t)
 elif k=='compare':compare(im,d,t)
 elif k=='register':compare(im,d,t,True)
 elif k=='duet':duet(im,d,t)
 elif k=='space':space(im,d,t)
 elif k=='hits':hits(im,d,t)
 elif k=='interlock':hits(im,d,t,True)
 elif k in ['ensemble','last']:ensemble(im,d,t,k=='last')
 elif k=='sustain':sustain(im,d,t)
 elif k=='ending':ending(im,d,t)
 if 'caption' in s:
  a=s['caption_start'];b=s['caption_end'];alpha=ease((t-a)/.7)*(1-ease((t-b+.65)/.65))
  if alpha>0:
   for i,line in enumerate(s['caption']):text(im,line,(155,116+i*65),39,INK,True,alpha)
 return im

def frame(number):
 t=min(max(number/FPS,0),DUR);i=max(0,bisect.bisect_right([s['start'] for s in STORY],t)-1)
 current=draw_scene(STORY[i],t)
 # Shared paper, uninterrupted sound, soft overlap of the musical figures.
 if i>0 and t<STORY[i]['start']+.72:
  prev=draw_scene(STORY[i-1],t);current=Image.blend(prev,current,ease((t-STORY[i]['start'])/.72))
 # Two passages turn from paper into a dark two-ink print as the ensemble grows.
 dark=ease((t-99.3)/2)*(1-ease((t-113.0)/2))
 dark=max(dark,ease((t-132)/3)*(1-ease((t-177.5)/2)))
 if dark>0:
  lut=[max(0,min(255,round((228-v)/183*255))) for v in range(256)]
  inverse=ImageOps.colorize(current.convert('L').point(lut),black=(43,56,47),white=(232,227,208))
  current=Image.blend(current,inverse,dark)
 return current

def render(start,end,out,encoder='libx264'):
 begin=round(start*FPS);finish=min(math.ceil(DUR*FPS),round(end*FPS));out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
 cmd=['ffmpeg','-y','-v','warning','-f','rawvideo','-pixel_format','rgb24','-video_size','1920x1080','-framerate','60','-i','pipe:0','-an','-c:v',encoder]
 if encoder=='libx264':cmd+=['-preset','fast','-crf','18','-threads','4','-bf','0']
 else:cmd+=['-b:v','14000k','-allow_sw','1','-bf','0']
 cmd+=['-vf','scale=out_color_matrix=bt709:out_range=tv','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g','120','-video_track_timescale','48000','-movflags','+faststart',str(out)]
 process=subprocess.Popen(cmd,stdin=subprocess.PIPE);tic=time.time()
 try:
  for n in range(begin,finish):
   process.stdin.write(frame(n).tobytes())
   if (n-begin)%600==0: print(f'{n-begin}/{finish-begin} frames; {time.time()-tic:.1f}s',flush=True)
 finally:process.stdin.close()
 if process.wait():raise RuntimeError('FFmpeg render failed')

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--frame',type=int);ap.add_argument('--time',type=float);ap.add_argument('--start',type=float,default=0);ap.add_argument('--end',type=float,default=DUR);ap.add_argument('--out',default=str(ROOT.parent/'山雀_画面.mp4'));ap.add_argument('--encoder',default='libx264');args=ap.parse_args()
 if args.frame is not None or args.time is not None:
  n=args.frame if args.frame is not None else round(args.time*FPS);out=Path(args.out);out.parent.mkdir(exist_ok=True,parents=True);frame(n).save(out);print(out)
 else:render(args.start,args.end,args.out,args.encoder)
if __name__=='__main__':main()
