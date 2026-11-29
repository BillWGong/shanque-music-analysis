"""A local-only exact-frame inspection tool. It never appears in the film."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlparse,parse_qs
from io import BytesIO
import json
from render import frame,FPS,DUR

PAGE='''<!doctype html><meta charset="utf-8"><title>山雀 · 逐帧检查</title>
<style>body{background:#252b26;color:#eee;font:16px system-ui;margin:24px}img{width:95vw;max-width:1440px;display:block}input[type=range]{width:65vw}button,input{font:inherit;margin:8px}small{color:#bbb}</style>
<img id=p><div><button onclick="step(-1)">前一帧</button><button onclick="step(1)">后一帧</button><input id=f type=number min=0 value=0><button onclick="show()">查看帧</button><span id=t></span></div>
<input id=r type=range min=0 value=0><p><small>仅供工程检查。画面中没有这些控件；原录音可用下方播放器试听，定位后会自动选取相应视频帧。</small></p>
<audio id=a controls src="/audio"></audio>
<script>let max=11881;f.max=r.max=max;function show(){let n=Math.max(0,Math.min(max,+f.value));f.value=r.value=n;p.src='/frame?n='+n;t.textContent=(n/60).toFixed(6)+' 秒';}function step(d){f.value=+f.value+d;show()}r.onchange=()=>{f.value=r.value;show()};a.onseeked=()=>{f.value=Math.round(a.currentTime*60);show()};document.onkeydown=e=>{if(e.key==='ArrowRight')step(1);if(e.key==='ArrowLeft')step(-1)};show();</script>'''
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  p=urlparse(self.path)
  if p.path=='/frame':
   n=int(parse_qs(p.query).get('n',[0])[0]);buf=BytesIO();frame(n).save(buf,format='PNG');body=buf.getvalue();typ='image/png'
  elif p.path=='/audio':
   from render import ROOT
   body=(ROOT/'assets/original.wav').read_bytes();typ='audio/wav'
  else:body=PAGE.encode();typ='text/html; charset=utf-8'
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*args):pass
if __name__=='__main__':
 print('逐帧预览：http://127.0.0.1:8765');HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
