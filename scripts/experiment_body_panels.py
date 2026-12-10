"""Test observed body-panel sources around a spare without changing geometry."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from app.body_paint import segment_body_panels,observed_body_layer,artwork_guard
from app.components import confirm_spare_component
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.reference_views import ReferenceSetSampler
from app.texturing import rasterize_uv,SurfaceRenderer
from app.spare_paint import spare_membership
from app.generation_lock import run_exclusive

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--case',required=True);p.add_argument('--components',type=Path,required=True);p.add_argument('--body-detections',type=Path,required=True);p.add_argument('--spare-experiment',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--body-masks-from',type=Path);p.add_argument('--protect-artwork',action='store_true');p.add_argument('--alignment',type=Path);args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=False);folder=args.job
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));references={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ('back','back_left','back_right')}
    components=json.loads(args.components.read_text(encoding='utf-8'))['cases'][args.case]
    selection,confirmation=confirm_spare_component(components,{r:np.asarray(im)[:,:,3] for r,im in references.items()})
    files=[folder/lod['file'] for lod in meta['lods']];hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    report=dict(job=folder.name,case=args.case,applied=False,confirmation=confirmation,geometry_changed=False,visual_accepted=False)
    def save():
        report['source_assets_unchanged']=all(hashlib.sha256(f.read_bytes()).hexdigest()==hashes[f.name] for f in files)
        (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if selection is None:save();print('ABSTAIN',args.case,confirmation['reason'],flush=True);return
    old=json.loads((args.spare_experiment/'report.json').read_text(encoding='utf-8'))
    if any(hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest()!=old['reference_sha256'][r] for r in references):raise ValueError('Reference set mismatch.')
    masks={r:np.asarray(Image.open(args.spare_experiment/'masks'/f'{r}.png'))>128 for r in references}
    detections=json.loads(args.body_detections.read_text(encoding='utf-8'))['cases'][args.case]
    if args.body_masks_from:
        cached=json.loads((args.body_masks_from/'report.json').read_text(encoding='utf-8'))
        if cached['job']!=folder.name or cached['reference_sha256']!=old['reference_sha256']:raise ValueError('Body masks belong to another reference set.')
        import shutil
        shutil.copytree(args.body_masks_from/'body-masks',out/'body-masks');bodies={r:np.asarray(Image.open(out/'body-masks'/f'{r}.png'))>128 for r in references};segmentation=cached['body_segmentation']
    else:bodies,segmentation=segment_body_panels(references,detections,masks,out/'body-masks')
    report['body_segmentation']=segmentation
    canvas=Image.new('RGB',(1536,540),'#151923');draw=ImageDraw.Draw(canvas)
    for i,(role,im) in enumerate(references.items()):
        tile=np.array(im.convert('RGB'));mask=bodies.get(role,np.zeros((512,512),bool));tile[mask]=np.uint8(tile[mask]*.4+np.array([30,210,140])*.6);tile[masks[role]]=np.uint8(tile[masks[role]]*.45+np.array([190,60,240])*.55);canvas.paste(Image.fromarray(tile),(i*512,24));draw.text((i*512+10,5),role,fill='white')
    canvas.save(out/'body-masks.jpg',quality=95)
    if not segmentation['accepted']:save();print('ABSTAIN body masks',flush=True);return
    parameters=old['fit']['parameters'];matrices={r:np.asarray(old['matrices'][r]) for r in references};report['lods']=[]
    if args.alignment:
        from app.body_alignment import image_registration
        alignment=json.loads(args.alignment.read_text(encoding='utf-8'))
        if alignment['job']!=folder.name or alignment['reference_sha256']!=old['reference_sha256']:raise ValueError('Alignment belongs to another reference set.')
        if any(not np.allclose(alignment['matrices'][r],old['matrices'][r],rtol=1e-7,atol=1e-7) for r in references):raise ValueError('Alignment uses different baseline projection matrices.')
        applied=[]
        for fold in (alignment['forward'],alignment['reverse']):
            if fold['accepted']:
                role=fold['validation_role'];matrices[role]=image_registration(fold['parameters'],mirror=True)@matrices[role];applied.append(role)
        report['body_alignment']=dict(applied_roles=applied,fully_accepted=alignment['accepted'],source=str(args.alignment))
    views={r:(references[r],old['cameras'][r],matrices[r]) for r in references}
    for level,lod in enumerate(meta['lods']):
        source=args.spare_experiment/f'component-{level}.glb';mesh=load_paint_mesh(source);resolution=mesh.visual.material.baseColorTexture.width
        position,normal=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution);occupied=position[:,:,3]>.5;points=position[occupied,:3];normals=normal[occupied,:3];normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-8)
        pixels=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1].copy();colors=pixels[occupied]/255
        protected=(np.rint(position[occupied,3]-1)>0)|(spare_membership(points,normals,parameters)>0)
        guarded=artwork_guard(mesh.visual.material.baseColorTexture)[::-1][occupied] if args.protect_artwork else np.zeros(len(points),bool)
        protected|=guarded
        result,changed,stats=observed_body_layer(points,normals,colors,parameters,ReferenceSetSampler(mesh,views,precise_visibility=True),bodies,masks,protected,coherent_sources=args.protect_artwork)
        stats.update(artwork_guard_texels=int(guarded.sum()),artwork_unchanged=bool(np.array_equal(result[guarded],colors[guarded])))
        values=pixels[occupied];values[changed]=np.uint8(np.clip(result[changed],0,1)*255+.5);pixels[occupied]=values
        replace_base_color_texture(source,out/f'component-{level}.glb',Image.fromarray(pixels[::-1]));report['lods'].append(dict(file=lod['file'],triangles=len(mesh.faces),body_paint=stats));print('LOD',level,stats,flush=True)
    report.update(applied=any(v['body_paint']['two_view_body_texels'] for v in report['lods']),fit=old['fit'],cameras=old['cameras'],matrices=old['matrices'],components=old['components'],reference_sha256=old['reference_sha256'],segmentation=old['segmentation'],limitation='Only two agreeing visible panel sources are accepted. Large geometric/projection seams can remain; not promoted to default.')
    save()
    canvas=Image.new('RGB',(1080,1150),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21)
    for i,label in enumerate(('Referência','Estepe · controle v8','Carroceria · candidato')):draw.text((i*360+5,10),label,font=font,fill='white')
    renderers=[SurfaceRenderer(load_paint_mesh(args.spare_experiment/'component-0.glb')),SurfaceRenderer(load_paint_mesh(out/'component-0.glb'))]
    try:
        for row,role in enumerate(references):
            box=np.asarray(selection[role]['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
            images=[references[role]]+[Image.fromarray(np.uint8(np.clip(r.render(np.asarray(old['matrices'][role]),512),0,1)*255)) for r in renderers]
            for col,image in enumerate(images):
                image=image.crop(crop).resize((350,350),Image.Resampling.NEAREST);tile=Image.new('RGB',(350,350),'#eee9df');tile.paste(image,mask=image.getchannel('A'));canvas.paste(tile,(col*360+5,65+row*360))
    finally:
        for r in renderers:r.close()
    canvas.save(out/'comparison-mobile.jpg',quality=95)

if __name__=='__main__':run_exclusive(main)
