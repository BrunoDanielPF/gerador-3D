"""Compare a paint-only candidate with fixed cameras and reserved face views."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh
from app.head_quality import head_image_metrics,choose_head_repair
from app.region_masks import load_region_masks
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('experiment',type=Path);args=p.parse_args();out=args.experiment
    report=json.loads((out/'report.json').read_text(encoding='utf-8'));source=ROOT/'data/models'/report['source']
    meta=json.loads((source/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((source/'parts.json').read_text(encoding='utf-8'));masks=load_region_masks(source/'diagnostics/regions')
    baseline=load_paint_mesh(source/'model.glb');candidate=load_paint_mesh(out/'candidate.glb')
    unchanged=all(np.array_equal(a,b) for a,b in [(baseline.vertices,candidate.vertices),(baseline.faces,candidate.faces),(baseline.visual.uv,candidate.visual.uv)])
    if not unchanged:raise ValueError('Paint experiment changed geometry or UVs.')
    roles=('front','left','right','front_left','front_right','back','back_left','back_right');metrics={};surface_metrics={};renders={};references={};matrices={};regional_metrics={}
    rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);zup=baseline.copy();zup.apply_transform(rotation)
    for role in roles:
        references[role]=Image.open(source/'references'/f'{role}.png').convert('RGBA')
        if role in meta['reference_cameras']:
            c=meta['reference_cameras'][role];matrices[role]=pose_matrix(c['position'],c['target'],(0,1,0),c['fov'])
        else:
            _,matrix=fit_reference_camera(zup,references[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrices[role]=matrix@rotation
    for name,mesh in [('control',baseline),('neural',candidate)]:
        renderer=SurfaceRenderer(mesh);metrics[name]={};surface_metrics[name]={};renders[name]={};regional_metrics[name]={}
        try:
            for role in roles:
                rgba=renderer.render(matrices[role],512);im=Image.fromarray(np.uint8(np.clip(rgba,0,1)*255));renders[name][role]=im
                if role in masks:metrics[name][role]=head_image_metrics(references[role],im,masks[role],parts.get('landmarks',{}).get(role,{}).get('nose_box'))
                ref=np.asarray(references[role]);region=(ref[:,:,3]>128)&(rgba[:,:,3]>.5)
                surface_metrics[name][role]=dict(rgb_mae=float(np.abs(ref[:,:,:3].astype(float)/255-np.asarray(im)[:,:,:3]/255)[region].mean()),pixels=int(region.sum()))
                validation=out/f'validation-{role}.png'
                if validation.exists():
                    heldout=np.asarray(Image.open(validation).convert('L'))>128
                    if heldout.shape!=region.shape:raise ValueError('Validation mask dimensions differ from the reference.')
                    selected=region&heldout
                    regional_metrics[name][role]=dict(rgb_mae=float(np.abs(ref[:,:,:3].astype(float)/255-np.asarray(im)[:,:,:3]/255)[selected].mean()) if selected.any() else 0.,pixels=int(selected.sum()))
        finally:renderer.close()
    assessment=choose_head_repair(metrics['control'],metrics['neural'],geometry_unchanged=unchanged)
    # This is only a narrow facial screen: body patterns and seams still require review.
    result=dict(metrics=metrics,surface_metrics=surface_metrics,face_screen=assessment,geometry_and_uv_unchanged=unchanged,applied_to_final_model=False,
                full_visual_acceptance=False,conditioning_views=report.get('conditioning_views',['front']),
                baseline_conditioning_views=['front','left','back','right'])
    if report.get('paint_method') in ('local','hybrid'):
        from app.neural_completion import assess_completion
        result['completion_screen']=assess_completion(report,surface_metrics,metrics)
    if report.get('paint_method')=='component-source':
        from app.component_sources import assess_component_repair
        result['regional_metrics']=regional_metrics
        result['component_screen']=assess_component_repair(report,surface_metrics,regional_metrics)
    (out/'evaluation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    canvas=Image.new('RGB',(1080,60+360*len(roles)),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    test_label={'component-source':'Componentes · teste','facial-observed':'Consenso facial · teste'}.get(report.get('paint_method'),'Pintura neural · teste')
    for col,label in enumerate(('Referência','Projeção · controle',test_label)):draw.text((5+col*360,10),label,font=font,fill='white')
    for row,role in enumerate(roles):
        for col,im in enumerate((references[role],renders['control'][role],renders['neural'][role])):
            tile=im.resize((350,350));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(5+col*360,60+row*360))
    canvas.save(out/'comparison.jpg',quality=95)
    zoom=Image.new('RGB',(1080,1140),'#151923');draw=ImageDraw.Draw(zoom)
    for col,label in enumerate(('Referência','Projeção · controle',test_label)):draw.text((5+col*360,10),label,font=font,fill='white')
    for row,role in enumerate(('front','front_left','front_right')):
        yy,xx=np.nonzero(np.asarray(masks[role])>128);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(np.ptp(xx),np.ptp(yy))*1.2
        crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
        for col,im in enumerate((references[role],renders['control'][role],renders['neural'][role])):
            tile=im.crop(crop).resize((350,350));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));zoom.paste(bg,(5+col*360,60+row*360))
    zoom.save(out/'head-comparison.jpg',quality=95);print(json.dumps(assessment))


if __name__=='__main__':main()
