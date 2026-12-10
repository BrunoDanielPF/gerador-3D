"""Compare contour-only and internal-edge pose fits; never edit a source job."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import fit_reference_camera,SurfaceRenderer
from app.edge_alignment import InteriorEdgeEvidence
from app.turnaround import CANONICAL_AZIMUTHS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--roles',nargs='+',default=['front_left','back_left','left','back'])
    p.add_argument('--weights',nargs='+',type=float,default=[1,3]);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    normal=SurfaceRenderer(mesh,normal_pass=True);color=SurfaceRenderer(mesh);clay=SurfaceRenderer(mesh,clay=True)
    report=dict(job=args.job.name,applied_to_production=False,views=[],
                limitation='The same image supports fitting and diagnostics. Higher-resolution scoring is not an independent test. Existing texture RGB is diagnostic and can bias camera comparisons; no automatic promotion.')
    canvas=Image.new('RGB',(1080,55+len(args.roles)*370),'#151923');draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
    for x,label in enumerate(['Referência','Só contorno','Bordas internas']):draw.text((x*360+8,12),label,font=font,fill='white')
    try:
        for row,role in enumerate(args.roles):
            reference=Image.open(args.job/'references'/f'{role}.png').convert('RGBA')
            ref=np.asarray(reference.resize((192,192),Image.Resampling.LANCZOS),float)/255
            evidence=InteriorEdgeEvidence(ref);candidates=[];renders=[]
            for weight in [0,*args.weights]:
                camera,matrix=fit_reference_camera(mesh,reference,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role],edge_weight=weight)
                rendered=color.render(matrix,192);mask=ref[:,:,3]>.5;pred=rendered[:,:,3]>.5;common=mask&pred
                edge_distance,count=evidence.score(normal.render(matrix,192))
                candidates.append(dict(weight=weight,camera=camera,iou=float((mask&pred).sum()/max(1,(mask|pred).sum())),
                    color_mae=float(np.abs(rendered[common,:3]-ref[common,:3]).mean()) if common.any() else 1,
                    edge_distance=edge_distance,edge_pixels=count))
                renders.append(clay.render(matrix,384))
            base=candidates[0];eligible=[i for i,c in enumerate(candidates[1:],1) if c['iou']>=base['iou']-.01 and c['edge_distance']<base['edge_distance']*.9]
            best=min(eligible,key=lambda i:candidates[i]['edge_distance']) if eligible else 0
            record=dict(role=role,candidates=candidates,diagnostic_candidate=best,passes_local_gate=bool(eligible))
            report['views'].append(record)
            print(json.dumps(dict(role=role,selected=best,poses=[dict(weight=c['weight'],iou=round(c['iou'],4),edge=round(c['edge_distance'],4),rgb=round(c['color_mae'],4),elevation=round(c['camera']['parameters'][1],2)) for c in candidates])),flush=True)
            for col,image in enumerate([reference,Image.fromarray(np.uint8(np.clip(renders[0],0,1)*255)),Image.fromarray(np.uint8(np.clip(renders[best],0,1)*255))]):
                image.thumbnail((345,330));tile=Image.new('RGB',(345,330),'#eee9df');tile.paste(image,((345-image.width)//2,(330-image.height)//2),image.getchannel('A'));canvas.paste(tile,(col*360+5,80+row*370))
            draw.text((8,54+row*370),role+(' · candidato local' if eligible else ' · sem correção aceita'),font=font,fill='white')
            (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    finally:normal.close();color.close();clay.close()
    canvas.save(args.output/'comparison-mobile.jpg',quality=94)


if __name__=='__main__':main()
