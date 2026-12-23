"""Local-only WebView harness for the isolated emulator."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import json,shutil,re

root=Path(__file__).resolve().parents[2]
base=root/'data/experiments/mobile-study'
import sys
run=base/(sys.argv[1] if len(sys.argv)>1 else 'fixed')
if run.parent.resolve()!=base.resolve() or run.name in ('','.','..'):
    raise ValueError('Expected a run name')
run.mkdir(exist_ok=False)
detail='--detail' in sys.argv
site=base/('detail-web' if detail else 'web')
site.mkdir(exist_ok=True)
for src in (root/'web/viewer.js',root/'web/framing.js',Path(__file__).with_name('index.html')):
    shutil.copyfile(src,site/src.name)
for sub in ['build','examples/jsm']:
    shutil.copytree(root/'node_modules/three'/sub,site/'three'/sub,dirs_exist_ok=True)
for name in ['fisher','cat','capy','chest']:
    data=root/'data/experiments'
    if detail:
        for kind,path in [('base',data/'paired-levels-v1'/name/'preserve/model-lod2.glb'),
                          ('detail',data/'paint-detail-v1'/name/'2/model.glb'),
                          ('motion',data/'proxies-v1'/f'{name}2.glb')]:
            shutil.copyfile(path,site/f'{name}-{kind}.glb')
        continue
    shutil.copyfile(data/'paired-levels-v1'/name/'preserve/model.glb',site/(name+'-base.glb'))
    for level,kind in [(0,'motion'),(2,'light')]:
        shutil.copyfile(data/'articulation-v1/godot'/f'{name}{level}.glb',site/f'{name}-{kind}.glb')


if detail:
    index=site/'index.html'
    index.write_text(index.read_text(encoding='utf8').replace("['light','motion','base']","['base','detail','motion']").replace("kind!=='base'","kind==='motion'"),encoding='utf8')


class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(site),**kwargs)

    def do_POST(self):
        length=int(self.headers.get('Content-Length','0'))
        if re.fullmatch('/capture/(fisher|cat|capy|chest)-(base|motion|light|detail)',self.path) and 0<length<4000000 and self.headers.get('Origin')=='http://127.0.0.1:18739':
            image=self.rfile.read(length)
            if not image.startswith(b'\x89PNG'):
                return self.send_error(400)
            (run/(self.path.split('/')[-1]+'.png')).write_bytes(image)
            self.send_response(204)
            self.end_headers()
            return
        if self.path!='/results' or self.headers.get('Origin')!='http://127.0.0.1:18739' or not 0<length<100000:
            return self.send_error(400)
        report=json.loads(self.rfile.read(length))
        if len(report['frames'])!=12:
            return self.send_error(400)
        (run/'frames-fixed.json').write_text(json.dumps(report,indent=2))
        self.send_response(204)
        self.end_headers()


server=ThreadingHTTPServer(('127.0.0.1',18739),Handler)
server.timeout=2
import time
end=time.monotonic()+600
while time.monotonic()<end and not (run/'frames-fixed.json').exists():
    server.handle_request()
