"""Controlled ROI experiment and exported-LOD audit on existing references."""
import argparse,json,sys
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.parts import select_head
from app.character_selection import select_upper_character_heads
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser();parser.add_argument('--job',default='6e53b75f-47f4-4f89-ab48-8aba44707a45');parser.add_argument('--output',type=Path,default=ROOT/'data/experiments/semantic-structure-v1');args=parser.parse_args()
OUT=args.output;OUT.mkdir(parents=True,exist_ok=True)
CAT='70563453-41f7-4c18-99b0-1822614d8890';NEW=args.job
CAPY='58586698-fe2e-4c0a-8507-299597fc7e84'
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24)
small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
roles=('front','front_left','left','back_left','back','back_right','right','front_right')
reports={};canvas=Image.new('RGB',(1080,1420),'#151923');draw=ImageDraw.Draw(canvas)
draw.text((28,16),'Teste de identificação da peça — referências reais',font=font,fill='white')
draw.text((28,56),'Vermelho: seletor atual | Verde: nova hipótese de cabeça',font=small,fill='white')
for row,(name,job) in enumerate((('Gato',CAT),('Capivara',CAPY))):
    folder=ROOT/'data/models'/job;parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'))
    images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles}
    boxes={r:list(im.getchannel('A').getbbox()) for r,im in images.items()}
    chosen,report=select_upper_character_heads(parts['detections'],boxes);reports[name]=report
    ybase=100+row*620;draw.text((28,ybase),name,font=font,fill='white')
    for i,role in enumerate(roles):
        im=images[role];tile=Image.new('RGB',im.size,'#eee9df');tile.paste(im,mask=im.getchannel('A'));d=ImageDraw.Draw(tile)
        old=select_head(parts['detections'].get(role,[]));new=chosen.get(role)
        if old:d.rectangle(old['box'],outline='#e94451',width=5)
        if new:d.rectangle(new['box'],outline='#00a369',width=5)
        x=16+i%4*266;y=ybase+42+i//4*278;canvas.paste(tile.resize((256,256)),(x,y))
        draw.text((x,y+255),role+(' · sem hipótese' if not new else ''),font=small,fill='white')
draw.text((28,1360),'Hipótese de posição: ainda não é validação da máscara ou da pintura.',font=small,fill='white')
canvas.save(OUT/'head-selection-comparison.jpg',quality=93)

def topology(path):
    scene=trimesh.load(path,force='scene');rows=[]
    for name,m in scene.geometry.items():
        vertices,reverse=np.unique(np.asarray(m.vertices),axis=0,return_inverse=True)
        welded=trimesh.Trimesh(vertices,reverse[m.faces],process=False)
        _,counts=np.unique(welded.edges_sorted,axis=0,return_counts=True)
        rows.append(dict(name=name,triangles=len(m.faces),closed=bool(welded.is_watertight),oriented=bool(welded.is_winding_consistent),boundary_edges=int((counts==1).sum()),nonmanifold_edges=int((counts>2).sum())))
    return rows
reports['lods']={}
for job in (CAT,NEW):
    folder=ROOT/'data/models'/job
    reports['lods'][job]={p.name:topology(p) for p in sorted(folder.glob('model*.glb'))}
folder=ROOT/'data/models'/NEW;metadata=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
scene=trimesh.load(folder/'model.glb',force='scene');mesh=scene.to_geometry()
render_canvas=Image.new('RGB',(1080,1290),'#151923');d=ImageDraw.Draw(render_canvas)
d.text((25,15),'Gato — GLB real após a correção dos LODs',font=font,fill='white')
d.text((25,55),'Forma e pintura ainda precisam de refinamento por peça.',font=small,fill='white')
for i,role in enumerate(('front','back')):
    cam=metadata['reference_cameras'][role];matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov'])
    renderer=SurfaceRenderer(mesh,clay=False)
    try:rgba=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255),'RGBA')
    finally:renderer.close()
    source=Image.open(folder/f'reference-{role}.png').convert('RGBA')
    for j,im in enumerate((source,rgba)):
        tile=Image.new('RGB',(512,512),'#eee9df');im=im.resize((512,512));tile.paste(im,mask=im.getchannel('A'));render_canvas.paste(tile,(20+j*528,130+i*565))
    d.text((25,100+i*565),role+' · referência à esquerda / modelo à direita',font=small,fill='white')
d.text((25,1245),'Correção estrutural; não alegamos melhora de nitidez nesta rodada.',font=small,fill='white')
render_canvas.save(OUT/'model-current-mobile.jpg',quality=94)
(OUT/'result.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(reports['lods'],indent=2))
for name in ('Gato','Capivara'):
    print(name,[(role, bool(item['selected']),item['weak_detection_supported']) for role,item in reports[name]['views'].items()])
