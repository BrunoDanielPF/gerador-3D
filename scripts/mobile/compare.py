from pathlib import Path
import json, numpy as np
from PIL import Image, ImageDraw, ImageFont
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[2]
base=ROOT/'data/experiments/mobile-study'
dest=ROOT/'docs/images/articulation'
dest.mkdir(exist_ok=True,parents=True)
runs={}
for key,path in [('orbit',base/'frames.json'),('concurrent',base/'frames-fixed.json'),('fixed',base/'isolated/frames-fixed.json')]:
    report=json.loads(path.read_text())
    assert len(report['frames'])==12 and report['width']==720 and report['height']==800
    for row in report['frames']:
        dt=np.array(row['samples'])
        assert len(dt)==60 and dt.min()>0 and row['animated']==(row['kind']!='base')
        row['fps']=round(1000/dt.mean(),2)
        row['p95_ms']=round(float(np.percentile(dt,95)),2)
        path=base/'web'/(row['asset']+'-'+row['kind']+'.glb')
        row['sha256']=sha256(path.read_bytes()).hexdigest()
        row['bytes']=path.stat().st_size
        if row['animated']:
            idx=0 if row['kind']=='motion' else 2
            assert row['sha256']==json.loads((dest/'results.json').read_text())[row['asset']]['levels'][idx]['motion_sha256']
    runs[key]=report
    for kind in ['base','motion','light']:
        rows=[r for r in report['frames'] if r['kind']==kind]
        print(key,kind,'median load / fps / p95',np.median([[r['elapsed'],r['fps'],r['p95_ms']] for r in rows],axis=0).round(2))
(dest/'android.json').write_text(json.dumps(runs,indent=2))
board=Image.new('RGB',(990,1620),'#101929')
draw=ImageDraw.Draw(board)
try:
    font=ImageFont.truetype('arial.ttf',23)
except OSError:
    font=ImageFont.truetype('DejaVuSans.ttf',23)
for i,label in enumerate(['Estático','Animado · LOD 0','Animado · LOD 2']):
    draw.text((165+330*i,30),label,anchor='mm',font=font,fill='white')
for row,(name,title) in enumerate([('chest','Baú'),('fisher','Pescador'),('cat','Gato'),('capy','Capivara')]):
    for col,kind in enumerate(['base','motion','light']):
        frame=Image.open(base/'isolated'/f'{name}-{kind}.png').convert('RGBA')
        assert frame.getbbox()
        frame.thumbnail((318,350),Image.Resampling.LANCZOS)
        board.paste(frame,(7+330*col,45+390*row),frame)
    draw.text((495,410+390*row),title,anchor='mm',font=font,fill='#75e1cd')
board.save(dest/'android.jpg',quality=94)
