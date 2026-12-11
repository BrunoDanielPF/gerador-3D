"""Choose observed sources by component; reserve the opposite oblique image."""
import argparse,hashlib,json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_dilation,binary_erosion,map_coordinates,distance_transform_edt
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.body_paint import artwork_guard
from app.component_sources import select_component_sources,infer_patch_components
from app.local_paint import surface_patches,recorded_paint_masks
from app.reference_views import ReferenceSetSampler
from app.texturing import rasterize_uv,pose_matrix
from app.generation_lock import run_exclusive


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--lateral-from',type=Path);p.add_argument('--patch-components',action='store_true');args=p.parse_args()
    source=ROOT/'data/models/58e682a2-907f-4925-98d4-373c755b190e';spare=ROOT/'data/experiments/spare-component-v8/capy';body=ROOT/'data/experiments/body-v7/capy'
    old=json.loads((spare/'report.json').read_text(encoding='utf-8'));raw=source/'model.glb';digest=hashlib.sha256(raw.read_bytes()).hexdigest()
    for role,value in old['reference_sha256'].items():
        if hashlib.sha256((source/'references'/f'{role}.png').read_bytes()).hexdigest()!=value:raise ValueError('Component references no longer match.')
    args.output.mkdir(parents=True,exist_ok=False);started=time.monotonic();mesh=load_paint_mesh(raw)
    texture=mesh.visual.material.baseColorTexture.convert('RGB');base=np.asarray(texture).copy();resolution=texture.width
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution,record_faces=True)
    positions,normals=positions[::-1],normals[::-1];occupied=positions[:,:,3]>.5
    points=positions[occupied,:3];n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
    face_ids=np.rint(normals[occupied,3]-1).astype(int);patches=surface_patches(mesh)[face_ids]
    diag=source/'diagnostics';conflict_image=np.asarray(Image.open(diag/'model-conflicts.png').convert('RGB'))
    observed,_,semantic=recorded_paint_masks(conflict_image,np.asarray(Image.open(diag/'model-head-sources.png').convert('RGB')),np.asarray(Image.open(diag/'model-wheel-paint-sources.png').convert('RGB')))
    protected=binary_dilation(semantic|artwork_guard(texture),iterations=2)
    protected|=~binary_erosion(occupied,iterations=2)
    recorded_conflict=(np.max(np.abs(conflict_image.astype(int)-[255,30,20]),axis=2)<=1)[occupied]
    refs={r:Image.open(source/'references'/f'{r}.png').convert('RGBA') for r in ('back','back_left','back_right')}
    masks={r:np.asarray(Image.open(spare/'masks'/f'{r}.png'))>128 for r in refs}
    panels={r:np.asarray(Image.open(body/'body-masks'/f'{r}.png'))>128 for r in refs}
    meta=json.loads((source/'metadata.json').read_text(encoding='utf-8'))
    if args.lateral_from:
        lateral=json.loads((args.lateral_from/'report.json').read_text(encoding='utf-8'))['capy']
        if not lateral['accepted'] or lateral['source']!=source.name:raise ValueError('Accepted matching lateral panels are required.')
        for role in ('left','right'):
            path=source/'references'/f'{role}.png'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=lateral['reference_sha256'][role]:raise ValueError('Lateral reference changed.')
            refs[role]=Image.open(path).convert('RGBA');masks[role]=np.zeros((512,512),bool);panels[role]=np.asarray(Image.open(args.lateral_from/'capy/masks'/f'{role}.png'))>128
    summary={}
    for fold,fitkey,training,heldout in [('left','fit',('back','back_left'),'back_right'),('right','reverse_fit',('back','back_right'),'back_left')]:
        fit=old[fitkey]
        if not fit['accepted'] or fit['training_roles']!=list(training):raise ValueError('A matching two-view volume hypothesis is required.')
        x,y,z,radius,width=fit['parameters'];radial=np.linalg.norm(points[:,:2]-[x,y],axis=1)/radius;depth=np.abs(points[:,2]-z)
        target=np.zeros(len(points),int)
        target[(radial>1.08)&(radial<1.8)&(depth<width*2)]=1
        target[(radial>.70)&(radial<.98)&(depth<width*.65)]=2
        if args.patch_components:target[(radial>.70)&(radial<1.4)&(depth<width*1.75)]=2
        roi=np.flatnonzero((target>0)&observed[occupied]&~protected[occupied]);print('FOLD',fold,'samples',len(roi),flush=True)
        source_roles=(*training,'left','right') if args.lateral_from else training
        views={}
        for role in source_roles:
            if role in old['cameras']:camera=old['cameras'][role];matrix=np.asarray(old['matrices'][role])
            else:camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
            views[role]=(refs[role],camera,matrix)
        sampler=ReferenceSetSampler(mesh,views,precise_visibility=True);colors=[];weights=[];classes=[];semantic_weights=[]
        for role,color,weight,facing in sampler.observations(points[roi],n[roi]):
            matrix=views[role][2];clip=np.c_[points[roi],np.ones(len(roi))]@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*[.5,-.5]+.5)*511
            wheel=map_coordinates(binary_erosion(masks[role],iterations=2).astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            panel=map_coordinates(panels[role].astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            labels=np.zeros(len(roi),int);labels[panel]=1;labels[wheel]=2
            source_art=map_coordinates(artwork_guard(refs[role]).astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=1)>.5
            # Dark rubber and contours are valid component evidence even when
            # they must not be copied as paint onto another surface.
            semantic_weights.append(weight.copy())
            weight[source_art]=0
            colors.append(color);weights.append(weight);classes.append(labels)
        colors,weights,classes=np.asarray(colors),np.asarray(weights),np.asarray(classes)
        inferred_records=[]
        if args.patch_components:target[roi],inferred_records=infer_patch_components(np.asarray(semantic_weights),classes,patches[roi])
        contradiction=np.any((weights>.0001)&(classes>0)&(classes!=target[roi][None,:]),axis=0)
        eligible=(recorded_conflict[roi]|contradiction)&(weights.max(0)>.02)
        np.savez_compressed(args.output/f'{fold}-observations.npz',colors=colors,weights=weights,semantic_weights=np.asarray(semantic_weights),classes=classes,target=target[roi],patches=patches[roi],eligible=eligible)
        print('EVIDENCE',fold,dict(eligible=int(eligible.sum()),visible=(weights>.0001).sum(1).tolist(),body=(classes==1).sum(1).tolist(),spare=(classes==2).sum(1).tolist(),conflicts=int(recorded_conflict[roi].sum())),flush=True)
        for mode,support in [('strict',2),('dominant',1)]:
            selected,stats=select_component_sources(colors,weights,classes,target[roi],patches[roi],eligible,np.zeros(len(roi),bool),minimum_support=support)
            chosen=selected>=0;selection=np.zeros_like(occupied);indices=np.flatnonzero(occupied);selection.flat[indices[roi[chosen]]]=True
            alpha=np.minimum(distance_transform_edt(selection)/2,1)[occupied][roi[chosen]]
            image=base.copy();old_colors=base[occupied][roi[chosen]].astype(float)/255
            proposed=colors[selected[chosen],np.flatnonzero(chosen)]
            image.reshape(-1,3)[indices[roi[chosen]]]=np.uint8(np.rint(np.clip(old_colors+alpha[:,None]*(proposed-old_colors),0,1)*255))
            changed=np.any(image!=base,axis=2)
            if changed[protected|~observed].any():raise RuntimeError('Protected or unobserved paint changed.')
            out=args.output/f'{fold}-{mode}';out.mkdir();paint=Image.fromarray(image);paint.save(out/'candidate-texture.png');replace_base_color_texture(raw,out/'candidate.glb',paint)
            regions=np.zeros_like(base);regions[observed]=[38,166,89];regions[protected]=[255,80,60];regions[changed]=[179,51,242]
            Image.fromarray(regions).save(out/'edit-mask.png');replace_base_color_texture(raw,out/'edit-regions.glb',Image.fromarray(regions))
            board=Image.new('RGB',(512*len(source_roles),540),'white');draw=ImageDraw.Draw(board)
            for col,role in enumerate(source_roles):
                rgb=np.asarray(refs[role].convert('RGB')).copy();rgb[panels[role]]=np.uint8(rgb[panels[role]]*.5+np.array([0,200,100])*.5);rgb[masks[role]]=np.uint8(rgb[masks[role]]*.5+np.array([180,50,240])*.5);board.paste(Image.fromarray(rgb),(col*512,25));draw.text((col*512+5,5),role,fill='black')
            board.save(out/'controls.jpg',quality=94)
            # The held-out mask is copied only for evaluation, never source selection.
            Image.fromarray(np.uint8(panels[heldout]|masks[heldout])*255).save(out/f'validation-{heldout}.png')
            report=dict(source=source.name,source_sha256=digest,source_unchanged=hashlib.sha256(raw.read_bytes()).hexdigest()==digest,
                paint_method='component-source',observed_paint_experiment_completed=True,neural_inference_completed=False,
                new_neural_inference_executed=False,conditioning_views=list(source_roles),validation_roles=[heldout],
                component_inference=inferred_records,volume_training_roles=list(training),
                shape_changed=False,uv_changed=False,applied_to_final_model=False,full_visual_acceptance=False,candidate_written=True,
                protected_pixels_unchanged=bool(np.array_equal(image[protected],base[protected])),unobserved_pixels_unchanged=bool(np.array_equal(image[~observed],base[~observed])),
                edited_texels=int(changed.sum()),source_selection=stats,texture_size=resolution,seconds=round(time.monotonic()-started,2),
                limitation='Approximate cached SAM masks and fitted spare volume; source images fixed, opposite oblique image excluded from selection. Known development case.')
            (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');summary[out.name]=report;print(out.name,'edited',report['edited_texels'],flush=True)
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__=='__main__':run_exclusive(main)
