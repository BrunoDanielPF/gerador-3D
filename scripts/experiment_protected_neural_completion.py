"""Compare local and neural-assisted estimates without changing observed paint."""
import argparse,hashlib,json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation,binary_erosion,distance_transform_edt
from app.asset_attributes import load_paint_mesh,replace_base_color_texture
from app.local_paint import recorded_paint_masks
from app.neural_completion import calibrated_completion
from app.texturing import rasterize_uv


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('experiment',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    prior=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'))
    source=ROOT/'data/models'/prior['source'];raw=source/'model.glb';digest=hashlib.sha256(raw.read_bytes()).hexdigest()
    if digest!=prior['source_sha256'] or not prior.get('candidate_written'):raise ValueError('A matching frozen paint input is required.')
    args.output.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    mesh=load_paint_mesh(raw);base=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB')).copy();height,width=base.shape[:2]
    neural=np.asarray(Image.open(args.experiment/'candidate-texture.png').convert('RGB'))
    if base.shape!=neural.shape or height!=width:raise ValueError('Match original UV texture resolution before composing.')
    diag=source/'diagnostics'
    observed,unobserved,protected=recorded_paint_masks(np.asarray(Image.open(diag/'model-conflicts.png').convert('RGB')),
        np.asarray(Image.open(diag/'model-head-sources.png').convert('RGB')),np.asarray(Image.open(diag/'model-wheel-paint-sources.png').convert('RGB')))
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),width,record_faces=True)
    positions,normals=positions[::-1],normals[::-1];occupied=positions[:,:,3]>.5
    trust=np.asarray(Image.open(args.experiment/'trust-mask.png'))>128
    if trust.shape!=occupied.shape or observed.shape!=occupied.shape:raise ValueError('Provenance and UV dimensions differ.')
    semantic_protection=protected.copy()
    protected=binary_dilation(observed|protected,iterations=3)
    prior_rgb=np.uint8(np.array([.65,.42,.22])*255)
    fallback_like=np.max(np.abs(base.astype(int)-prior_rgb.astype(int)),axis=2)<=1
    eligible=unobserved&~protected&fallback_like&trust&binary_erosion(occupied,iterations=3)
    points=positions[occupied,:3];normal=normals[occupied,:3];normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8)
    face_ids=np.rint(normals[occupied,3]-1).astype(int)
    # Head/wheel pixels are excluded, but the boundary dilation is not an anchor
    # exclusion: otherwise every observed pixel would be removed by construction.
    anchors=observed[occupied]&trust[occupied]&~semantic_protection[occupied]
    colors=base[occupied].astype(float)/255;neural_colors=neural[occupied].astype(float)/255
    summary={}
    for radius in (.01,.02):
        local,hybrid,selected,stats=calibrated_completion(mesh,points,normal,colors,neural_colors,anchors,eligible[occupied],face_ids,radius_fraction=radius)
        selection=np.zeros_like(occupied);selection[occupied]=selected
        feather=np.minimum(distance_transform_edt(selection)/3,1)[occupied]
        for name,proposal in [('local',local),('hybrid',hybrid)]:
            tag=f'{name}-{round(radius*100):02}';out=args.output/tag;out.mkdir()
            texture=base.copy();changed=selected
            values=colors[changed]+feather[changed,None]*(proposal[changed]-colors[changed])
            texture[selection]=np.uint8(np.rint(np.clip(values,0,1)*255))
            image=Image.fromarray(texture);image.save(out/'candidate-texture.png');replace_base_color_texture(raw,out/'candidate.glb',image)
            actual=np.any(texture!=base,axis=2)
            if actual[observed|protected|~eligible].any():raise RuntimeError('Observed/protected paint was modified.')
            diagnostic=np.zeros_like(base);diagnostic[observed]=[38,166,89];diagnostic[semantic_protection]=[255,80,60];diagnostic[actual]=[179,51,242]
            Image.fromarray(diagnostic).save(out/'edit-mask.png');shutil.copyfile(args.experiment/'controls.jpg',out/'controls.jpg')
            replace_base_color_texture(raw,out/'edit-regions.glb',Image.fromarray(diagnostic))
            report=dict(prior);report.update(paint_method=name,completion=stats,edited_texels=int(actual.sum()),
                occupied_texels=int(occupied.sum()),observed_pixels_unchanged=bool(np.array_equal(texture[observed],base[observed])),
                protected_pixels_unchanged=bool(np.array_equal(texture[protected],base[protected])),
                outside_eligible_pixels_unchanged=bool(np.array_equal(texture[~eligible],base[~eligible])),
                neural_inference_reused=True,new_neural_inference_executed=False,prior_neural_paint_seconds=prior.get('prior_neural_paint_seconds'),
                neural_paint_seconds=0,source_unchanged=hashlib.sha256(raw.read_bytes()).hexdigest()==digest,seconds=round(time.monotonic()-start,2),
                limitation='Development experiment. Local and hybrid use the same eligible footprint, including the neural contradiction guard. No animation or head-shape correction.')
            # These GPU peaks belong to the earlier bake, not this CPU estimate.
            report['prior_bake_peak_allocated_mb']=report.pop('peak_allocated_mb',None)
            report['prior_bake_peak_reserved_mb']=report.pop('peak_reserved_mb',None)
            report['gpu_memory_measured_for_completion']=False
            report['neural_texture_sha256']=hashlib.sha256((args.experiment/'candidate-texture.png').read_bytes()).hexdigest()
            (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');summary[tag]=report
            print(tag,'edited',report['edited_texels'],flush=True)
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__=='__main__':main()
