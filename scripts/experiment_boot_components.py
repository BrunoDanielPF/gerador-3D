"""Track two detected boots and validate their centers in a reserved third view."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.component_tracks import pair_component_tracks
from app.texturing import fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--components',type=Path,required=True);p.add_argument('--case',default='fisher');p.add_argument('--camera-cache',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    components=json.loads(args.components.read_text())['cases'][args.case]
    person_roles=[r for r,v in components.items() if any(d['label'].strip()=='a person' and d['score']>=.3 for d in v['raw'])]
    if len(person_roles)<2:raise ValueError('Repeated person context is required for boot tracks.')
    roles=['back','back_left','back_right'];images={r:Image.open(args.job/'references'/f'{r}.png').convert('RGBA') for r in roles}
    boxes={r:[c['box'] for c in components[r]['components'] if c['kind']=='boot' and c['accepted']] for r in roles}
    mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True);mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    if args.camera_cache:
        cache=json.loads(args.camera_cache.read_text())
        if cache['job']!=args.job.name:raise ValueError('Camera cache belongs to another job.')
        views={r:dict(cache['baseline_views'][r],matrix=np.asarray(cache['baseline_views'][r]['matrix'])) for r in roles}
    else:
        views={}
        for role in roles:
            camera,matrix=fit_reference_camera(mesh,images[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);views[role]=dict(matrix=matrix,position=camera['position'],scale=512)
    report=pair_component_tracks(views,boxes,('back','back_left'),'back_right',mesh.bounds)
    report.update(job=args.job.name,person_context_roles=person_roles,reference_sha256={r:hashlib.sha256((args.job/'references'/f'{r}.png').read_bytes()).hexdigest() for r in roles})
    canvas=Image.new('RGB',(1080,405),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    for col,role in enumerate(roles):
        image=Image.new('RGB',(512,512),'white');image.paste(images[role],mask=images[role].getchannel('A'));d=ImageDraw.Draw(image)
        for box in boxes[role]:d.rectangle(box,outline=(220,30,180),width=2)
        for index,track in enumerate(report.get('tracks',[])):
            if role=='back_right':
                x,y=track['heldout_predicted'];d.ellipse((x-5,y-5,x+5,y+5),outline=(0,150,230),width=3)
            else:
                observation=next(o for o in track['training'] if o['role']==role);x,y=observation['pixel'];d.ellipse((x-5,y-5,x+5,y+5),outline=(0,150,230),width=3)
        image=image.crop((140,285,360,455)).resize((350,270),Image.Resampling.NEAREST);canvas.paste(image,(col*360+5,55));draw.text((col*360+5,15),('Validação' if col==2 else 'Ajuste')+' · '+role,font=font,fill='white')
    error=report.get('mean_heldout_pixels');draw.text((12,345),f'Centros detectados: magenta · previsão: azul · erro médio reservado: {error:.2f} px' if error is not None else report['reason'],font=font,fill='white')
    draw.text((12,375),'Nenhuma câmera ou geometria alterada; centros de caixas não são pontos anatômicos exatos.',font=font,fill='white');canvas.save(args.output/'comparison-mobile.jpg',quality=95)
    (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
