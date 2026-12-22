"""Import actual study GLBs in Godot and verify surfaces, triangles and textures."""
import argparse,json,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import trimesh
from scripts.experiment_projective_bands import sha,save
from app.godot_delivery import write_godot_delivery

CHECKER='''extends SceneTree
func _initialize():
    call_deferred("verify_assets")

func verify_assets():
    var expected = JSON.parse_string(FileAccess.get_file_as_string("res://expected.json"))
    var rows = []
    var failed = false
    for item in expected:
        var packed = load(item.get("delivery_scene", item.path))
        var row = {"path": item.path, "loaded": packed is PackedScene, "triangles": 0, "textured_surfaces": 0, "vertex_colored_surfaces": 0, "meshes": 0}
        if packed is PackedScene:
            var instance = packed.instantiate()
            root.add_child(instance)
            await process_frame
            if instance.has_method("prepare_vertex_colors"):
                row.vertex_material_adaptations = instance.vertex_color_adaptations
            var nodes = [instance]
            while not nodes.is_empty():
                var node = nodes.pop_back()
                nodes.append_array(node.get_children())
                if node is MeshInstance3D and node.mesh != null:
                    row.meshes += 1
                    for surface in node.mesh.get_surface_count():
                        var arrays = node.mesh.surface_get_arrays(surface)
                        var indices = arrays[Mesh.ARRAY_INDEX]
                        row.triangles += int((indices.size() if indices != null and indices.size() > 0 else arrays[Mesh.ARRAY_VERTEX].size()) / 3)
                        var material = node.get_active_material(surface)
                        if material is BaseMaterial3D and material.albedo_texture != null:
                            row.textured_surfaces += 1
                        if material is BaseMaterial3D and material.vertex_color_use_as_albedo:
                            row.vertex_colored_surfaces += 1
            instance.queue_free()
            await process_frame
        row.passed = row.loaded and row.meshes > 0 and row.triangles == item.triangles and (not item.requires_texture or row.textured_surfaces > 0) and (not item.get("requires_vertex_colors", false) or row.vertex_colored_surfaces > 0)
        failed = failed or not row.passed
        rows.append(row)
    var file = FileAccess.open("res://verification.json", FileAccess.WRITE)
    file.store_string(JSON.stringify({"passed": not failed, "assets": rows}, "  "))
    file.close()
    quit(1 if failed else 0)
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--coherent',type=Path,required=True);parser.add_argument('--paint',type=Path,required=True);parser.add_argument('--reserved',type=Path,required=True);parser.add_argument('--canonical',type=Path,required=True);parser.add_argument('--identity',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    for folder in (args.coherent,args.paint,args.identity):
        report=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        if report['status']!='completed' or not report['source_unchanged']:raise ValueError('Completed experiments required.')
    if json.loads((args.reserved/'report.json').read_text(encoding='utf-8'))['status']!='completed':raise ValueError('Completed reserved case required.')
    if json.loads((args.canonical/'manifest.json').read_text(encoding='utf-8'))['status']!='completed':raise ValueError('Completed canonical audit required.')
    paths=sorted(args.coherent.glob('*/source.glb'))+sorted(args.coherent.glob('*/*-aligned.glb'))
    paths+=sorted(args.paint.glob('*/master/model.glb'))+sorted(args.paint.glob('*/master_transfer/model*.glb'))
    paths+=[args.reserved/'source.glb',args.reserved/'native-aligned.glb',args.reserved/'preserve_canvas-aligned.glb']
    paths+=sorted(args.canonical.glob('*/*-canonical.glb'))
    paths+=sorted(args.identity.glob('*/*/model.glb'))
    verify_paths(paths,args.output)


def verify_paths(paths,output):
    args=argparse.Namespace(output=output)
    args.output.mkdir(parents=True,exist_ok=False);assets=args.output/'assets';assets.mkdir();expected=[];inputs={}
    for i,path in enumerate(paths):
        destination=assets/f'asset-{i:02}.glb';shutil.copyfile(path,destination)
        mesh=trimesh.load(path,force='mesh',process=False)
        textured=mesh.visual.kind=='texture' and getattr(mesh.visual.material,'baseColorTexture',None) is not None
        item=dict(path='res://assets/'+destination.name,triangles=len(mesh.faces),requires_texture=textured,requires_vertex_colors=mesh.visual.kind=='vertex',source=str(path),delivery_sha256=sha(destination))
        if item['requires_vertex_colors']:
            prepared=args.output/'prepared'/destination.stem;prepared.mkdir(parents=True)
            shutil.copyfile(path,prepared/'model.glb');write_godot_delivery(prepared)
            item['delivery_scene']='res://prepared/'+destination.stem+'/model.tscn'
        expected.append(item)
        inputs[str(path)]=sha(path)
    save(args.output/'expected.json',expected)
    (args.output/'project.godot').write_text('config_version=5\n[application]\nconfig/name="Reconstruction study import check"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n',encoding='utf-8')
    (args.output/'verify.gd').write_text(CHECKER,encoding='utf-8')
    executable=shutil.which('godot_console') or shutil.which('godot_console.exe') or shutil.which('godot')
    if not executable:raise RuntimeError('Godot CLI unavailable.')
    version=subprocess.run([executable,'--version'],capture_output=True,text=True,check=True).stdout.strip()
    imported=subprocess.run([executable,'--headless','--path',str(args.output.resolve()),'--editor','--import','--quit'],capture_output=True,text=True,timeout=240)
    (args.output/'import.log').write_text(imported.stdout+imported.stderr,encoding='utf-8')
    checked=subprocess.run([executable,'--headless','--path',str(args.output.resolve()),'--script','res://verify.gd'],capture_output=True,text=True,timeout=120)
    (args.output/'verify.log').write_text(checked.stdout+checked.stderr,encoding='utf-8')
    verification=json.loads((args.output/'verification.json').read_text(encoding='utf-8')) if (args.output/'verification.json').exists() else {}
    runtime_errors=[line for line in (imported.stdout+imported.stderr+checked.stdout+checked.stderr).splitlines() if 'ERROR:' in line]
    report=dict(status='completed',engine_version=version,import_exit_code=imported.returncode,verify_exit_code=checked.returncode,
        passed=bool(imported.returncode==0 and checked.returncode==0 and verification.get('passed') and not runtime_errors),asset_count=len(expected),runtime_errors=runtime_errors,
        input_sha256=inputs,code_sha256={p:sha(ROOT/p) for p in ('scripts/verify_study_godot.py','app/godot_delivery.py')},verification=verification,
        delivery_material_adaptations=sum(e.get('vertex_material_adaptations',0) for e in verification.get('assets',[])),
        delivery_sha256={e['path']:e['delivery_sha256'] for e in expected},
        source_unchanged=all(sha(ROOT/p)==d for p,d in inputs.items()),
        limitation='Headless import and structural/material validation; no interactive gameplay, mobile/browser performance or visual-fidelity approval.')
    save(args.output/'report.json',report);print(json.dumps({k:v for k,v in report.items() if k not in ('verification','input_sha256','code_sha256','delivery_sha256')},indent=2),flush=True)
    if not report['passed']:raise RuntimeError('Godot asset validation failed; inspect experiment logs.')


if __name__=='__main__':main()
