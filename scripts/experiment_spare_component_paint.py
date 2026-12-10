"""Segment and align spare-only paint sources on unchanged neural geometry."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import cv2,numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.components import confirm_spare_component
from app.spare_paint import segment_spare_sources,box_registration,spare_color_layer,spare_membership,spare_surface_votes,body_source_without_spare,repair_body_projection
from app.spare_geometry import fit_spare_volume,projected_spare_box,spare_points
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera,rasterize_uv
from app.turnaround import CANONICAL_AZIMUTHS
from app.reference_views import ReferenceSetSampler
from app.normal_maps import tangent_mesh,export_normal_glb
from app.generation_lock import run_exclusive
from app.asset_attributes import load_paint_mesh,replace_base_color_texture


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--case',required=True);p.add_argument('--components',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--masks-from',type=Path);p.add_argument('--repair-body-source',action='store_true');args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    if (out/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    folder=args.job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));all_components=json.loads(args.components.read_text())
    references={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ('back','back_left','back_right')}
    selection,component_report=confirm_spare_component(all_components['cases'][args.case],{r:np.asarray(im)[:,:,3] for r,im in references.items()})
    report=dict(job=folder.name,case=args.case,applied=False,geometry_changed=False,components=component_report,
        reference_sha256={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in references},
        limitation='Paint-only experiment on the existing neural mesh. Component masks, circular volume and hidden colors are hypotheses; no animation-ready separation.')
    def save(): (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if selection is None:save();print('ABSTAIN',component_report['reason'],flush=True);return
    if args.masks_from:
        import shutil
        cache=json.loads((args.masks_from/'report.json').read_text())
        cached_source=ROOT/'data/models'/cache['job']
        same_images=all(hashlib.sha256((cached_source/'references'/f'{r}.png').read_bytes()).hexdigest()==report['reference_sha256'][r] for r in selection)
        if not same_images or any(cache['components']['views'][r][0]['box']!=selection[r]['box'] for r in selection):raise ValueError('Cached masks belong to another observation set.')
        mask_report=cache['segmentation'];masks={r:np.asarray(Image.open(args.masks_from/'masks'/f'{r}.png'))>128 for r in selection}
        shutil.copytree(args.masks_from/'masks',out/'masks');report['masks_reused_from']=str(args.masks_from.name)
    else:masks,mask_report=segment_spare_sources(folder/'references',selection,out/'masks')
    report['segmentation']=mask_report
    if not mask_report['accepted']:save();print('ABSTAIN masks',flush=True);return
    print('MASKS accepted',flush=True)
    mesh=load_paint_mesh(folder/'model.glb')
    rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);z_up=mesh.copy(include_cache=True);z_up.apply_transform(rotation)
    cameras={};camera_records={};renderer=SurfaceRenderer(mesh)
    try:
        for role in references:
            if role=='back':
                camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
            else:
                camera,matrix=fit_reference_camera(z_up,references[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation
                camera=camera.copy()
                for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],np.linalg.inv(rotation))[0].tolist()
            cameras[role]=matrix;camera_records[role]=camera;print('CAMERA',role,flush=True)
        box=np.asarray(selection['back']['box']);center=(box[:2]+box[2:])/2;pixel=np.rint(center).astype(int)
        depth=renderer.render(cameras['back'],512,positions=True)
        if depth[pixel[1],pixel[0],3]<.5:raise ValueError('No mesh surface at the spare observation center.')
        point=depth[pixel[1],pixel[0],:3];distance=np.linalg.norm(np.asarray(camera_records['back']['position'])-point)
        radius=distance*np.tan(np.radians(20))*float(np.mean(box[2:]-box[:2]))/512;width=radius*.55;initial=np.r_[point+[0,0,width/2],radius,width]
    finally:renderer.close()
    detections={r:[dict(item,label='a wheel')] for r,item in selection.items()}
    parameters,fit=fit_spare_volume(cameras,detections,initial);_,reverse=fit_spare_volume(cameras,detections,initial,('back','back_right'))
    report.update(fit=fit,reverse_fit=reverse,cameras=camera_records,matrices={r:m.tolist() for r,m in cameras.items()})
    if not fit['accepted'] or not reverse['accepted']:save();print('ABSTAIN volume',flush=True);return
    registrations={};aligned={};mask_overlaps={}
    for role,matrix in cameras.items():
        transform,registration=box_registration(projected_spare_box(parameters,matrix),selection[role]['box']);registrations[role]=registration;aligned[role]=transform@matrix
        from app.head_projection import project_pixels
        pixels=project_pixels(spare_points(parameters),matrix);hull=cv2.convexHull(np.rint(pixels).astype('int32'));predicted=np.zeros((512,512),np.uint8);cv2.fillConvexPoly(predicted,hull,1);predicted=predicted>0
        mask_overlaps[role]=float((predicted&masks[role]).sum()/max(1,(predicted|masks[role]).sum()))
    report.update(registrations=registrations,template_mask_iou=mask_overlaps)
    if not all(r['accepted'] for r in registrations.values()) or min(mask_overlaps.values())<.60:save();print('ABSTAIN registration/mask',flush=True);return
    body_source,body_valid,body_excluded=body_source_without_spare(references['back'],masks['back'])
    Image.fromarray(np.uint8(np.clip(body_source,0,1)*255)).save(out/'estimated-body-source.png')
    box=np.asarray(selection['back']['box']);center=(box[:2]+box[2:])/2;yy,xx=np.indices((512,512));radial=np.linalg.norm((np.stack([xx,yy],axis=2)-center)/((box[2:]-box[:2])/2),axis=2);rgb=np.asarray(references['back'])[:,:,:3]/255
    priors={9:np.median(rgb[masks['back']&(radial>.78)],axis=0),10:np.median(rgb[masks['back']&(radial<.5)],axis=0)};report['priors']={str(k):v.tolist() for k,v in priors.items()};report['lods']=[]
    for level,lod in enumerate(meta['lods']):
        geometry=load_paint_mesh(folder/lod['file']);resolution=geometry.visual.material.baseColorTexture.width
        positions,normals=rasterize_uv(geometry,geometry.faces,geometry.visual.uv,np.arange(len(geometry.vertices)),resolution);occupied=positions[:,:,3]>.5;points=positions[occupied,:3];n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
        part_ids=np.rint(positions[occupied,3]-1).astype(int)
        original=np.asarray(geometry.visual.material.baseColorTexture.convert('RGB'))[::-1].copy();colors=original[occupied].astype(float)/255
        records={}
        for mode,matrices in [('masked',cameras),('registered',aligned),('component',aligned)]:
            views={r:(references[r],camera_records[r],matrices[r]) for r in references};sampler=ReferenceSetSampler(geometry,views,precise_visibility=True)
            labels=None;votes=None
            if mode=='component':labels,votes=spare_surface_votes(points,n,parameters,sampler,masks)
            if labels is None:labels=spare_membership(points,n,parameters)
            labels[part_ids>0]=-2
            result,labels,paint_report=spare_color_layer(points,n,colors,parameters,sampler,masks,{r:s['box'] for r,s in selection.items()},priors,labels=labels)
            paint_report['existing_parts_protected_texels']=int((part_ids>0).sum())
            if votes:paint_report['surface_votes']=votes
            if mode=='component' and args.repair_body_source:
                result,repaired,body_report=repair_body_projection(points,n,result,labels,parameters,cameras['back'],body_source,body_valid);paint_report['body_repair']=body_report
            else:repaired=np.zeros(len(points),bool)
            paint_report['body_unchanged_after_all_layers']=bool(np.array_equal(result[labels<=0],colors[labels<=0]))
            paint_report['uncertain_unchanged_after_all_layers']=bool(np.array_equal(result[labels<0],colors[labels<0]))
            pixels=original.copy();values=pixels[occupied].copy();changed=(labels>0)|repaired;values[changed]=np.uint8(np.clip(result[changed],0,1)*255+.5);pixels[occupied]=values
            candidate=geometry.copy(include_cache=True);candidate.visual.material=geometry.visual.material.copy();candidate.visual.material.baseColorTexture=Image.fromarray(pixels[::-1])
            replace_base_color_texture(folder/lod['file'],out/f'{mode}-{level}.glb',candidate.visual.material.baseColorTexture);records[mode]=paint_report
            if level==0:
                diagnostic=np.tile([.2,.25,.35],(len(points),1));diagnostic[labels==9]=[.7,.2,.95];diagnostic[labels==10]=[1,.65,.1]
                image=np.zeros_like(original);image[occupied]=np.uint8(diagnostic*255);Image.fromarray(image[::-1]).save(out/'spare-region.png')
        report['lods'].append(dict(file=lod['file'],triangles=len(geometry.faces),modes=records));print('LOD',level,flush=True)
    report['applied']=True;save()
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21);canvas=Image.new('RGB',(1080,1150),'#151923');draw=ImageDraw.Draw(canvas)
    for col,label in enumerate(['Referência','Controle · mesma malha','Fontes do estepe alinhadas']):draw.text((col*360+5,10),label,font=font,fill='white')
    candidate=next(iter(trimesh.load(out/'component-0.glb',force='scene',process=False).geometry.values()));renderers=[SurfaceRenderer(mesh),SurfaceRenderer(candidate)]
    try:
        for row,role in enumerate(('back','back_left','back_right')):
            box=np.asarray(selection[role]['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int));images=[references[role]]
            for renderer in renderers:images.append(Image.fromarray(np.uint8(np.clip(renderer.render(cameras[role],512),0,1)*255)))
            for col,image in enumerate(images):
                image=image.crop(crop).resize((350,350),Image.Resampling.NEAREST);tile=Image.new('RGB',(350,350),'#eee9df');tile.paste(image,mask=image.getchannel('A'));canvas.paste(tile,(col*360+5,65+row*360))
    finally:
        for renderer in renderers:renderer.close()
    canvas.save(out/'comparison-mobile.jpg',quality=95);print('DONE',json.dumps(dict(mask_iou=mask_overlaps,body_unchanged=all(v['modes']['component']['body_unchanged_after_all_layers'] for v in report['lods']))),flush=True)


if __name__=='__main__':run_exclusive(main)
