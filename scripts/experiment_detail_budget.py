"""Controlled texture/geometry budget sweep using one cached neural reconstruction."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.mesh import godot_transform,export_asset,package_asset
from app.texturing import pose_matrix,SurfaceRenderer
from app.head_projection import build_head_alignment
from app.reference_views import ReferenceSetBaker
from app.vehicle_structure import make_wheel_builder

def main():
    parser=argparse.ArgumentParser();parser.add_argument('job');parser.add_argument('--regions',type=Path);parser.add_argument('--output',type=Path);args=parser.parse_args()
    parent=ROOT/'data/models'/str(uuid.UUID(args.job));old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
    output=args.output or ROOT/'data/experiments/detail-budget';output.mkdir(parents=True,exist_ok=True)
    data=np.load(parent/'reconstruction.npz');source=trimesh.Trimesh(data['vertices'],data['faces'],process=False);source.visual.vertex_colors=[183,123,62,255]
    transform=godot_transform(source,old['size_m']);inverse=np.linalg.inv(transform);views={}
    for role,camera in old['reference_cameras'].items():
        camera=camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],inverse)[0].tolist()
        views[role]=(Image.open(parent/old['reference_images'][role]).convert('RGBA'),camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    parts=json.loads((parent/'parts.json').read_text())
    coarse=source.simplify_quadric_decimation(face_count=8000)
    region,patches,head_report=build_head_alignment(coarse,views,parts,parent/'references')
    records=[]
    # Identical source, calibration and head patches; change one factor at a time.
    variants=((8000,2048,False),(8000,2048,True)) if args.regions else ((8000,1024,False),(8000,2048,False),(16000,2048,False))
    for triangles,resolution,use_regions in variants:
        started=time.monotonic();identifier=str(uuid.uuid4());folder=ROOT/'data/models'/identifier;folder.mkdir()
        settings=dict(old['settings'],triangles=triangles,texture_resolution=resolution,name=f'Comparação · {triangles} tris / {resolution} px')
        if args.regions:
            settings.update(segmented_head=use_regions,name='Cabeça segmentada' if use_regions else 'Controle por caixas')
            masks=None
            if use_regions:
                from app.region_masks import load_region_masks
                masks=load_region_masks(args.regions)
                shutil.copytree(args.regions,folder/'diagnostics/regions')
            region,patches,head_report=build_head_alignment(coarse,views,parts,parent/'references',region_masks=masks)
        for role,(image,_,_) in patches.items():
            (folder/'diagnostics').mkdir(exist_ok=True);image.save(folder/'diagnostics'/f'head-reference-{role}.png')
        builder,wheel_report=make_wheel_builder(source,views,parts['detections'],settings['size_m'])
        baker=ReferenceSetBaker(source,views,resolution,head_alignment=(region,patches) if region else None)
        meta=export_asset(source,folder,triangles,settings['size_m'],settings['flat'],settings,appearance=baker,lod_builder=builder,
                          notify=lambda p,m:print(triangles,resolution,p,m,flush=True))
        for file in ('source.png','reference.png','reconstruction.npz','parts.json'):
            shutil.copyfile(parent/file,folder/file)
        shutil.copytree(parent/'references',folder/'references')
        for file in old['reference_images'].values():shutil.copyfile(parent/file,folder/file)
        meta.update(reference_cameras=old['reference_cameras'],reference_images=old['reference_images'],
                    geometry_reused_from=args.job,generation_seconds=round(time.monotonic()-started,1),
                    geometry_engine=old['geometry_engine'],geometry_reference_count=4,
                    head_alignment=head_report,wheel_structure=wheel_report,quality_report='quality-report.json')
        (folder/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
        (folder/'request.json').write_text(json.dumps(settings),encoding='utf-8')
        (folder/'quality-report.json').write_text(json.dumps(dict(head_alignment=head_report,wheel_structure=wheel_report,
              projection_quality=meta['lods'][0]['projection_quality'],diagnostic_models=meta['lods'][0].get('diagnostic_models',{}))),encoding='utf-8')
        job=dict(id=identifier,name=settings['name'],status='completed',progress=100,message='Comparação controlada pronta.',metadata=meta,url='/models/'+identifier)
        (folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
        records.append(dict(id=identifier,triangles=triangles,texture_resolution=resolution,seconds=meta['generation_seconds'],bytes=meta['lods'][0]['bytes'],label=settings['name']))
        (output/'results.json').write_text(json.dumps(records,indent=2),encoding='utf-8');print('CANDIDATE',identifier,flush=True)
    compare(parent,records,output)

def compare(parent,records,output):
    from scipy.ndimage import sobel
    from scipy.spatial import cKDTree
    from app.parts import select_head
    old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((parent/'parts.json').read_text())
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    canvas=Image.new('RGB',(1536,(len(records)+1)*420),'#151923');draw=ImageDraw.Draw(canvas);metrics=[]
    rows=[];clays=[];roles=('front','left','back','right')
    for record in records:
        folder=ROOT/'data/models'/record['id'];mesh=next(iter(trimesh.load(folder/'model.glb',force='scene').geometry.values()))
        if not rows:base=mesh.copy()
        record['geometry_distance_to_control']=float(cKDTree(base.vertices).query(mesh.vertices)[0].max())
        images={};clay_images={}
        for clay in (False,True):
            renderer=SurfaceRenderer(mesh,clay=clay)
            try:
                for role in roles:
                    camera=old['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
                    rgba=renderer.render(matrix,512);(clay_images if clay else images)[role]=Image.fromarray(np.uint8(np.clip(rgba,0,1)*255))
            finally:renderer.close()
        rows.append(images);clays.append(clay_images)
    for column,role in enumerate(roles):
        reference=Image.open(parent/'references'/f'{role}.png').convert('RGBA')
        head=select_head(parts['detections'][role]);box=np.array(head['box']) if head else np.array([100,40,400,260]);margin=(box[2:]-box[:2])*.15;box=np.r_[box[:2]-margin,box[2:]+margin].astype(int)
        for row,img in enumerate([reference]+[images[role] for images in rows]):
            title='Referência' if row==0 else records[row-1]['label']
            crop=img.crop(tuple(box)).resize((384,384),Image.Resampling.LANCZOS);canvas.paste(crop,(384*column,420*row+34),crop)
            draw.text((384*column+6,420*row+8),title+' · '+role,font=font,fill='white')
        for i,images in enumerate(rows):
            # Relative sharpness proxy, not perceptual quality or independent accuracy.
            rgb=np.asarray(images[role].convert('RGB'),float)/255;gray=rgb.mean(axis=2);alpha=np.asarray(images[role])[:,:,3]>128
            gradient=np.hypot(sobel(gray,0),sobel(gray,1));headmask=np.zeros_like(alpha);x0,y0,x1,y1=np.clip(box,0,512);headmask[y0:y1,x0:x1]=True
            mask=alpha&headmask
            metrics.append(dict(candidate=records[i]['id'],role=role,head_gradient=float(gradient[mask].mean()),
                                silhouette_iou=float((alpha&(np.array(reference)[:,:,3]>128)).sum()/max(1,(alpha|(np.array(reference)[:,:,3]>128)).sum()))))
    canvas.save(output/'head-comparison.png')
    audit=Image.new('RGB',(1536,len(records)*2*300),'#151923');draw=ImageDraw.Draw(audit)
    for i,record in enumerate(records):
        for j,images in enumerate((rows[i],clays[i])):
            for col,role in enumerate(roles):
                image=images[role].resize((300,270));audit.paste(image,(col*384,(i*2+j)*300+28),image)
                draw.text((col*384+6,(i*2+j)*300+5),f"{record['triangles']} / {record['texture_resolution']} · "+('forma' if j else 'cor'),font=font,fill='white')
    audit.save(output/'full-comparison.png')
    (output/'results.json').write_text(json.dumps(dict(candidates=records,views=metrics,
        interpretation='Fixed cameras and source. Edge energy is a sharpness proxy; silhouette IoU is 2D agreement, neither proves 3D accuracy.'),indent=2),encoding='utf-8')

if __name__=='__main__':main()
