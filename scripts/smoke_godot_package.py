"""Export through the real pipeline, extract its ZIP and load its supplied Godot scene."""
import argparse,json,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from app.mesh import export_asset
from scripts.verify_study_godot import CHECKER
from scripts.experiment_projective_bands import sha,save


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    source=trimesh.load(args.source,force='mesh',process=False);source.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    exported=args.output/'export';metadata=export_asset(source,exported,100,2.,False,settings=dict(export_mode='faithful'))
    project=args.output/'project';project.mkdir()
    with zipfile.ZipFile(exported/'godot-asset.zip') as package:
        raw_unchanged=package.read('model.glb')==(exported/'model.glb').read_bytes()
        package.extractall(project)
    (project/'project.godot').write_text('config_version=5\n[application]\nconfig/name="Real package validation"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n',encoding='utf-8')
    save(project/'expected.json',[dict(path='res://model.glb',delivery_scene='res://'+metadata['godot_scene'],triangles=len(source.faces),requires_texture=False,requires_vertex_colors=True)])
    (project/'verify.gd').write_text(CHECKER,encoding='utf-8');executable=shutil.which('godot_console.exe') or shutil.which('godot')
    outcomes=[]
    for label,arguments in [('import',['--editor','--import','--quit']),('scene',['--script','res://verify.gd'])]:
        result=subprocess.run([executable,'--headless','--path',str(project.resolve()),*arguments],capture_output=True,text=True,timeout=120)
        log=result.stdout+result.stderr;(args.output/f'{label}.log').write_text(log,encoding='utf-8')
        outcomes.append(dict(stage=label,exit_code=result.returncode,errors=[line for line in log.splitlines() if 'ERROR:' in line]))
    verified=json.loads((project/'verification.json').read_text(encoding='utf-8'))
    report=dict(status='completed',passed=bool(raw_unchanged and verified['passed'] and all(o['exit_code']==0 and not o['errors'] for o in outcomes)),
        glb_bytes_preserved_in_package=raw_unchanged,triangles=len(source.faces),engine_checks=verified,outcomes=outcomes,
        source_sha256=sha(args.source),source=str(args.source),package_sha256=sha(exported/'godot-asset.zip'),
        code_sha256={p:sha(ROOT/p) for p in ('app/mesh.py','app/godot_delivery.py','scripts/smoke_godot_package.py','scripts/verify_study_godot.py')},
        limitation='Production package and vertex-color material activation verified headlessly; no visual/gameplay or mobile performance approval.')
    save(args.output/'report.json',report);print(json.dumps(report,indent=2),flush=True)
    if not report['passed']:raise RuntimeError('Real Godot package verification failed.')


if __name__=='__main__':main()
