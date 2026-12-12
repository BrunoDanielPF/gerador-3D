"""Frozen new procedural object: no tuning using its reconstruction results."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.coherent_control import known_cameras,reconstruct_control,fit_cardinal_frame,CARDINALS
from app.master_benchmark import outward_copy,metrics_summary,compare_geometry
from app.texturing import SurfaceRenderer
from app.stage_quality import silhouette_metrics
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def make_fixture():
    pieces=[]
    def box(extents,position,color):
        item=trimesh.creation.box(extents);item.apply_translation(position);item.visual.vertex_colors=(*color,255);pieces.append(item)
    blue=(45,130,185);dark=(30,40,55);orange=(245,155,40)
    box([.85,.75,.45],[0,.2,0],blue)
    box([.8,.55,.55],[0,.9,0],orange)
    for x in (-.22,.22):
        box([.14,.13,.035],[x,.96,.29],dark)
        box([.24,.45,.26],[x,-.4,0],blue)
        box([.32,.15,.4],[x,-.7,.08],dark)
    for x in (-.6,.6):box([.25,.6,.25],[x,.25,0],orange)
    box([.34,.08,.04],[0,.76,.3],dark)
    box([.18,.18,.04],[.19,.27,.245],orange)
    box([.35,.45,.18],[0,.25,-.29],dark)
    source=trimesh.util.concatenate(pieces);source.apply_translation(-source.bounds.mean(0));source.apply_scale(2/source.extents.max())
    return source


def freeze(output):
    output.mkdir(parents=True,exist_ok=False)
    target=make_fixture();target.export(output/'source.glb')
    protocol=dict(status='frozen_before_inference',source_sha256=sha(output/'source.glb'),
        fixture='New procedural robot, authored for reserved transfer test; not an independent real-world drawing.',
        code_sha256={p:sha(ROOT/p) for p in ('scripts/benchmark_reserved_robot.py','app/coherent_control.py','app/master_benchmark.py')},
        seed=12345,steps=8,resolution=256,framings=['native','preserve_canvas'],
        conditioning_roles=list(CARDINALS),reserved_roles=[r for r in ROLES if r not in CARDINALS],
        tuning_allowed=False,applied_to_production=False)
    save(output/'protocol.json',protocol)


def run(output):
    protocol=json.loads((output/'protocol.json').read_text(encoding='utf-8'))
    for path,digest in protocol['code_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Frozen code drift.')
    if sha(output/'source.glb')!=protocol['source_sha256']:raise ValueError('Reserved target drift.')
    target=trimesh.load(output/'source.glb',force='mesh',process=False);cameras=known_cameras(target)
    refs={};reference_dir=output/'references';reference_dir.mkdir();renderer=SurfaceRenderer(target)
    try:
        for role in ROLES:
            refs[role]=rgba_image(renderer.render(cameras[role][1],512));refs[role].save(reference_dir/f'{role}.png')
    finally:renderer.close()
    report=dict(status='running',protocol_sha256=sha(output/'protocol.json'),variants={},
        cameras={r:dict(camera=c[0],matrix=c[1].tolist()) for r,c in cameras.items()},
        reference_sha256={r:sha(reference_dir/f'{r}.png') for r in ROLES},new_procedural_case=True,independent_real_world_validation=False)
    save(output/'report.json',report);images={}
    for framing in protocol['framings']:
        mesh,stats=reconstruct_control({r:refs[r] for r in CARDINALS},framing,notify=lambda message:print('robot',framing,message,flush=True))
        mesh.export(output/f'{framing}-native.glb');oriented,winding=outward_copy(mesh)
        aligned,placement=fit_cardinal_frame(oriented,target,cameras,refs);aligned.export(output/f'{framing}-aligned.glb')
        renderer=SurfaceRenderer(aligned,clay=True);metrics={};images[framing]={}
        try:
            for role in ROLES:
                rgba=renderer.render(cameras[role][1],512);images[framing][role]=rgba_image(rgba)
                metrics[role]=silhouette_metrics(np.asarray(refs[role])[:,:,3]>128,rgba[:,:,3]>.5)
        finally:renderer.close()
        report['variants'][framing]=dict(stats=stats,winding=winding,placement=placement,metrics=metrics,
            reserved=metrics_summary(metrics,protocol['reserved_roles']))
        save(output/'report.json',report);print('robot',framing,report['variants'][framing]['reserved'],flush=True)
    report['comparison']=compare_geometry(report['variants']['native']['metrics'],report['variants']['preserve_canvas']['metrics'],protocol['reserved_roles'])
    report.update(status='completed',source_unchanged=sha(output/'source.glb')==protocol['source_sha256'],applied_to_production=False)
    save(output/'report.json',report)
    board(output/'comparison.jpg',[('reference','Origem 3D reservada'),('native','Recorte nativo'),('preserve_canvas','Tela fixa')],('front','front_left','back_right'),images,refs)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--freeze-only',action='store_true');args=parser.parse_args()
    if args.freeze_only:freeze(args.output)
    else:run_exclusive(lambda:run(args.output))
