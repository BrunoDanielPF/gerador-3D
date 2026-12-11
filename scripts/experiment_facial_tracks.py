"""Original-camera feature tracks and observed-only duplicate-paint trials."""
import argparse,json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.facial_tracks import associate_feature,observed_feature_cleanup
from app.head_projection import HeadRegion,project_pixels
from app.head_quality import head_image_metrics,head_reference_contract
from app.region_masks import load_region_masks,closed_eye_features
from app.surface_anchors import SurfaceAnchorFitter
from app.reference_views import ReferenceSetSampler
from app.texturing import pose_matrix,fit_reference_camera,SurfaceRenderer,rasterize_uv
from app.turnaround import CANONICAL_AZIMUTHS
from app.generation_lock import run_exclusive

CASES=dict(capy='58e682a2-907f-4925-98d4-373c755b190e',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee',chest='ab425c5c-d447-4f1c-a1bb-5158c958e35c')


def in_features(pixel,features):
    result=np.zeros(len(pixel),bool)
    for f in features:
        b=np.asarray(f['box']);result|=np.all((pixel>=b[:2])&(pixel<=b[2:]),axis=1)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--allow-unanchored-color-trial',action='store_true');args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False);summary={}
    for case,ident in CASES.items():
        folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();original=folder/'model.glb';digest=hashlib.sha256(original.read_bytes()).hexdigest()
        report=dict(source=ident,source_sha256=digest,tracks={},paint_attempted=False,applied_to_final_model=False,geometry_changed=False,uv_changed=False)
        def save():
            report['source_unchanged']=hashlib.sha256(original.read_bytes()).hexdigest()==digest
            (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');summary[case]=report;(args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        if not (folder/'diagnostics/regions/regions.json').exists():report['reason']='No accepted target-head evidence; non-face control unchanged.';save();continue
        mesh=load_paint_mesh(original);meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));masks=load_region_masks(folder/'diagnostics/regions')
        roles=('front','left','right','front_left','front_right');images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles}
        report['reference_contract']=head_reference_contract(images,masks,parts);report['reference_sha256']={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in roles}
        views={};fit_views={};rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);zup=mesh.copy();zup.apply_transform(rotation)
        for role in roles:
            if role in meta['reference_cameras']:
                camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
            else:
                camera,matrix=fit_reference_camera(zup,images[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation;camera=camera.copy()
                for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],np.linalg.inv(rotation))[0].tolist()
            views[role]=(images[role],camera,matrix);fit_views[role]=dict(matrix=matrix,position=camera['position'],scale=512)
        region=HeadRegion(views,parts['detections'],region_masks=masks);chosen=region.mask(mesh.triangles_center)
        if report['reference_contract'].get('head_object_area',1)>.35 or chosen.sum()<12 or chosen.mean()>=.4:
            report['reason']='Head identity not supported; no automatic facial paint.';save();print(case,'ABSTAIN identity',flush=True);continue
        rendered={};baseline={};renderer=SurfaceRenderer(mesh)
        try:
            for role in roles:
                im=Image.fromarray(np.uint8(np.clip(renderer.render(views[role][2],512),0,1)*255));rendered[role]=im;baseline[role]=head_image_metrics(images[role],im,masks[role],parts.get('landmarks',{}).get(role,{}).get('nose_box'))
        finally:renderer.close()
        features={r:[f for f in closed_eye_features(images[r],masks[r],parts.get('landmarks',{}).get(r,{}).get('nose_box'),min_aspect=1) if f['contrast']>=.08] for r in roles}
        report['features']=features;report['baseline_paint']=baseline
        head=mesh.submesh([chosen],append=True);fitter=SurfaceAnchorFitter(head,fit_views)
        for side,heldout in [('left','front_left'),('right','front_right')]:
            report['tracks'][side]=associate_feature(fitter,features,('front',side),heldout)
        report['muzzle']=dict(method='Protected image regions, not a triangulated center.',boxes={r:parts.get('landmarks',{}).get(r,{}).get('nose_box') for r in roles},limitation='Muzzle-box centers move with viewpoint and are not fixed anatomical landmarks. Missing boxes protect the lower half of the head mask.')
        # Inspection board uses source images and explicit observed/predicted marks.
        font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18);board=Image.new('RGB',(1024,580),'#151923');draw=ImageDraw.Draw(board)
        draw.text((8,5),'Correspondencias: verde observado; vermelho previsto sem esta vista',font=font,fill='white')
        for col,(side,role) in enumerate([('left','front_left'),('right','front_right')]):
            tile=images[role].copy();painter=ImageDraw.Draw(tile)
            for feature in features[role]:painter.rectangle(feature['box'],outline='#40e699',width=2)
            track=report['tracks'][side]
            if 'validation' in track:
                x,y=track['validation']['predicted'];painter.ellipse((x-4,y-4,x+4,y+4),outline='#ff5046',width=2)
            bg=Image.new('RGB',(512,512),'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));board.paste(bg,(col*512,60));draw.text((col*512+8,32),role+' | '+str(track['accepted']),font=font,fill='white')
        board.save(out/'tracks.jpg',quality=94)
        if not report['reference_contract']['accepted']:
            report['reason']='Diagnostic tracks only: closed-eye paint contract unsupported; open eyes or beard require semantic evidence.';save();print(case,'ABSTAIN paint contract',flush=True);continue
        tracks_accepted=all(t['accepted'] for t in report['tracks'].values());report['tracks_accepted']=tracks_accepted
        if not tracks_accepted and not args.allow_unanchored_color_trial:
            report['reason']='Independent eye tracks did not both pass; duplicate removal refused.';save();print(case,'ABSTAIN tracks',[(k,v['reason']) for k,v in report['tracks'].items()],flush=True);continue
        if tracks_accepted and report['tracks']['left']['training_indices'][0]==report['tracks']['right']['training_indices'][0]:
            report['reason']='Both eye tracks selected the same frontal mark; identity ambiguous.';save();continue
        # Only the three canonical images supply replacement colors. Obliques
        # validate tracks and appearance, never supply replacement paint.
        resolution=mesh.visual.material.baseColorTexture.width;pos,norm=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution);occ=pos[:,:,3]>.5;points=pos[occ,:3];normals=norm[occ,:3];normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        texture=np.array(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1].copy();colors=texture[occ]/255;eligible=region.mask(points)&(np.rint(pos[occ,3]-1)==0)
        ids=np.flatnonzero(eligible);sampler=ReferenceSetSampler(mesh,{r:views[r] for r in ('front','left','right')},precise_visibility=True)
        samples=[];weights=[];expected=[];muzzle=[];suspected=[]
        for role,color,weight,facing in sampler.observations(points[ids],normals[ids]):
            pixel=project_pixels(points[ids],views[role][2]);samples.append(color);weights.append(weight);expected.append(in_features(pixel,features[role]));suspected.append(in_features(pixel,baseline[role]['features']))
            box=report['muzzle']['boxes'][role]
            if box is not None:muzzle.append(in_features(pixel,[dict(box=box)]))
            else:
                yy,xx=np.nonzero(np.asarray(masks[role])>128);muzzle.append(pixel[:,1]>=yy.min()+(yy.max()-yy.min())*.5)
        result,changed,stats=observed_feature_cleanup(colors[ids],samples,weights,expected,muzzle,suspected,np.ones(len(ids),bool));values=texture[occ];values[ids[changed]]=np.uint8(np.rint(result[changed]*255));texture[occ]=values
        replace_base_color_texture(original,out/'candidate.glb',Image.fromarray(texture[::-1]));report.update(paint_attempted=True,paint_method='facial-observed',conditioning_views=['front','left','right'],validation_roles=['front_left','front_right'],unanchored_color_trial=not tracks_accepted,automatic_paint_acceptance=False,edited_texels=int(changed.sum()),paint_stats=stats,reason='Observed-only isolated trial; failed tracks prohibit automatic promotion.' if not tracks_accepted else 'Observed-only candidate requires independent appearance evaluation.',protected_outside_head_unchanged=bool(np.array_equal(texture[occ][~eligible],np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1][occ][~eligible])))
        save();print(case,'PAINT',int(changed.sum()),flush=True)


if __name__=='__main__':run_exclusive(main)
