"""Mux the supplied recording unchanged in time, and trim only the last video
packet's presentation duration to the exact source sample endpoint."""
from pathlib import Path
from fractions import Fraction
import argparse,json,subprocess
import av

ROOT=Path(__file__).resolve().parent
def finish(video,output,codec):
 data=json.loads((ROOT/'data/audio.json').read_text());duration=Fraction(data['samples'],data['sample_rate'])
 output=Path(output);temp=output.with_name(output.stem+'.mux.mp4')
 cmd=['ffmpeg','-y','-v','warning','-i',str(video),'-i',str(ROOT/'assets/original.wav'),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a',codec]
 if codec=='aac':cmd+=['-b:a','320k']
 cmd+=['-map_metadata','-1','-t',str(float(duration)),'-video_track_timescale','48000','-movie_timescale','48000','-movflags','+faststart',str(temp)]
 subprocess.run(cmd,check=True)
 with av.open(str(temp)) as src, av.open(str(output),'w',options={'movflags':'+faststart','video_track_timescale':'48000','movie_timescale':'48000'}) as dst:
  mapping={st.index:dst.add_stream_from_template(st) for st in src.streams}
  for packet in src.demux():
   if packet.dts is None:continue
   old=packet.stream
   if old.type=='video':
    endpoint=round(duration/packet.time_base)
    if packet.pts>=endpoint:continue
    if packet.pts+packet.duration>endpoint:packet.duration=endpoint-packet.pts
   packet.stream=mapping[old.index];dst.mux(packet)
 temp.unlink()
 print(output)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('video');ap.add_argument('output');ap.add_argument('--audio',choices=['aac','alac'],default='aac');args=ap.parse_args();finish(args.video,args.output,args.audio)
