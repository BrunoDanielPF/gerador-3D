"""Compare raster and first-hit painting with identical geometry, UVs and cameras."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import distance_transform_edt
from app.reference_views import ReferenceSetSampler
from app.texturing import rasterize_uv,SurfaceRenderer,pose_matrix
from app.normal_maps import export_normal_glb,tangent_mesh


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--resolution',type=int,default=1024);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True)
    meta=json.loads((args.job/'metadata.json').read_text(encoding='utf-8'))
    views={r:(Image.open(args.job/meta['reference_images'][r]).convert('RGBA'),c,pose_matrix(c['position'],c['target'],(0,1,0),c['fov'])) for r,c in meta['reference_cameras'].items()}
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),args.resolution)
    occupied=positions[:,:,3]>.5;points=positions[occupied,:3];n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
    report=dict(job=args.job.name,applied_to_production=False,resolution=args.resolution,modes={},
                limitation='Same LOD geometry, UVs, cameras and generic sampler in both modes. Regional head/wheel refinements are not replayed. Unobserved regions retain the generic flat prior. No independent ground-truth part labels.')
    colors=[];labels=[]
    for name,precise in [('raster',False),('first-hit',True)]:
        started=time.perf_counter()
        sampler=ReferenceSetSampler(mesh,views,precise_visibility=precise)
        color=sampler.sample_surface(points,n);colors.append(color);labels.append(sampler.last_labels.copy());report['modes'][name]=sampler.last_report
        pixels=np.zeros((args.resolution,args.resolution,3));pixels[occupied]=color
        distance,nearest=distance_transform_edt(~occupied,return_indices=True);gutter=(~occupied)&(distance<=8)
        pixels[gutter]=pixels[nearest[0][gutter],nearest[1][gutter]]
        image=Image.fromarray(np.uint8(np.clip(pixels[::-1],0,1)*255));image.save(args.output/f'{name}.png')
        result=mesh.copy(include_cache=True);result.visual.material=mesh.visual.material.copy();result.visual.material.baseColorTexture=image
        export_normal_glb(tangent_mesh(result) if result.visual.material.normalTexture is not None else result,args.output/f'{name}.glb')
        report['modes'][name]['seconds']=round(time.perf_counter()-started,3)
    report['changed_texel_fraction']=float((np.max(np.abs(colors[0]-colors[1]),axis=1)>1/255).mean())
    report['newly_unobserved_fraction']=float(((labels[0]>=0)&(labels[1]<0)).mean())
    report['reassigned_visible_fraction']=float(((labels[0]!=labels[1])&(labels[1]>=0)).mean())
    canvas=Image.new('RGB',(1080,1170),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
    draw.text((15,10),'Mesma geometria e câmeras · somente visibilidade da pintura',font=font,fill='white')
    target=mesh.bounds.mean(axis=0)
    for row,direction in enumerate(([1,.4,-1],[-1,.4,-1])):
        direction=np.asarray(direction);eye=target+direction/np.linalg.norm(direction)*float(mesh.extents.max())*2.2
        matrix=pose_matrix(eye,target,(0,1,0),40)
        for col,name in enumerate(('raster','first-hit')):
            model=next(iter(trimesh.load(args.output/f'{name}.glb',force='scene',process=False).geometry.values()));renderer=SurfaceRenderer(model)
            try:rgba=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255))
            finally:renderer.close()
            tile=Image.new('RGB',(512,512),'#eee9df');tile.paste(rgba,mask=rgba.getchannel('A'));canvas.paste(tile,(10+col*540,85+row*540))
    draw.text((15,49),'Anterior · tolerância de profundidade',font=font,fill='white');draw.text((555,49),'Raios · primeira superfície',font=font,fill='white')
    canvas.save(args.output/'comparison-mobile.jpg',quality=94)
    (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
