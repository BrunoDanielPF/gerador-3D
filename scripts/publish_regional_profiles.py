"""Compare real dense Turbo/Standard regional outputs under identical source crops."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.region_bundle import load_bundle_case
from app.head_projection import project_pixels
from app.texturing import SurfaceRenderer
from app.semantic_tracks import evaluate_track
from app.surface_anchors import SurfaceAnchorFitter
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,board,rgba_image


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--standard',type=Path,required=True);p.add_argument('--turbo',type=Path,required=True);p.add_argument('--export-audit',type=Path,required=True);p.add_argument('--dense-uv',type=Path);args=p.parse_args()
    standard=json.loads((args.standard/'summary.json').read_text(encoding='utf-8'));turbo=json.loads((args.turbo/'summary.json').read_text(encoding='utf-8'))
    if set(standard)!=set(CASES) or set(turbo)!=set(CASES):raise ValueError('All four controls required.')
    out=ROOT/'docs/images/regional-profiles';out.mkdir(parents=True,exist_ok=True);raw=args.standard/'curation';raw.mkdir(exist_ok=True);sources={};cases={};evidence={}
    annotation_path=ROOT/'docs/annotations/head-landmarks-v1.json';annotations=json.loads(annotation_path.read_text(encoding='utf-8'));evidence[str(annotation_path.relative_to(ROOT))]=sha(annotation_path)
    def publish(source,name,description):
        Image.open(source).save(out/name,quality=94);sources[name]=dict(source=str(source),source_sha256=sha(source),published_sha256=sha(out/name),description=description)
    for case,ident in CASES.items():
        s,t=standard[case],turbo[case]
        if any(r['source']!=ident or not r['source_unchanged'] for r in (s,t)):raise ValueError('Changed source control.')
        folder=ROOT/'data/models'/ident;baseline_path=ROOT/'data/experiments/stage-quality-v4'/case/'report.json';baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
        evidence[str(baseline_path.relative_to(ROOT))]=sha(baseline_path)
        for path,digest in baseline['input_sha256'].items():
            if sha(ROOT/path)!=digest:raise ValueError('Frozen source drift.')
            evidence[path]=digest
        for path in (args.standard/case/'report.json',args.turbo/case/'report.json'):evidence[str(path)]=sha(path)
        masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        cases[case]=dict(source=ident,standard=s,turbo=t,adopted=False)
        if not s.get('decision'):
            if t.get('decision'):raise ValueError('Mismatched region contract.')
            cases[case]['reason']='Non-face control: no regional inference or fabricated face.';continue
        if s['conditioning_sha256']!=t['conditioning_sha256']:raise ValueError('Profile comparison changed crops.')
        for profile,record,path in [('standard',s,args.standard),('turbo',t,args.turbo)]:
            expected='hunyuan3d-dit-v2-mv'+('-turbo' if profile=='turbo' else '')
            if record['engine']['weights_subfolder']!=expected or record['engine']['shape_steps']!=(8 if profile=='turbo' else 30):raise ValueError('Unexpected inference profile.')
            for role,digest in record['conditioning_sha256'].items():
                crop=path/case/'conditioning'/f'{role}.png'
                if sha(crop)!=digest:raise ValueError('Conditioning input drift.')
                evidence[str(crop)]=digest
        old_t=trimesh.load(args.turbo/case/'old-head.glb',force='mesh',process=False);old_s=trimesh.load(args.standard/case/'old-head.glb',force='mesh',process=False)
        if not np.array_equal(old_s.faces,old_t.faces) or not np.allclose(old_s.vertices,old_t.vertices,atol=1e-7):raise ValueError('Control geometry/placement changed.')
        roles=s['heldout_roles']
        if roles!=t['heldout_roles']:raise ValueError('Different reserved views.')
        before=t['decision']['reserved_after_pixels'];after=s['decision']['reserved_after_pixels'];stable=all(s['metrics']['regional'][r]['iou']>=t['metrics']['regional'][r]['iou']-.005 and s['metrics']['regional'][r]['contour_pixels']<=t['metrics']['regional'][r]['contour_pixels']*1.05 for r in s['metrics']['regional'])
        cases[case]['profile_comparison']=dict(turbo_reserved_pixels=before,standard_reserved_pixels=after,relative_gain=(before-after)/before,all_views_stable=stable,
            contour_gain_passed=bool(before-after>=max(.2,before*.05) and stable),limitation='Two weight/step profiles, not an isolated step ablation or another architecture.')
        refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles};display={r:masks[r].copy() for r in roles};images={}
        for key,path in [('master',args.standard/case/'old-head.glb'),('turbo',args.turbo/case/'regional-head.glb'),('standard',args.standard/case/'regional-head.glb')]:
            evidence[str(path)]=sha(path);mesh=trimesh.load(path,force='mesh',process=False);renderer=SurfaceRenderer(mesh,clay=True);images[key]={}
            if key!='master':cases[case][key+'_triangles']=len(mesh.faces)
            try:
                for role in roles:
                    matrix=np.asarray(baseline['fixed_matrices'][role]);images[key][role]=rgba_image(renderer.render(matrix,512));xy=project_pixels(mesh.vertices,matrix);lo=np.clip(np.floor(xy.min(0)).astype(int),0,511);hi=np.clip(np.ceil(xy.max(0)).astype(int),0,511);display[role][lo[1]:hi[1]+1,lo[0]:hi[0]+1]=255
            finally:renderer.close()
            if key!='master':
                observed=annotations['cases'][case]['views'];fit_views={r:dict(matrix=np.asarray(baseline['fixed_matrices'][r]),position=baseline['baseline_camera_records'][r]['position'],scale=512) for r in observed}
                proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy()
                valid=proxy.nondegenerate_faces(height=1e-10);removed=int((~valid).sum());proxy.update_faces(valid);proxy.remove_unreferenced_vertices()
                fitter=SurfaceAnchorFitter(proxy,fit_views);tracks={}
                for label in observed['front']['points']:
                    training=[dict(role=r,pixel=v['points'][label]) for r,v in observed.items() if r in ('front','left','right') and label in v['points']]
                    reserved=[dict(role=r,pixel=v['points'][label]) for r,v in observed.items() if r in ('front_left','front_right') and label in v['points']]
                    tracks[label]=evaluate_track(fit_views,training,reserved,fitter,annotations['uncertainty_pixels'])
                errors=[e['pixels'] for track in tracks.values() for e in track.get('reserved_surface',[])]
                cases[case][key+'_surface_tracks']=dict(tracks=tracks,proxy_removed_degenerate_faces=removed,predicted_reserved_observations=len(errors),expected_reserved_observations=6,median_pixels=float(np.median(errors)) if errors else None,
                    validated_visible_tracks=sum(t['geometry_eligible'] for t in tracks.values()),limitation='8k surface-anchor proxy and assisted reference identities, not detection of existing mesh eye/nose relief. Missing surface fits remain missing, not zero error.')
        dest=raw/f'{case}.jpg';board(dest,[('reference','Referencia (entrada)'),('master','Regiao do mestre'),('turbo','Turbo: 8 passos'),('standard','Standard: 30 passos')],roles,images,refs,display)
        publish(dest,f'{case}.webp','Actual regional masters in the same frozen cameras and shared square crop; dense inference outputs, no game decimation.')
    # First reserved fisher view, shared crop, arranged for mobile.
    source=raw/'fisher.jpg';image=Image.open(source);mobile=Image.new('RGB',(600,650),'#151923');draw=ImageDraw.Draw(mobile);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
    for i,label in enumerate(('Referencia (entrada)','Regiao do mestre','Turbo: 8 passos','Standard: 30 passos')):
        x=i%2*300;y=i//2*325;draw.text((x+5,y+5),label,font=font,fill='white');mobile.paste(image.crop((i*300+5,74,i*300+295,364)),(x+5,y+30))
    dest=raw/'fisher-mobile.webp';mobile.save(dest,quality=94);publish(dest,'fisher-mobile.webp','Same reserved view/crop/scale rearranged into 2x2. No profile automatically adopted.')
    audit=json.loads((args.export_audit/'report.json').read_text(encoding='utf-8'))
    for path,digest in {**audit['input_sha256'],**audit['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Dense export audit drift: '+path)
    for r in audit['cases'].values():
        if sha(ROOT/r['artifact'])!=r['artifact_sha256'] or not r['source_unchanged'] or r['source_triangles']!=r['exported_triangles']:raise ValueError('Dense export did not preserve the control.')
    (ROOT/'docs/experimentos/faithful-export-2026-12-11.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    if args.dense_uv:
        uv=json.loads((args.dense_uv/'report.json').read_text(encoding='utf-8'))
        if uv['status']!='completed' or not uv['source_unchanged'] or not uv['package_verified']:raise ValueError('Dense UV smoke did not complete.')
        for path,digest in {**uv['input_sha256'],**uv['code_sha256'],uv['artifact']:uv['artifact_sha256']}.items():
            if sha(ROOT/path)!=digest:raise ValueError('Dense UV evidence drift.')
        (ROOT/'docs/experimentos/dense-uv-fisher-2026-12-11.json').write_text(json.dumps(uv,indent=2),encoding='utf-8')
        folder=ROOT/'data/models'/uv['source'];baseline=json.loads((ROOT/'data/experiments/stage-quality-v4/fisher/report.json').read_text(encoding='utf-8'));roles=('front_left','front_right')
        masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1','fisher',uv['source'],ROOT);refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles};images={}
        for key,path,clay in [('dense',args.dense_uv/'model-high.glb',True),('painted',args.dense_uv/'model.glb',False)]:
            evidence[str(path)]=sha(path);renderer=SurfaceRenderer(trimesh.load(path,force='mesh',process=False),clay=clay);images[key]={}
            try:
                for role in roles:images[key][role]=rgba_image(renderer.render(np.asarray(baseline['fixed_matrices'][role]),512))
            finally:renderer.close()
        dest=raw/'fisher-dense-uv.jpg';board(dest,[('reference','Referencia (entrada)'),('dense','Densa: 224.166 tris'),('painted','Mesma malha: UV')],roles,images,refs,masks)
        publish(dest,'fisher-dense-uv.webp','Actual full-density cached master, same geometry before/after basic UV bake. Not a claim of corrected face geometry or texture alignment.')
    result=dict(cases=cases,evidence_sha256=evidence,standard_new_inferences=3,turbo_source='Reused regional-bundle-v3 outputs; raw inferences from regional-bundle-v1.',
        code_snapshot_sha256={f:sha(ROOT/f) for f in ('app/geometry.py','app/head_crops.py','app/multiview_framing.py','scripts/experiment_regional_head.py')},code_snapshot_note='Publication-time snapshot; script remained unchanged during the Standard run, not an independent runtime attestation.',
        publication_code_sha256=sha(__file__),applied_to_final_model=False,visual_review='Actual profile comparisons inspected during development; numerical gains alone do not certify face geometry.')
    (ROOT/'docs/experimentos/regional-profiles-2026-12-11.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8');(out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
    print(json.dumps(dict(images=len(sources),cases={c:r.get('profile_comparison') for c,r in cases.items()})))


if __name__=='__main__':run_exclusive(main)
