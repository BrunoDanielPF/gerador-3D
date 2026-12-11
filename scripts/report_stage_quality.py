"""Curate completed E00 reports and actual renders for documentation."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.stage_quality import macro_metrics
from app.texturing import SurfaceRenderer
from app.asset_attributes import load_paint_mesh
from scripts.benchmark_stage_quality import CASES,ROLES,RESERVED,board,rgba_image


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact_weld_topology(mesh):
    vertices,remap=np.unique(mesh.vertices,axis=0,return_inverse=True)
    welded=trimesh.Trimesh(vertices,remap[mesh.faces],process=False)
    counts=np.bincount(welded.edges_unique_inverse)
    return dict(boundary_edges=int((counts==1).sum()),nonmanifold_edges=int((counts>2).sum()),
        maximum_incident_faces=int(counts.max()) if len(counts) else 0,
        closed_manifold=bool(welded.is_watertight),winding_consistent=bool(welded.is_winding_consistent),
        limitation='Exact-coordinate weld test; coincident closed parts can create nonmanifold contacts without open boundary edges.')


def validate_experiment(path):
    path=Path(path);manifest=json.loads((path/'manifest.json').read_text(encoding='utf-8'));reports=json.loads((path/'summary.json').read_text(encoding='utf-8'))
    if manifest.get('status')!='completed' or set(reports)!=set(CASES):raise ValueError('A completed four-case experiment is required.')
    for name,report in reports.items():
        if report.get('status')!='completed' or report.get('source')!=CASES[name] or not report.get('source_assets_unchanged'):raise ValueError('Incomplete or mismatched case.')
        if set(report.get('protocols',{}))!={'fixed','shared_reframed'}:raise ValueError('Both paired protocols are required.')
        for relative,digest in report['input_sha256'].items():
            if sha(ROOT/relative)!=digest:raise ValueError('Frozen input drifted: '+relative)
    for relative,digest in manifest['code_sha256'].items():
        if sha(ROOT/relative)!=digest:raise ValueError('Executed audit code differs from current source: '+relative)
    return manifest,reports


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('experiment',type=Path);p.add_argument('--output',type=Path,default=ROOT/'docs/images/stage-quality');p.add_argument('--report',type=Path,default=ROOT/'docs/experimentos/stage-quality-2026-12-11.json');args=p.parse_args()
    args.experiment=args.experiment.resolve()
    manifest,reports=validate_experiment(args.experiment);args.output.mkdir(parents=True,exist_ok=True);args.report.parent.mkdir(parents=True,exist_ok=True);sources={};curated={};rows=[]
    for name,report in reports.items():
        out=args.experiment/name;data=dict(source=report['source'],source_assets_unchanged=report['source_assets_unchanged'],input_sha256=report['input_sha256'],seconds=report['seconds'],master_stage=report['master_stage'],structural_path_changed=report['structural_path_changed'],head_evidence=report['head_evidence'],appearance_shared_coverage=report['appearance_shared_coverage'],stages={})
        metadata=json.loads((ROOT/'data/models'/report['source']/'metadata.json').read_text(encoding='utf-8'))
        data['appearance_sources']=dict(geometry_reference_count=metadata.get('geometry_reference_count'),texture_reference_count=metadata.get('texture_reference_count'),local_head_patch_roles=list(metadata.get('head_alignment',{}).get('patches',{})),
            caveat='Obliques are reserved from shared reframing only. Some can already condition the saved texture; these are known development cases.')
        data['source_report_sha256']=sha(out/'report.json')
        data['topology_findings']={}
        for stage,record in report['stages'].items():
            fixed=report['protocols']['fixed'][stage];refit=report['protocols']['shared_reframed'][stage]
            values=dict(triangles=record['triangles'],closed_after_exact_weld=record['closed_after_exact_weld'],normal_map=record['normal_map'],shape=fixed['shape_macro'],reserved_shape=fixed['reserved_shape_macro'],geometry_to_master=fixed['geometry_macro'],head_geometry_to_master=fixed['head_geometry_macro'],
                reframed_shape=refit['shape_macro'],reframed_reserved_shape=refit['reserved_shape_macro'],reframe=record['shared_reframe'])
            if stage.startswith('lod'):
                values.update(appearance=fixed['appearance_macro'],head_appearance=fixed['head_appearance_macro'],reserved_appearance=macro_metrics([fixed['views'][r]['appearance_shared'] for r in RESERVED]),paint_alpha_changed_pixels=sum(v['paint_alpha_changed_pixels'] for protocol in report['protocols'].values() for v in protocol[stage]['views'].values()))
            data['stages'][stage]=values
            if not record['closed_after_exact_weld'] and stage.startswith('lod'):
                filename={'lod0':'model.glb','lod1':'model-lod1.glb','lod2':'model-lod2.glb'}[stage]
                data['topology_findings'][stage]=exact_weld_topology(load_paint_mesh(ROOT/'data/models'/report['source']/filename))
            rows.append(dict(case=name,stage=stage,triangles=record['triangles'],fixed_iou=values['shape']['iou'],fixed_contour_px=values['shape']['contour_pixels'],reserved_contour_px=values['reserved_shape']['contour_pixels'],reframed_iou=values['reframed_shape']['iou'],reframed_reserved_contour_px=values['reframed_reserved_shape']['contour_pixels'],reframe_converged=record['shared_reframe']['optimizer_success'],visible_distance_mean_m=values['geometry_to_master']['mean_distance_m'],visible_distance_p95_m=values['geometry_to_master']['p95_distance_m'],normal_angle_deg=values['geometry_to_master']['mean_geometric_normal_angle_degrees'],shade_error=values['geometry_to_master']['shade_mae'],normal_mapped_shade_error=values['geometry_to_master']['normal_mapped_shade_mae'],head_distance_mean_m=values['head_geometry_to_master']['mean_distance_m'],head_shade_error=values['head_geometry_to_master']['shade_mae'],head_normal_mapped_shade_error=values['head_geometry_to_master']['normal_mapped_shade_mae'],appearance_rgb=values.get('appearance',{}).get('rgb_mae'),reserved_appearance_rgb=values.get('reserved_appearance',{}).get('rgb_mae'),head_appearance_rgb=values.get('head_appearance',{}).get('rgb_mae')))
        curated[name]=data
        for kind in ('overview','lods','head-detail','relief'):
            source=out/(kind+'.jpg')
            if not source.exists():continue
            filename=name+'-'+kind+'.webp';Image.open(source).save(args.output/filename,quality=90,method=6);sources[filename]=dict(source=str(source.relative_to(ROOT)).replace('\\','/'),sha256=sha(source),description='Actual paired GLB renders from the completed fixed-camera audit; no image synthesis.')
        if 'reduction_only' in report['stages']:
            folder=ROOT/'data/models'/report['source'];refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};images={k:{} for k in ('master','reduction_only','lod0','lod0_paint')}
            for stage in images:
                if stage=='reduction_only':mesh=trimesh.load(out/'reduction-only.glb',force='mesh',process=False)
                elif stage=='master':mesh=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
                else:mesh=load_paint_mesh(folder/'model.glb')
                renderer=SurfaceRenderer(mesh,clay=stage!='lod0_paint')
                try:
                    for role in ('front_left','left','back_right'):images[stage][role]=rgba_image(renderer.render(np.asarray(report['fixed_matrices'][role]),512))
                finally:renderer.close()
            source=out/'structural-ablation.jpg';board(source,[('master','Mestre'),('reduction_only','Reducao sem rodas'),('lod0','LOD 0 estrutural'),('lod0_paint','LOD 0 cor sem luz')],('front_left','left','back_right'),images,refs)
            filename=name+'-structural-ablation.webp';Image.open(source).save(args.output/filename,quality=90,method=6);sources[filename]=dict(source=str(source.relative_to(ROOT)).replace('\\','/'),sha256=sha(source),reduction_glb_sha256=sha(out/'reduction-only.glb'),description='Supplemental actual renders using the exact stored fixed matrices and experimental reduction-only GLB.')
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18);canvas=Image.new('RGB',(1200,1420),'#151923');draw=ImageDraw.Draw(canvas)
    for col,label in enumerate(('Referencia','Mestre cinza','LOD 0 cinza','LOD 0 cor sem luz')):draw.text((col*300+5,8),label,font=font,fill='white')
    for row,(name,label) in enumerate((('fisher','Pescador'),('cat','Gato'),('capy','Capivara'),('chest','Bau'))):
        report=reports[name];folder=ROOT/'data/models'/report['source'];out=args.experiment/name;draw.text((8,45+row*340),label+' | front_left',font=font,fill='white')
        files=[folder/'references/front_left.png',out/'master-front_left-gray.png',out/'lod0-front_left-gray.png',out/'lod0-front_left-paint.png']
        for col,path in enumerate(files):
            im=Image.open(path).convert('RGBA').resize((290,290));bg=Image.new('RGB',im.size,'#eee9df');bg.paste(im,mask=im.getchannel('A'));canvas.paste(bg,(col*300+5,73+row*340))
    filename='all-models.webp';canvas.save(args.output/filename,quality=91,method=6);sources[filename]=dict(description='Fixed front-left view in all four cases, from reference and stored audit passes.',reports={k:sha(args.experiment/k/'report.json') for k in reports})
    (args.output/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
    args.report.write_text(json.dumps(dict(experiment=manifest,curation_code_sha256=sha(__file__),cases=curated,applied_to_final_model=False,interpretation='Observed stage differences, not percentages of causal quality loss. No colored master baseline; appearance residual includes camera/reference mismatch.'),indent=2,allow_nan=False),encoding='utf-8')
    with args.report.with_suffix('.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(dict(cases=list(reports),rows=len(rows),images=len(sources),source_inputs_verified=True)))


if __name__=='__main__':main()
