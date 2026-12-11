"""Explicit head-bundle hypotheses; detection/coverage are not semantic truth."""
import numpy as np


def load_bundle_case(folder,case,source,workspace):
    import json,hashlib
    from pathlib import Path
    from PIL import Image
    folder=Path(folder);workspace=Path(workspace)
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'));report=json.loads((folder/case/'report.json').read_text(encoding='utf-8'))
    if manifest.get('status')!='completed' or not manifest.get('source_unchanged') or set(manifest.get('bundle_intent',[]))!={'head_core','ear','hat','fruit'} or report.get('source')!=source:raise ValueError('Completed matching head-bundle candidates required.')
    for path,digest in manifest['source_sha256'].items():
        if hashlib.sha256((workspace/path).read_bytes()).hexdigest()!=digest:raise ValueError('Bundle source drift.')
    masks={}
    allowed={'front','left','right','back','front_left','front_right','back_left','back_right'}
    for role,view in report['views'].items():
        if role not in allowed:raise ValueError('Unknown bundle view role.')
        if not view.get('accepted'):continue
        path=folder/case/'masks'/f'{role}.png'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=view['mask_sha256']:raise ValueError('Bundle mask drift.')
        masks[role]=np.asarray(Image.open(path).convert('L'))
    return masks,report


def accessory_candidate(item,head):
    label=item['label'].lower();kinds=[k for k,w in [('ear','ear'),('hat','hat'),('fruit','fruit'),('scarf','scarf'),('rod','rod')] if w in label]
    if len(kinds)!=1:return None
    b=np.asarray(item['box'],float);h=np.asarray(head,float)
    if b.shape!=(4,) or h.shape!=(4,) or not np.isfinite(b).all() or not np.isfinite(h).all() or not np.isfinite(item['score']) or item['score']<.25:return None
    w,height=h[2:]-h[:2];bw,bh=b[2:]-b[:2]
    if min(w,height,bw,bh)<=2:return None
    kind=kinds[0];ratio=bw*bh/(w*height);center=(b[:2]+b[2:])/2
    maximum=dict(ear=.45,hat=2.5,fruit=.6,scarf=2.,rod=2.)[kind]
    if not .002<ratio<maximum or not h[0]-w*.6<center[0]<h[2]+w*.6:return None
    if kind in ('hat','fruit') and center[1]>h[1]+height*.55:return None
    if kind=='ear' and not h[1]-height*.45<center[1]<h[1]+height*.8:return None
    if kind=='scarf' and center[1]<h[1]+height*.25:return None
    return dict(item,kind=kind,area_ratio=float(ratio))


def deduplicate_parts(items):
    kept=[]
    for item in sorted(items,key=lambda x:-x['score']):
        a=np.asarray(item['box']);area=np.prod(a[2:]-a[:2]);duplicate=False
        for other in kept:
            if other['kind']!=item['kind']:continue
            b=np.asarray(other['box']);intersection=np.prod(np.maximum(0,np.minimum(a[2:],b[2:])-np.maximum(a[:2],b[:2])))
            if intersection/max(1,area+np.prod(b[2:]-b[:2])-intersection)>.45:duplicate=True;break
        if not duplicate:kept.append(item)
    return kept


def compose_head_bundle(core,parts,alpha):
    alpha=np.asarray(alpha)>128;core=np.asarray(core,bool)
    if alpha.shape!=core.shape or core.ndim!=2:raise ValueError('Matching 2D masks required.')
    union=core&alpha;coverage=[];missing=[]
    for part in parts:
        if part['kind'] not in ('ear','hat','fruit'):continue
        mask=part.get('mask')
        if mask is None:missing.append(part['kind']);continue
        mask=np.asarray(mask,bool)
        if mask.shape!=core.shape:raise ValueError('Nonempty matching component mask required.')
        mask=mask&alpha
        if not mask.any():raise ValueError('Nonempty matching component mask required.')
        coverage.append(dict(kind=part['kind'],pixels=int(mask.sum()),core_coverage=float((mask&core).sum()/mask.sum())))
        union|=mask
    return union,dict(accepted=bool(core.sum()>=100 and not missing),core_pixels=int(core.sum()),bundle_pixels=int(union.sum()),components=coverage,missing_segmentations=missing,
        limitation='Coverage is relative to detected/SAM components, not independent semantic accuracy. Absent detections cannot certify completeness.')


def component_presence(rendered_alpha,components):
    from scipy.ndimage import binary_dilation
    alpha=np.asarray(rendered_alpha,bool)
    if alpha.ndim!=2:raise ValueError('A rendered alpha mask is required.')
    visible=binary_dilation(alpha,iterations=1);records=[]
    for component in components:
        if not component.get('accepted') or component.get('kind') not in ('ear','hat','fruit'):continue
        box=np.asarray(component['box'],float);point=(box[:2]+box[2:])/2
        if not np.isfinite(point).all() or np.any(point<0) or point[0]>=alpha.shape[1] or point[1]>=alpha.shape[0]:raise ValueError('Component observation outside the reference.')
        x,y=np.rint(point).astype(int);x=min(x,alpha.shape[1]-1);y=min(y,alpha.shape[0]-1)
        records.append(dict(kind=component['kind'],point=point.tolist(),covered=bool(visible[y,x])))
    return dict(points=records,total=len(records),covered=sum(r['covered'] for r in records),coverage=float(np.mean([r['covered'] for r in records])) if records else None,
        limitation='Necessary silhouette support at SAM-confirmed source component centers; not proof of semantic identity or complete 3D shape.')


def screen_component_support(observations):
    total=sum(v['total'] for v in observations);covered=sum(v['covered'] for v in observations)
    observed_views=sum(v['total']>0 for v in observations)
    return dict(accepted=bool(total and covered/total>=.9 and observed_views>=2),total=total,covered=covered,
        observed_views=observed_views,coverage=covered/total if total else None,semantic_approval=False)
