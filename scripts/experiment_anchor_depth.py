"""Bounded geometry-only depth sweep with fixed global/local projection cameras."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import distance_transform_edt,map_coordinates
from app.mesh import godot_transform,export_asset,package_asset
from app.texturing import pose_matrix,SurfaceRenderer,camera_matrices
from app.head_projection import HeadRegion,build_head_alignment,project_pixels
from app.region_masks import load_region_masks
from app.reference_views import ReferenceSetBaker
from app.surface_anchors import SurfaceAnchorFitter,localized_deformation,smooth_depth_warp
from app.vehicle_structure import make_wheel_builder

def main():
    parser=argparse.ArgumentParser();parser.add_argument('job');parser.add_argument('--anchors',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--method',choices=['rbf','smooth'],default='rbf');args=parser.parse_args()
    parent=ROOT/'data/models'/str(uuid.UUID(args.job));old=json.loads((parent/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((parent/'parts.json').read_text())
    args.output.mkdir(parents=True,exist_ok=True);data=np.load(parent/'reconstruction.npz');source=trimesh.Trimesh(data['vertices'],data['faces'],process=False);source.visual.vertex_colors=[183,123,62,255]
    transform=godot_transform(source,old['size_m']);inverse=np.linalg.inv(transform);views={}
    for role,camera in old['reference_cameras'].items():
        camera=camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],inverse)[0].tolist()
        views[role]=(Image.open(parent/old['reference_images'][role]).convert('RGBA'),camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    coarse=source.simplify_quadric_decimation(face_count=8000);masks=load_region_masks(parent/'diagnostics/regions')
    region,patches,head_report=build_head_alignment(coarse,views,parts,parent/'references',region_masks=masks)
    # Use exactly the persisted local cameras/feature regions for all candidates.
    for role,(image,_,_) in list(patches.items()):
        camera=old['head_alignment']['patches'][role]['camera'];patches[role]=(image,camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    head=coarse.submesh([region.mask(coarse.triangles_center)],append=True);head.visual.vertex_colors=[180,130,65,255]
    extent=float(head.extents.max());records=json.loads(args.anchors.read_text());anchor_views={}
    for role in ('front','front_left','front_right'):
        image,camera,matrix=views['front'] if role=='front' else patches[role]
        from app.parts import select_head
        box=select_head(parts['detections']['front'])['box'] if role=='front' else image.getbbox()
        anchor_views[role]=dict(position=camera['position'],matrix=matrix,scale=float(np.linalg.norm(np.array(box[2:])-box[:2])))
    fitter=SurfaceAnchorFitter(head,anchor_views);controls=[];targets=[];observations=[]
    for anchor in records['chosen']['anchors'].values():
        front=next(e for e in anchor['errors'] if e['role']=='front')
        point=fitter.observed_surface_point('front',front['observed'])
        if point is None:raise RuntimeError('A frontal feature does not hit the head surface.')
        controls.append(point);targets.append(anchor['free_triangulated_point'])
        observations.append([dict(role=e['role'],pixel=e['observed']) for e in anchor['errors']])
    # Keep the muzzle position as an unmoving control: its box center is not a
    # stable 3D landmark and must not pull the surface toward a guessed point.
    nose=next(e for e in records['nose']['errors'] if e['role']=='front')
    point=fitter.observed_surface_point('front',nose['observed']);controls.append(point);targets.append(point)
    controls=np.array(controls);targets=np.array(targets)
    def influence(mesh):
        pixel=project_pixels(mesh.vertices,views['front'][2]);distance=distance_transform_edt(masks['front']>128)
        fade=np.clip(map_coordinates(distance,[pixel[:,1],pixel[:,0]],order=1,mode='constant',cval=0)/8,0,1)
        fade=fade*fade*(3-2*fade)
        direction=np.asarray(views['front'][1]['position'])-mesh.vertices;direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-8)
        facing=np.sum(mesh.vertex_normals*direction,axis=1)
        return fade*region.mask(mesh.vertices)*np.clip((facing-.05)/.3,0,1)
    variants=[];base_iou=None
    oblique_records=json.loads((ROOT/'data/experiments/turnaround-pose-revised/comparison.json').read_text())['views']
    oblique={r['role']:r['current']['camera'] for r in oblique_records if r['role'] not in views}
    for strength in ((0,.01,.025,.04) if args.method=='smooth' else (0,.25,.5)):
        started=time.monotonic();identifier=str(uuid.uuid4());folder=ROOT/'data/models'/identifier;folder.mkdir()
        if args.method=='smooth':
            center=controls[:2].mean(axis=0);z_bounds=(max(controls[2,2]+extent*.015,center[2]-extent*.16),center[2]+extent*.20)
            radii=[head.extents[0]*.4,head.extents[1]*.45]
            edited,edit_report=smooth_depth_warp(source,center,radii,z_bounds,strength*extent)
        else:edited,edit_report=localized_deformation(source,controls,targets,extent*.20,extent*.05,influence(source),strength)
        assert np.allclose(godot_transform(edited,old['size_m']),transform,atol=1e-8),'Protected asset dimensions changed.'
        error_mesh=edited.simplify_quadric_decimation(face_count=8000);error_mesh=error_mesh.submesh([region.mask(error_mesh.triangles_center)],append=True);error_mesh.visual.vertex_colors=[180,130,65,255]
        current_fitter=SurfaceAnchorFitter(error_mesh,anchor_views)
        fits=[current_fitter.fit(o,max_normalized_error=.05) for o in observations]
        errors=[e['pixels'] for f in fits for e in f.get('errors',[])]
        iou=shape_audit(edited,views,parent/'references',transform,oblique)
        if base_iou is None:base_iou=iou
        max_loss=max(base_iou[r]-iou[r] for r in iou)
        metrics=dict(strength=strength,method=args.method,geometry=edit_report,anchor_mean_error_pixels=float(np.mean(errors)) if errors else None,
            anchor_mean_normalized_error=float(np.mean([e['normalized'] for f in fits for e in f.get('errors',[])])) if errors else None,
            anchors=fits,silhouette_iou=iou,max_silhouette_loss=max_loss)
        settings=dict(old['settings'],name=f'Experimento {args.method} · profundidade {strength:g}',anchor_depth_strength=strength)
        builder,wheel_report=make_wheel_builder(edited,views,parts['detections'],old['size_m'])
        baker=ReferenceSetBaker(edited,views,2048,head_alignment=(region,patches))
        meta=export_asset(edited,folder,8000,old['size_m'],settings['flat'],settings,appearance=baker,lod_builder=builder,notify=lambda p,m:print(strength,p,m,flush=True))
        for file in ('source.png','reference.png','parts.json'):
            shutil.copyfile(parent/file,folder/file)
        for file in old['reference_images'].values():shutil.copyfile(parent/file,folder/file)
        shutil.copytree(parent/'references',folder/'references');shutil.copytree(parent/'diagnostics/regions',folder/'diagnostics/regions')
        for role,(image,_,_) in patches.items():image.save(folder/'diagnostics'/f'head-reference-{role}.png')
        np.savez_compressed(folder/'reconstruction.npz',vertices=edited.vertices,faces=edited.faces,colors=edited.visual.vertex_colors)
        meta.update(reference_cameras=old['reference_cameras'],reference_images=old['reference_images'],head_alignment=head_report,wheel_structure=wheel_report,
                    geometry_reused_from=args.job,geometry_engine=old['geometry_engine'],geometry_changed=bool(strength),depth_experiment=metrics,
                    generation_seconds=round(time.monotonic()-started,1),quality_report='quality-report.json')
        (folder/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
        (folder/'request.json').write_text(json.dumps(settings),encoding='utf-8')
        (folder/'quality-report.json').write_text(json.dumps(dict(depth_experiment=metrics,head_alignment=head_report,diagnostic_models=meta['lods'][0].get('diagnostic_models',{}))),encoding='utf-8')
        (folder/'job.json').write_text(json.dumps(dict(id=identifier,name=settings['name'],status='completed',progress=100,message='Experimento de profundidade pronto.',metadata=meta,url='/models/'+identifier),ensure_ascii=False),encoding='utf-8');package_asset(folder)
        variants.append(dict(id=identifier,**metrics));(args.output/'results.json').write_text(json.dumps(variants,indent=2),encoding='utf-8');print('CANDIDATE',identifier,flush=True)
    compare(variants,parent,views,args.output)

def shape_audit(source,views,references,transform,oblique):
    renderer=SurfaceRenderer(source,clay=True);scores={}
    try:
        for role,(_,_,matrix) in views.items():
            mask=renderer.render(matrix,512)[:,:,3]>.5;reference=np.array(Image.open(references/f'{role}.png').convert('RGBA'))[:,:,3]>128
            scores[role]=float((mask&reference).sum()/max(1,(mask|reference).sum()))
    finally:renderer.close()
    world=source.copy();world.apply_transform(transform);world.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]));renderer=SurfaceRenderer(world,clay=True)
    try:
        for role,camera in oblique.items():
            matrix,_,_=camera_matrices(camera['parameters'],camera['center'])
            mask=renderer.render(matrix,512)[:,:,3]>.5;reference=np.array(Image.open(references/f'{role}.png').convert('RGBA'))[:,:,3]>128
            scores[role]=float((mask&reference).sum()/max(1,(mask|reference).sum()))
    finally:renderer.close()
    return scores

def compare(records,parent,views,output):
    roles=('front','left','back','right');font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    canvas=Image.new('RGB',(1536,len(records)*2*360),'#151923');draw=ImageDraw.Draw(canvas)
    for i,record in enumerate(records):
        mesh=trimesh.load(ROOT/'data/models'/record['id']/'model.glb',force='mesh')
        # The normalized GLB is converted back to RAW coordinates for fixed cameras.
        raw=np.load(parent/'reconstruction.npz');original=trimesh.Trimesh(raw['vertices'],raw['faces'],process=False);meta=json.loads((parent/'metadata.json').read_text(encoding='utf-8'))
        mesh.apply_transform(np.linalg.inv(godot_transform(original,meta['size_m'])))
        for clay in (False,True):
            renderer=SurfaceRenderer(mesh,clay=clay)
            try:
                for col,role in enumerate(roles):
                    image=Image.fromarray(np.uint8(np.clip(renderer.render(views[role][2],512),0,1)*255)).resize((336,336));row=i*2+int(clay)
                    canvas.paste(image,(col*384,row*360+24),image);draw.text((col*384+6,row*360+3),f"{record['strength']:g} · {role} · "+('forma' if clay else 'cor'),fill='white',font=font)
            finally:renderer.close()
    canvas.save(output/'geometry-color-comparison.png')

if __name__=='__main__':main()
