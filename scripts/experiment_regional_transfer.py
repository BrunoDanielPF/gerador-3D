"""Evaluate small regional neural-prior displacements on complete masters."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.regional_transfer import transfer_region
from app.head_projection import HeadRegion
from app.region_masks import load_region_masks
from app.surface_anchors import deformation_quality
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False);summary={}
    for case,ident in CASES.items():
        out=args.output/case;out.mkdir();folder=ROOT/'data/models'/ident;baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'));report=dict(source=ident,attempts=[],applied_to_final_model=False)
        def save():
            report['source_unchanged']=all(hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==v for f,v in baseline['input_sha256'].items());(out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');summary[case]=report;(args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        regional=ROOT/'data/experiments/regional-head-v3'/case/'regional-head.glb'
        if not baseline['head_evidence']['valid'] or not regional.exists():report['reason']='No validated head identity/regional prior; abstain.';save();continue
        master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);target=trimesh.load(regional,force='mesh',process=False);refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};masks=load_region_masks(folder/'diagnostics/regions');matrices={r:np.asarray(m) for r,m in baseline['fixed_matrices'].items()};parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));views={r:(refs[r],baseline['baseline_camera_records'][r],matrices[r]) for r in ('front','left','right')};region=HeadRegion(views,parts['detections'],region_masks=masks);selected=region.mask(master.vertices);metrics={};images={}
        for name,mesh in [('master',master),('quarter',None),('half',None)]:
            if name!='master':
                mesh,stats=transfer_region(master,target,selected,.25 if name=='quarter' else .5);quality=deformation_quality(master,mesh);mesh.export(out/(name+'.glb'));report['attempts'].append(dict(name=name,stats=stats,quality=quality))
            metrics[name]={};images[name]={};renderer=SurfaceRenderer(mesh,clay=True)
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);global_metric=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5);entry=dict(global_shape=global_metric)
                    if role in masks:
                        yy,xx=np.nonzero(masks[role]>128);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(np.ptp(xx),np.ptp(yy))*1.6;x0,y0,x1,y1=np.clip(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int),0,512);entry['head_window']=silhouette_metrics(np.asarray(refs[role])[y0:y1,x0:x1,3]>128,rgba[y0:y1,x0:x1,3]>.5)
                    metrics[name][role]=entry;images[name][role]=rgba_image(rgba)
            finally:renderer.close()
        held=[r for r in RESERVED if 'head_window' in metrics['master'][r]]
        for attempt in report['attempts']:
            name=attempt['name'];before=float(np.mean([metrics['master'][r]['head_window']['contour_pixels'] for r in held]));after=float(np.mean([metrics[name][r]['head_window']['contour_pixels'] for r in held]));stable=all(metrics[name][r]['global_shape']['iou']>=metrics['master'][r]['global_shape']['iou']-.005 and metrics[name][r]['global_shape']['contour_pixels']<=metrics['master'][r]['global_shape']['contour_pixels']*1.05 for r in ROLES)
            regional_stable=all(metrics[name][r]['head_window']['iou']>=metrics['master'][r]['head_window']['iou']-.005 and metrics[name][r]['head_window']['contour_pixels']<=metrics['master'][r]['head_window']['contour_pixels']*1.05 for r in metrics['master'] if 'head_window' in metrics['master'][r])
            accepted=bool(len(held)>=2 and before-after>=max(.1,before*.03) and stable and regional_stable and attempt['quality']['accepted'] and attempt['stats']['outside_region_exact'])
            attempt['decision']=dict(accepted=accepted,reserved_head_before=before,reserved_head_after=after,global_stable=stable,regional_stable=regional_stable,global_promotion=False);print(case,name,attempt['decision'],flush=True)
        report['metrics']=metrics;report['reserved_roles']=held;report['regional_prior_sha256']=hashlib.sha256(regional.read_bytes()).hexdigest();board(out/'comparison.jpg',[('reference','Referencia'),('master','Mestre original'),('quarter','Transferencia 25%'),('half','Transferencia 50%')],[r for r in ('front','front_left','front_right') if r in masks],images,refs,masks);save()


if __name__=='__main__':run_exclusive(main)
