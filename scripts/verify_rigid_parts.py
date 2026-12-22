from study_rigid_parts import CASES, OUT, ROOT
from app.rigid_parts import *
from PIL import ImageDraw,ImageFont
import shutil,subprocess

DEST = ROOT/'docs/images/rigid-parts'
DEST.mkdir(parents=True,exist_ok=True)
project = OUT/'godot'
project.mkdir(exist_ok=True)
(project/'project.godot').write_text('config_version=5\n[application]\nconfig/name="Rigid parts"\n')
board = Image.new('RGB',(990,1420),'#111827')
draw = ImageDraw.Draw(board)
try:
    font = ImageFont.truetype('arial.ttf',23)
except OSError:
    font = ImageFont.truetype('DejaVuSans.ttf',23)
for i,title in enumerate(['Original','Peças móveis','Movimento']):
    draw.text((165+330*i,28),title,anchor='mm',font=font,fill='white')
expected = {}
for row,(name,path) in enumerate(CASES.items()):
    folder = OUT/name
    result = json.loads((folder/'result.json').read_text())
    assert digest(path)==result['source']
    if name=='lantern':
        assert not result['accepted']
    else:
        assert result['accepted'],name
    if not result['accepted']:
        continue
    assert digest(folder/'parts.glb')==result['sha256']
    shutil.copyfile(folder/'parts.glb',project/(name+'.glb'))
    expected[name] = result['parts']
    mesh = trimesh.load(path,force='mesh',process=False)
    scene = trimesh.load(folder/'parts.glb',force='scene',process=False)
    isolated = scene.copy()
    isolated.delete_geometry(isolated.graph['Body'][1])
    matrix = known_cameras(mesh)['front_left'][1]
    for col,item in enumerate([mesh,assembled(isolated,result['parts'],0),assembled(scene,result['parts'],1)]):
        rr = SurfaceRenderer(item)
        frame = rr.render(matrix,512)
        rr.close()
        image = Image.fromarray(np.uint8(np.clip(frame,0,1)*255)).resize((330,330),Image.Resampling.LANCZOS)
        board.paste(image,(330*col,55+row*340),image)
    title = {'cat':'Gato · 30°','capy':'Capivara · 30°','chest':'Baú · 45°','fisher':'Pescador · 8°'}[name]
    draw.text((495,370+row*340),title,font=font,anchor='mm',fill='#83e2cd')
board.save(DEST/'comparison.jpg',quality=95)
(project/'expected.json').write_text(json.dumps(expected))
shutil.copyfile(ROOT/'scripts/verify_rigid.gd',project/'verify.gd')
exe = shutil.which('godot_console') or shutil.which('godot')
for args in (['--editor','--import','--quit'],['--script','res://verify.gd']):
    proc = subprocess.run([exe,'--headless','--path',str(project),*args],capture_output=True,text=True,timeout=120)
    print(proc.stdout[-300:],proc.stderr[-500:])
    assert proc.returncode==0 and 'ERROR:' not in proc.stderr+proc.stdout
assert len(expected)>0
report = {n:json.loads((OUT/n/'result.json').read_text()) for n in CASES}
report['engine'] = subprocess.check_output([exe,'--version'],text=True).strip()
report['verified_nodes'] = json.loads((project/'passed.json').read_text())
assert len(report['verified_nodes'])==sum(map(len,expected.values()))
(DEST/'results.json').write_text(json.dumps(report,indent=2))
