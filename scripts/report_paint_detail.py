"""Build comparisons from actual product renders and verify paired reports."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,numpy as np,zipfile,shutil,hashlib
ROOT=Path(__file__).resolve().parents[1]
run=ROOT/'data/experiments/paint-detail-v1'
mobile=ROOT/'data/experiments/mobile-study/detail-v1'
dest=ROOT/'docs/images/paint-detail'
dest.mkdir(exist_ok=True,parents=True)
data={}
for level in (1,2):
    reports={p.parent.parent.name:json.loads(p.read_text()) for p in run.glob(f'*/{level}/report.json')}
    scores=np.array([v for m in reports.values() for v in m['scores'].values()])
    assert scores.shape==(40,2,2)
    mean=scores.mean(0)
    data[level]=dict(reports=reports,better=(scores[:,1]<scores[:,0]).sum(0).tolist(),
        gain=(1-mean[1]/mean[0]).tolist(),bytes=np.mean([r['bytes'] for r in reports.values()],0).tolist())
data['production']={}
for n in ['cat','capy','chest','fisher']:
    data['production'][n]={}
    for variant in ('control','single-v2'):
        path=run/'production'/n/variant
        record=json.loads((path/'result.json').read_text())
        assert record['applied']==(variant=='single-v2' and n in ('cat','capy'))
        for index,item in enumerate(record['levels']):
            f=path/('model.glb' if index==0 else f'model-lod{index}.glb')
            assert hashlib.sha256(f.read_bytes()).hexdigest()==item['sha']
        data['production'][n][variant]=record
game=run/'game-v2'
data['godot']=json.loads((game/'checked.json').read_text())
assert len(data['godot'])==12 and sum(map(len,data['godot'].values()))==66
assert 'ERROR:' not in (game/'check.log').read_text(encoding='utf8')
with zipfile.ZipFile(run/'Godot-Detail.zip','w',zipfile.ZIP_DEFLATED) as out:
    for f in game.iterdir():
        if f.suffix in ('.glb','.tscn','.gd','.godot','.json') and f.is_file():
            out.write(f,f.name)
with zipfile.ZipFile(run/'Godot-Detail.zip') as z:
    assert z.testzip() is None
    assert len([n for n in z.namelist() if n.endswith('.glb')])==12
data['mobile']=json.loads((mobile/'frames-fixed.json').read_text())
for r in data['mobile']['frames']:
    assert len(r['samples'])==60
    r['fps']=round(1000/np.mean(r['samples']),2)
    print(r['asset'],r['kind'],round(r['elapsed']),r['fps'])
(dest/'results.json').write_text(json.dumps(data,indent=2,allow_nan=False))
try:
    font=ImageFont.truetype('arial.ttf',26)
except OSError:
    font=ImageFont.truetype('DejaVuSans.ttf',26)

def render_grid(rows,headers,filename):
    w,h=312,226
    img=Image.new('RGB',(w*len(headers),60+len(rows)*(h+60)),'#101926')
    draw=ImageDraw.Draw(img)
    for i,title in enumerate(headers):
        draw.text((w*i+w//2,29),title,fill='white',font=font,anchor='mm')
    for j,(label,files,box) in enumerate(rows):
        for i,path in enumerate(files):
            tile=Image.open(path).convert('RGBA').crop(box).resize((w-4,h),Image.Resampling.LANCZOS)
            img.paste(tile,(i*w+2,58+j*(h+60)),tile)
        draw.text((img.width//2,85+h+j*(h+60)),label,font=font,anchor='mm',fill='#8be2d0')
    img.save(dest/filename,quality=96)

rows=[]
for name,title in [('capy','Capivara'),('cat','Gato')]:
    for role,side in [('front_left','3/4 esquerda'),('front_right','3/4 direita'),('front','frente')]:
        rows.append((title+' · '+side,[run/'production'/name/v/(role+'.png') for v in ('control','single-v2')],(158,95,354,239)))
render_grid(rows,['Antes','Projeção única'],'faces.jpg')
rows=[]
for name,title,box in [('fisher','Pescador',(150,69,356,221)),('cat','Gato',(155,86,367,242)),('capy','Capivara',(155,86,367,242)),('chest','Baú',(94,137,424,380)),('lantern','Lanterna',(91,123,421,366))]:
    rows.append((title,[run/name/'2'/('front_left-'+k+'.png') for k in ('master','old','new')],box))
render_grid(rows,['Mestre','256 px','1.024 px'],'detail.jpg')
data['skin']={}
for version in ('game','game-v2'):
    path=run/version/'stretch.json'
    if path.exists():
        data['skin'][version]=json.loads(path.read_text())
data['mobile_note']='Emulated Android 15 WebView, 720x800. Motion uses the first biped weight candidate. Base and detail compare 256 and 1024 px on paired static LOD 2.'
(dest/'results.json').write_text(json.dumps(data,indent=2,allow_nan=False))
board=Image.new('RGB',(960,1290),'#142030')
draw=ImageDraw.Draw(board)
for i,(name,title) in enumerate([('capy','Capivara'),('cat','Gato'),('chest','Baú'),('fisher','Pescador')]):
    for step in range(3):
        img=Image.open(game/f'{name}{step}.png').resize((308,308),Image.Resampling.LANCZOS)
        board.paste(img,(320*step+6,320*i))
    draw.text((480,301+320*i),title,fill='#81e6d9',font=font,anchor='mm')
board.save(dest/'godot.jpg',quality=96)
