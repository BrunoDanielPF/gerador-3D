from study_region_shape import ROOT, RUN, CASES, trimesh, json
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from PIL import Image, ImageDraw, ImageFont
import zipfile,sys
out=ROOT/'docs/images/regional'
if '--muzzle' in sys.argv:
    RUN=RUN.parent/('face-parts-v1' if '--parts' in sys.argv else 'muzzle-v1')
    out=ROOT/('docs/images/face-parts' if '--parts' in sys.argv else 'docs/images/muzzle')
if '--portrait' in sys.argv:
    RUN=RUN.parent/'visibility-v1'
    out=ROOT/'docs/images/visibility'
if '--zones' in sys.argv:
    RUN=RUN.parent/'head-zones-v1'
    out=ROOT/'docs/images/head-zones'
if '--materials' in sys.argv:
    RUN=RUN.parent/'materials-v1'
    out=ROOT/'docs/images/materials'
if '--surface' in sys.argv:
    RUN=RUN.parent/'surface-v1'
    out=ROOT/'docs/images/surface'
if '--audit' in sys.argv:
    RUN=RUN.parent/'audit-v1'
    out=ROOT/'docs/images/audit'
if '--regional' in sys.argv:
    RUN=RUN.parent/'projection-v1'
    out=ROOT/'docs/images/projection'
if '--adaptive' in sys.argv:
    RUN=RUN.parent/'projection-v2'
    out=ROOT/'docs/images/adaptive'
out.mkdir(exist_ok=True,parents=True)
game=RUN/'game'
expected=json.loads((game/'expected.json').read_text())
checked=json.loads((game/'checked.json').read_text())
assert len(checked)==12 and checked.keys()==expected.keys()
for key,names in checked.items():
    assert set(names)==set(expected[key]['shapes'])
with zipfile.ZipFile(RUN/'Godot-Regional.zip','w',zipfile.ZIP_DEFLATED) as z:
    for pattern in ['*.glb','*.tscn','motion_body.gd','project.godot']:
        for p in game.glob(pattern):
            z.write(p,p.name)
with zipfile.ZipFile(RUN/'Godot-Regional.zip') as z:
    assert len(z.namelist())==26 and z.testzip() is None


def board(rows,path,size):
    w,h=size
    canvas=Image.new('RGB',(2*w,len(rows)*(h+48)),'#142030')
    draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('arialbd.ttf',23)
    for j,row in enumerate(rows):
        for i,(label,im) in enumerate(row):
            x,y=i*w,j*(h+48)
            tile=im.convert('RGBA').resize((w,h),Image.Resampling.LANCZOS)
            canvas.paste(tile,(x,y+48),tile)
            draw.text((x+w//2,y+26),label,font=font,fill='white',anchor='mm')
    canvas.save(out/path,quality=96)


board([[(n,Image.open(game/(k+'.png'))) for n,k in pair] for pair in
       [[('Pescador','fisher1'),('Baú','chest1')],[('Gato','cat0'),('Capivara','capy0')]]],
      'godot.jpg',(460,460))
if '--muzzle' in sys.argv:
    sys.exit(0)
prior=RUN.parent/'paint-detail-v1/production/cat/single-v2'
board([[('Rodas • '+label,Image.open(d/(r+'.png')).crop((90,335,422,451)))
        for label,d in [('antes',prior),('atual',RUN/'cat/product')]] for r in ('left','right')],
      'rodas.jpg',(498,174))
paths=[ROOT/'data/models'/CASES['capy']/'model-high.glb',RUN/'capy/regional.glb']
rows=[[],[],[]]
for path,label in zip(paths,['Original','Ajustado']):
    mesh=trimesh.load(path,force='mesh',process=False)
    cam=known_cameras(mesh)
    rr=SurfaceRenderer(mesh,clay=True)
    try:
        for row,role,n in zip(rows,['front','left','front_left'],['Frente','Perfil','Diagonal']):
            im=rgba_image(rr.render(cam[role][1],1024))
            row.append((n+' • '+label,im.crop((234,118,790,460))))
    finally:
        rr.close()
board(rows,'forma.jpg',(430,265))
