"""Ablate reducer choice and thickness weights at the same triangle budget."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from scipy.spatial import cKDTree
from PIL import Image,ImageDraw,ImageFont
from app.mesh import godot_transform
from app.thin_parts import ThicknessReducer
from app.solid_lod import closed_body_lod
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job',type=Path);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--budget',type=int,default=2000)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
if (args.output/'comparison.json').exists():raise FileExistsError('Use a fresh output directory to preserve the previous comparison.')
data=np.load(args.job/'reconstruction.npz');source=trimesh.Trimesh(data['vertices'],data['faces'],process=False)
weighted=ThicknessReducer(source);unweighted=ThicknessReducer(source,weighted=False)
transform=godot_transform(source,2);high=source.copy();high.apply_transform(transform)
tree=cKDTree(high.vertices);target=high.bounds.mean(axis=0)
directions=[np.array([3,.7,3]),np.array([-3,.7,-3])]
cameras=[dict(position=(target+d/np.linalg.norm(d)*4.6).tolist(),target=target.tolist(),fov=40) for d in directions]
models=[high];report=dict(case=args.job.name,budget=args.budget,thickness=weighted.report,cameras=cameras,methods=[],
    limitation='Coverage measures proximity to visible thin regions of the reconstructed master within 2% of its extent. It does not measure accuracy against the supplied image. Reducer choice and weighting are separate variables.')
for label,reducer in (('current',None),('topology_unweighted',unweighted),('topology_weighted',weighted)):
    started=time.monotonic();mesh,closure=closed_body_lod(source,args.budget,reducer=reducer)
    np.savez_compressed(args.output/f'{label}.npz',vertices=mesh.vertices,faces=mesh.faces)
    mesh.apply_transform(transform);models.append(mesh)
    report['methods'].append(dict(method=label,triangles=len(mesh.faces),closure=closure,seconds=round(time.monotonic()-started,2),views=[]))
all_images=[]
for view,cam in enumerate(cameras):
    matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']);images=[];positions=[]
    for index,mesh in enumerate(models):
        renderer=SurfaceRenderer(mesh,clay=True)
        try:images.append(renderer.render(matrix,768));positions.append(renderer.render(matrix,768,positions=True))
        finally:renderer.close()
        Image.fromarray(np.uint8(np.clip(images[-1],0,1)*255),'RGBA').save(args.output/f'view-{view}-{index}.png')
    all_images.append(images);mask=images[0][:,:,3]>.5;thin=np.zeros(mask.shape,bool)
    nearest=tree.query(positions[0][mask,:3])[1];thin[mask]=weighted.thickness[nearest]<float(source.extents.max())*.025
    for index,row in enumerate(report['methods'],1):
        visible=images[index][:,:,3]>.5;distance=np.linalg.norm(positions[index][:,:,:3]-positions[0][:,:,:3],axis=2)
        row['views'].append(dict(silhouette_iou=float((mask&visible).sum()/max(1,(mask|visible).sum())),
            thin_pixels=int(thin.sum()),thin_surface_coverage=float((thin&visible&(distance<.04)).sum()/max(1,thin.sum()))))
for row in report['methods']:
    row['mean_thin_coverage']=float(np.mean([r['thin_surface_coverage'] for r in row['views']]))
    row['mean_iou']=float(np.mean([r['silhouette_iou'] for r in row['views']]))
(args.output/'comparison.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
canvas=Image.new('RGB',(1080,1170),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19)
draw.text((12,12),f'Geometria · orçamento de {args.budget} triângulos',font=font,fill='white')
for col,label in enumerate(('Mestre','Atual','Sem peso','Espessura')):
    draw.text((col*270+5,50),label,font=font,fill='white')
    for row in range(2):
        # Keep the original aspect ratio within each panel.
        original=Image.fromarray(np.uint8(np.clip(all_images[row][col],0,1)*255),'RGBA');original.thumbnail((265,530))
        tile=Image.new('RGB',(265,530),'#eee9df');tile.paste(original,((265-original.width)//2,(530-original.height)//2),original.getchannel('A'));canvas.paste(tile,(col*270,85+row*540))
canvas.save(args.output/'comparison-mobile.jpg',quality=94)
print(json.dumps([dict(method=r['method'],triangles=r['triangles'],mean_iou=r['mean_iou'],mean_thin_coverage=r['mean_thin_coverage']) for r in report['methods']],indent=2))
