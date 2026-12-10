"""Bounded head evaluation/paint-repair loop on fixed geometry and reserved views."""
import json,hashlib
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.head_projection import HeadRegion,expanded_head_box
from app.parts import select_head
from app.region_masks import load_region_masks
from app.head_quality import head_image_metrics,shape_mask_metrics,head_reference_contract,choose_head_repair
from app.head_repair import canonical_head_layer,anchored_eye_cleanup,consensus_eye_cleanup
from app.reference_views import ReferenceSetSampler
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera,rasterize_uv
from app.turnaround import CANONICAL_AZIMUTHS


def integrate_head_cycle(folder,metadata,notify=lambda *_:None):
    """Evaluate/retry in isolation; never silently promote an unreviewed head."""
    notify(79,'Avaliando a cabeça: forma cinza e pintura separadas; até cinco tentativas locais.')
    try:report=run_cycle(folder,Path(folder)/'diagnostics/head-quality')
    except (ValueError,OSError,RuntimeError,ImportError) as error:
        report=dict(geometry={'status':'evaluation_unavailable'},automatic_paint_acceptance=False,decision='Evaluation unavailable; original model preserved: '+str(error))
        directory=Path(folder)/'diagnostics/head-quality';directory.mkdir(parents=True,exist_ok=True);(directory/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    metadata['head_quality_cycle']=dict(report='diagnostics/head-quality/report.json',comparison='diagnostics/head-quality/comparison.jpg' if (Path(folder)/'diagnostics/head-quality/comparison.jpg').is_file() else None,
        geometry_status=report['geometry']['status'],paint_candidate_accepted=report['automatic_paint_acceptance'],
        applied_to_final_model=False,full_visual_acceptance=False,
        preview='diagnostics/head-quality/candidate.glb' if report['automatic_paint_acceptance'] else None,
        decision=report['decision'])
    quality=Path(folder)/'quality-report.json';data=json.loads(quality.read_text(encoding='utf-8')) if quality.exists() else {}
    data['head_quality_cycle']=report;quality.write_text(json.dumps(data,indent=2),encoding='utf-8')
    (Path(folder)/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    notify(95,'Avaliação da cabeça concluída: candidato separado.' if report['automatic_paint_acceptance'] else 'Avaliação da cabeça: correções recusadas ou sem evidência; modelo preservado.')
    return metadata


def run_cycle(folder,out):
    folder=Path(folder);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));masks=load_region_masks(folder/'diagnostics/regions')
    originals={file:hashlib.sha256((folder/file).read_bytes()).hexdigest() for file in [*(l['file'] for l in meta['lods']),'metadata.json']}
    report=dict(job=folder.name,geometry_changed=False,main_model_replaced=False,automatic_paint_acceptance=False,full_visual_acceptance=False,attempts=[],
        limitation='Local predicted masks, fixed-camera silhouette and appearance metrics. No general semantic critic, physical depth ground truth, or localized neural regeneration.')
    def save():
        report['source_assets_unchanged']=all(hashlib.sha256((folder/file).read_bytes()).hexdigest()==digest for file,digest in originals.items())
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    roles=('front','left','right','front_left','front_right');images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles}
    report['reference_contract']=head_reference_contract(images,masks,parts)
    mesh=load_paint_mesh(folder/'model.glb');rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);zup=mesh.copy();zup.apply_transform(rotation);views={}
    for role in roles:
        if role in meta['reference_cameras']:
            camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
        else:
            camera,matrix=fit_reference_camera(zup,images[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation;camera=camera.copy()
            for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],np.linalg.inv(rotation))[0].tolist()
        views[role]=(images[role],camera,matrix)
    region=HeadRegion({r:views[r] for r in ('front','left','right')},parts['detections'],region_masks=masks)
    chosen=region.mask(mesh.triangles_center);fraction=float(chosen.mean());head_valid=12<=chosen.sum() and fraction<.4
    report['geometry']=dict(status='inconclusive',head_face_fraction=fraction,duplicate_volume_confirmed=False,views={})
    paint={};rendered={};renderer=SurfaceRenderer(mesh)
    try:
        for role in roles:
            rgba=renderer.render(views[role][2],512);rendered[role]=Image.fromarray(np.uint8(np.clip(rgba,0,1)*255))
            if role in masks:paint[role]=head_image_metrics(images[role],rendered[role],masks[role],parts.get('landmarks',{}).get(role,{}).get('nose_box'))
    finally:renderer.close()
    report['baseline_paint']=paint
    if head_valid:
        head=mesh.submesh([chosen],append=True);renderer=SurfaceRenderer(head,clay=True)
        try:
            for role in roles:
                if role in masks:
                    alpha=renderer.render(views[role][2],512)[:,:,3]>.5;report['geometry']['views'][role]=shape_mask_metrics(masks[role],alpha)
        finally:renderer.close()
        severe=sum(v['silhouette_iou']<.35 for v in report['geometry']['views'].values())>=2
        report['geometry']['status']='failed_shape_gate' if severe else 'shape_review'
        report['geometry']['next_action']='regenerate_geometry_before_paint' if severe else 'isolated_paint_attempt_allowed; detailed shape still needs review'
    else:report['geometry']['reason']='Head-region hypothesis is empty or covers too much of the object; reacquire component evidence.'
    accepted=[];candidates={};selected=None
    if report['reference_contract']['accepted'] and head_valid and report['geometry']['status']!='failed_shape_gate':
        canonical={r:views[r] for r in ('front','left','right')};sampler=ReferenceSetSampler(mesh,canonical,precise_visibility=True)
        resolution=mesh.visual.material.baseColorTexture.width;pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution);occupied=pos[:,:,3]>.5;points=pos[occupied,:3];normals=norm[occupied,:3];normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        original=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1].copy();colors=original[occupied]/255;protected=np.rint(pos[occupied,3]-1)>0
        renderer=SurfaceRenderer(mesh)
        try:depth=renderer.render(views['front'][2],512,positions=True)
        finally:renderer.close()
        frontal_features=paint['front']['reference_features'];anchors=[]
        for feature in frontal_features:
            x,y=np.rint(feature['center']).astype(int)
            if depth[y,x,3]>.5:anchors.append(depth[y,x,:3])
        protection_anchors=[]
        renderer=SurfaceRenderer(mesh)
        try:
            for role in ('left','right'):
                features=[f for f in paint[role]['reference_features'] if f['aspect']>=1.5]
                if len(features)!=1:continue
                position=renderer.render(views[role][2],512,positions=True);x,y=np.rint(features[0]['center']).astype(int)
                if position[y,x,3]>.5:protection_anchors.append(position[y,x,:3])
        finally:renderer.close()
        options=[('canonical',.45),('canonical',.65)]
        if len(anchors)==2:options.extend([('eye_cleanup',.18),('eye_cleanup',.28)])
        options.append(('consensus',0))
        broad_region=HeadRegion({r:views[r] for r in ('front','left','right')},parts['detections'])
        consensus_sampler=ReferenceSetSampler(mesh,views,precise_visibility=True)
        for number,(method,threshold) in enumerate(options):
            if method=='canonical':result,changed,stats=canonical_head_layer(points,normals,colors,region,sampler,masks,threshold,protected)
            elif method=='consensus':result,changed,stats=consensus_eye_cleanup(points,normals,colors,broad_region,consensus_sampler,{r:v['reference_features'] for r,v in paint.items()},{r:v['features'] for r,v in paint.items()},protected)
            else:
                radius=np.linalg.norm(np.array(anchors[0])-anchors[1])*threshold
                result,changed,stats=anchored_eye_cleanup(points,normals,colors,region,anchors,radius,views['front'][2],parts['landmarks']['front']['nose_box'],protected,protection_anchors)
            stats.update(method=method,parameter=threshold)
            pixels=original.copy();values=pixels[occupied];values[changed]=np.uint8(np.clip(result[changed],0,1)*255+.5);pixels[occupied]=values
            destination=out/f'attempt-{number}.glb';replace_base_color_texture(folder/'model.glb',destination,Image.fromarray(pixels[::-1]));candidate=load_paint_mesh(destination);renderer=SurfaceRenderer(candidate);metrics={};previews={}
            try:
                for role in roles:
                    im=Image.fromarray(np.uint8(np.clip(renderer.render(views[role][2],512),0,1)*255));previews[role]=im
                    if role in masks:metrics[role]=head_image_metrics(images[role],im,masks[role],parts.get('landmarks',{}).get(role,{}).get('nose_box'))
            finally:renderer.close()
            decision=choose_head_repair(paint,metrics);record=dict(index=number,stats=stats,paint=metrics,decision=decision);report['attempts'].append(record);candidates[number]=previews
            if decision['accepted']:accepted.append((decision['rgb_after'],number))
            print('ATTEMPT',folder.name,number,decision,flush=True)
        if accepted:
            _,selected=min(accepted);report.update(automatic_paint_acceptance=True,selected_attempt=selected,decision='Candidate passed appearance gates; expose separately, require visual review.')
            selected_stats=report['attempts'][selected]['stats'];threshold=selected_stats['parameter'];(out/'candidate.glb').write_bytes((out/f'attempt-{selected}.glb').read_bytes())
            for level,lod in enumerate(meta['lods'][1:],1):
                geometry=load_paint_mesh(folder/lod['file']);res=geometry.visual.material.baseColorTexture.width;position,normal=rasterize_uv(geometry,geometry.faces,geometry.visual.uv,np.arange(len(geometry.vertices)),res);occ=position[:,:,3]>.5;p=position[occ,:3];n=normal[occ,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8);rgb=np.asarray(geometry.visual.material.baseColorTexture.convert('RGB'))[::-1].copy();color=rgb[occ]/255
                if selected_stats['method']=='canonical':result,changed,stats=canonical_head_layer(p,n,color,region,ReferenceSetSampler(geometry,canonical,precise_visibility=True),masks,threshold,np.rint(position[occ,3]-1)>0)
                elif selected_stats['method']=='consensus':result,changed,stats=consensus_eye_cleanup(p,n,color,broad_region,ReferenceSetSampler(geometry,views,precise_visibility=True),{r:v['reference_features'] for r,v in paint.items()},{r:v['features'] for r,v in paint.items()},np.rint(position[occ,3]-1)>0)
                else:result,changed,stats=anchored_eye_cleanup(p,n,color,region,anchors,selected_stats['eye_radius'],views['front'][2],parts['landmarks']['front']['nose_box'],np.rint(position[occ,3]-1)>0,protection_anchors)
                values=rgb[occ];values[changed]=np.uint8(np.clip(result[changed],0,1)*255+.5);rgb[occ]=values;replace_base_color_texture(folder/lod['file'],out/f'candidate-lod{level}.glb',Image.fromarray(rgb[::-1]));report.setdefault('lods',[]).append(dict(file=lod['file'],stats=stats))
        else:report['decision']='All paint attempts refused; control preserved.'
    else:report['decision']='Abstain from paint repair; insufficient shape/component/appearance evidence.'
    report['preview_attempt']=selected if selected is not None else (min(range(len(report['attempts'])),key=lambda i:report['attempts'][i]['decision'].get('rgb_after',999)) if report['attempts'] else None)
    preview=candidates.get(report['preview_attempt'],rendered)
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',19);canvas=Image.new('RGB',(1300,1210),'#151923');draw=ImageDraw.Draw(canvas)
    labels=['Referência','Mestre cinza','LOD cinza','Pintura anterior','Candidato · parcial' if selected is not None else 'Ensaio · não aprovado']
    for col,label in enumerate(labels):draw.text((col*260+4,10),label,font=font,fill='white')
    dense=trimesh.load(folder/'model-high.glb',force='mesh',process=False);greys=[SurfaceRenderer(dense,clay=True),SurfaceRenderer(mesh,clay=True)]
    try:
        for row,role in enumerate(('front','front_left','front_right','left')):
            detected=select_head(parts['detections'].get(role,[]))
            if detected is None:continue
            box=np.array(detected['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.4;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
            ims=[images[role]]+[Image.fromarray(np.uint8(np.clip(r.render(views[role][2],512),0,1)*255)) for r in greys]+[rendered[role],preview[role]]
            for col,image in enumerate(ims):
                tile=image.crop(crop).resize((250,250),Image.Resampling.NEAREST);bg=Image.new('RGB',(250,250),'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(col*260+5,60+row*280))
            draw.text((6,35+row*280),role,font=font,fill='white')
    finally:
        for r in greys:r.close()
    draw.text((8,1180),'Forma e pintura separadas; nenhuma reconstrução neural nova. Malhas e câmeras preservadas.',font=font,fill='white');canvas.save(out/'comparison.jpg',quality=95)
    report['matrices']={r:v[2].tolist() for r,v in views.items()};report['cameras']={r:v[1] for r,v in views.items()};save();print('DONE',folder.name,report['decision'],flush=True)
    return report


