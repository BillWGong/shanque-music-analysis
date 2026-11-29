from pathlib import Path
import argparse,hashlib,json,subprocess
import av

ROOT=Path(__file__).resolve().parent
def probe(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
def pcm_hash(p):
 run=subprocess.Popen(['ffmpeg','-v','error','-i',str(p),'-map','0:a:0','-f','s16le','-acodec','pcm_s16le','pipe:1'],stdout=subprocess.PIPE)
 h=hashlib.sha256();size=0
 while True:
  chunk=run.stdout.read(1024*1024)
  if not chunk:break
  h.update(chunk);size+=len(chunk)
 if run.wait():raise RuntimeError('Audio decode failed')
 return {'sha256':h.hexdigest(),'bytes':size,'stereo_samples':size//4}
def verify(pub,master,out):
 d=json.loads((ROOT/'data/audio.json').read_text());result={}
 for label,path in [('publication',pub),('lossless_master',master)]:
  p=probe(path);v=next(s for s in p['streams'] if s['codec_type']=='video');a=next(s for s in p['streams'] if s['codec_type']=='audio')
  assert (v['width'],v['height'])==(1920,1080)
  assert v['r_frame_rate']=='60/1',v['r_frame_rate']
  assert int(v['nb_frames'])==11882
  assert abs(float(v['duration'])-d['duration'])<.000002
  assert abs(float(a['duration'])-d['duration'])<.000002
  assert int(a['sample_rate'])==d['sample_rate'] and a['channels']==2
  with av.open(str(path)) as container:
   vp=[(pkt.pts,pkt.duration,str(pkt.time_base)) for pkt in container.demux(video=0) if pkt.dts is not None]
  result[label]={'video_codec':v['codec_name'],'audio_codec':a['codec_name'],'width':v['width'],'height':v['height'],'nominal_fps':v['r_frame_rate'],'frames':v['nb_frames'],'video_duration':v['duration'],'audio_duration':a['duration'],'format_duration':p['format']['duration'],'first_video_packet':vp[0],'last_video_packet':vp[-1]}
 origin=pcm_hash(ROOT/'assets/original.wav');lossless=pcm_hash(master)
 assert origin==lossless,'Lossless decoded PCM differs from the supplied WAV'
 result['lossless_pcm_match']=True;result['original_decoded_pcm']=origin
 # Decode the entire publication file; catch corruption or truncation, beyond probing metadata.
 subprocess.run(['ffmpeg','-v','error','-i',str(pub),'-f','null','-'],check=True)
 result['full_decode_without_errors']=True
 result['limitations']='AAC is lossy. ALAC PCM is sample-identical. Timebase checks do not certify musical interpretation or separation accuracy.'
 Path(out).write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('publication');ap.add_argument('master');ap.add_argument('out');a=ap.parse_args();verify(a.publication,a.master,a.out)
