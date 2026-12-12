"""Paint the exact known source with its own views, eliminating geometry/pose error."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from scipy.ndimage import binary_erosion
from app.reference_views import ReferenceSetBaker
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--coherent',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    parent=json.loads((args.coherent/'manifest.json').read_text(encoding='utf-8'))
    if parent['status']!='completed':raise ValueError('Completed known-source study required.')
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(status='running',input_sha256={},code_sha256={p:sha(ROOT/p) for p in ('scripts/audit_known_surface_paint.py','app/reference_views.py','app/texturing.py')},
        geometry_error=False,camera_error=False,conditioning_roles=['front','left','back','right'],reserved_roles=['front_left','back_left','back_right','front_right'],
        texture_resolution=1024,variants=['raster_visibility','first_hit_visibility'],new_neural_inference=False,applied_to_production=False,
        limitation='Identity roundtrip with known mesh/cameras. Residual includes image sampling, coverage, occlusion and UV resampling; not independent real-world evaluation.')
    save(args.output/'manifest.json',manifest);summary={}
    controls=json.loads((args.coherent/'summary.json').read_text(encoding='utf-8'))
    for case,report in controls.items():
        source=args.coherent/case;out=args.output/case;out.mkdir()
        paths=[source/'source.glb',source/'report.json',*[source/'references'/f'{r}.png' for r in ROLES]]
        for path in paths:manifest['input_sha256'][str(path)]=sha(path)
        mesh=trimesh.load(source/'source.glb',force='mesh',process=False)
        # References already contain the true albedo. Only geometry is passed
        # to the baker, whose calibration proxy expects vertex colors.
        mesh.visual=trimesh.visual.ColorVisuals(mesh=mesh,vertex_colors=np.tile([180,180,180,255],(len(mesh.vertices),1)))
        refs={r:Image.open(source/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        matrices={r:np.asarray(c['matrix']) for r,c in report['cameras'].items()}
        views={r:(refs[r],report['cameras'][r]['camera'],matrices[r]) for r in manifest['conditioning_roles']}
        variants={};renders={};arrays={}
        for key,precise in [('raster_visibility',False),('first_hit_visibility',True)]:
            folder=out/key;folder.mkdir();baker=ReferenceSetBaker(mesh,views,1024,precise_visibility=precise)
            painted=baker(mesh,'model.glb',folder);painted.export(folder/'model.glb')
            renderer=SurfaceRenderer(painted);renders[key]={};arrays[key]={}
            try:
                for role in ROLES:
                    rgba=renderer.render(matrices[role],512);arrays[key][role]=rgba;renders[key][role]=rgba_image(rgba)
            finally:renderer.close()
            variants[key]=dict(stats=baker.last_stats,triangles_preserved=len(painted.faces)==len(mesh.faces))
        metrics={}
        for role in ROLES:
            expected=np.asarray(refs[role],float)/255
            mask=binary_erosion((expected[:,:,3]>.5)&(arrays['raster_visibility'][role][:,:,3]>.5)&(arrays['first_hit_visibility'][role][:,:,3]>.5),iterations=2)
            metrics[role]=dict(shared_pixels=int(mask.sum()),**{key:float(np.abs(image[role][mask,:3]-expected[mask,:3]).mean()) for key,image in arrays.items()})
        reserved=manifest['reserved_roles'];means={key:float(np.mean([metrics[r][key] for r in reserved])) for key in variants}
        result=dict(variants=variants,metrics=metrics,reserved_rgb_means=means,source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()),applied_to_final_model=False)
        summary[case]=result;save(out/'report.json',result);save(args.output/'summary.json',summary)
        board(out/'comparison.jpg',[('reference','Origem: albedo conhecido'),('raster_visibility','Mesma malha: raster'),('first_hit_visibility','Mesma malha: raios')],('front','front_left','back_right'),renders,refs)
        print(case,'EXACT SURFACE PAINT',means,flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
