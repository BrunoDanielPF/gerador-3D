"""Publish frozen joint-calibration measurements and actual unchanged-master renders."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.joint_pose_points import propagated_views
from app.head_projection import project_pixels
from app.head_crops import connected_upper_surface
from app.region_bundle import load_bundle_case
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,board,rgba_image


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--experiment',type=Path,required=True);args=p.parse_args()
    manifest=json.loads((args.experiment/'manifest.json').read_text(encoding='utf-8'));summary=json.loads((args.experiment/'summary.json').read_text(encoding='utf-8'))
    if manifest['status']!='completed' or not manifest['source_unchanged'] or set(summary)!=set(CASES):raise ValueError('Completed four-case experiment required.')
    if any(v.get('decision',{}).get('accepted',False) for r in summary.values() for v in r['variants'].values()):
        raise ValueError('This refused-variant gallery requires a separate review for passing candidates.')
    for path,digest in {**manifest['input_sha256'],**manifest['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Executed evidence drift: '+path)
    out=ROOT/'docs/images/joint-pose-points';out.mkdir(parents=True,exist_ok=True)
    raw=args.experiment/'curation';raw.mkdir(exist_ok=True);sources={};derived={}
    def publish(source,name,description):
        Image.open(source).save(out/name,quality=94)
        sources[name]=dict(source=str(source),source_sha256=sha(source),published_sha256=sha(out/name),description=description)
    for case,ident in CASES.items():
        r=summary[case]
        if r['source']!=ident or not r['source_unchanged']:raise ValueError('Changed original control.')
        if not r['variants']:
            publish(args.experiment/case/'comparison.jpg',f'{case}-comparison.webp','Non-face source and unchanged 3D control.')
            continue
        folder=ROOT/'data/models'/ident;masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        baseline=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'));extraction=json.loads((ROOT/'data/experiments/regional-bundle-v3'/case/'report.json').read_text(encoding='utf-8'))
        master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);head=connected_upper_surface(master,extraction['baseline_extraction']['plane_y'])
        roles=('front_left','front_right');refs={role:Image.open(folder/'references'/f'{role}.png').convert('RGBA') for role in roles};images={};display={role:masks[role].copy() for role in roles};derived[case]={}
        for name,v in r['variants'].items():
            views=propagated_views(baseline['baseline_camera_records'],v['fit']['parameters'],v['fit'].get('orbit_center'))
            derived[case][name]={role:dict(matrix=views[role]['matrix'].tolist(),camera=views[role]['camera']) for role in roles}
            images[name]={};renderer=SurfaceRenderer(master,clay=True)
            try:
                for role in roles:
                    images[name][role]=rgba_image(renderer.render(views[role]['matrix'],512))
                    xy=project_pixels(head.vertices,views[role]['matrix']);lo=np.clip(np.floor(xy.min(0)).astype(int),0,511);hi=np.clip(np.ceil(xy.max(0)).astype(int),0,511)
                    display[role][lo[1]:hi[1]+1,lo[0]:hi[0]+1]=255
            finally:renderer.close()
        # Same square crop per row includes head extents across all five poses.
        for orbit in ('head','scene'):
            dest=raw/f'{case}-{orbit}.jpg'
            board(dest,[('reference','Referencia (entrada)'),('fixed','Mestre: cameras fixas'),(orbit+'_points','Mesma malha: pontos'),(orbit+'_contour','Mesma malha: contorno')],roles,images,refs,display)
            publish(dest,f'{case}-{orbit}.webp','Actual dense master; only projection changes. Shared square crop includes union of head extents from all variants and source masks.')
        publish(args.experiment/case/'points.webp',f'{case}-points.webp','Original reference images with observed/predicted points; not generated geometry.')
    # Four columns of the first measured oblique, rearranged for phone reading.
    source=raw/'fisher-head.jpg';image=Image.open(source);mobile=Image.new('RGB',(600,680),'#151923');draw=ImageDraw.Draw(mobile);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
    draw.text((8,5),'Mesma geometria: somente projecoes de diagnostico',font=font,fill='white')
    for i,label in enumerate(('Referencia (entrada)','Cameras fixas','Ajuste por pontos: recusado','Pontos + contorno: recusado')):
        x=i%2*300;y=i//2*325+30;draw.text((x+5,y+5),label,font=font,fill='white');mobile.paste(image.crop((i*300+5,74,i*300+295,364)),(x+5,y+30))
    dest=raw/'fisher-mobile.webp';mobile.save(dest,quality=94);publish(dest,'fisher-mobile.webp','Same actual oblique/crop/scale reorganized into 2x2; geometry unchanged.')
    result=dict(manifest=manifest,cases=summary,derived_reserved_cameras=derived,report_sha256={str(args.experiment/c/'report.json'):sha(args.experiment/c/'report.json') for c in CASES},
        publication_code_sha256=sha(__file__),applied_to_final_model=False,visual_review='Actual master renders inspected during development. No variant meets point, contour and visibility criteria; no shape/fidelity gain established.')
    (ROOT/'docs/experimentos/joint-pose-points-2026-12-11.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8');(out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
    print(json.dumps(dict(cases=list(summary),images=len(sources),promoted=0)))


if __name__=='__main__':run_exclusive(main)
