"""Rebake a frozen native surface with two UV methods and one sparse PBR field."""
import argparse,hashlib,json,os,struct,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from app.asset_attributes import load_paint_mesh
from app.sparse_appearance import read_native_post,gltf_to_native
from scripts.experiment_projective_bands import sha,save


def surface_signature(mesh):
    triangles=np.asarray(mesh.vertices[mesh.faces],dtype='<f4');order=np.lexsort((triangles[:,:,2],triangles[:,:,1],triangles[:,:,0]),axis=1);triangles=np.take_along_axis(triangles,order[:,:,None],axis=1).reshape(-1,9);order=np.lexsort(triangles.T[::-1]);return hashlib.sha256(triangles[order].tobytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--pilot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    pilot=json.loads((args.pilot/'report.json').read_text())
    for name in ('model.glb','raw.post'):
        if sha(args.pilot/name)!=pilot['output_sha256'][name]:raise ValueError('Original native output drift.')
    _,field=read_native_post(args.pilot/'raw.post');mesh=load_paint_mesh(args.pilot/'model.glb');vertices,remap=np.unique(np.asarray(mesh.vertices,dtype='<f4'),axis=0,return_inverse=True);vertices=gltf_to_native(vertices).astype('<f4');faces=remap[mesh.faces].astype('<i4');frozen=out/'frozen.post'
    with frozen.open('wb') as file:
        file.write(struct.pack('<4i',len(vertices),len(faces),len(field.coords),field.resolution))
        for array in (vertices,faces,field.coords.astype('<i4'),field.values.astype('<f4')):file.write(array.tobytes())
    executable=ROOT/'vendor/trellis-cpp-build-v1/post-replay.exe';build_root=executable.parent
    input_paths=[args.pilot/'model.glb',args.pilot/'raw.post',frozen,executable,*sorted(build_root.glob('ggml*.dll')),ROOT/'vendor/trellis-cpp/src/post_replay.cpp',ROOT/'vendor/trellis-cpp/src/uv_bake.cpp']
    manifest=dict(status='running',input_sha256={str(p):sha(p) for p in input_paths},code_sha256={'scripts/experiment_frozen_native_uv.py':sha(Path(__file__))},atlas=1024,surface_signature=surface_signature(mesh),new_neural_inferences=0,applied_to_production=False,
        limitation='Box/xatlas on identical final geometry, same field and replay sampler. Original native UV used a different BVH guide, so it is not an isolated layout baseline. Normals/material serialization can differ; this test certifies triangle surface identity and unlit appearance, not byte-identical normals.')
    save(out/'manifest.json',manifest);summary={}
    for method in ('box','xatlas'):
        target=out/f'{method}.glb';argv=[str(executable),str(frozen),str(target),'--atlas','1024','--decim','0','--no-weld','--no-fill','--no-remesh','--keep-components']
        if method=='box':argv.append('--box-uv')
        started=time.monotonic();print(method,'FROZEN REBAKE',flush=True)
        with (out/f'{method}.log').open('w',encoding='utf-8') as log:
            result=subprocess.run(argv,cwd=out,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
        if result.returncode!=0:raise RuntimeError(f'{method} rebake failed: {result.returncode}')
        generated=load_paint_mesh(target);signature=surface_signature(generated)
        if signature!=manifest['surface_signature']:raise ValueError('UV experiment changed the triangle surface.')
        summary[method]=dict(seconds=round(time.monotonic()-started,2),triangles=len(generated.faces),surface_exact=True,sha256=sha(target),argv=argv);save(out/'summary.json',summary);print(method,summary[method]['seconds'],'seconds; surface exact',flush=True)
    manifest.update(status='completed',source_unchanged=all(sha(ROOT/p)==d for p,d in manifest['input_sha256'].items()));save(out/'manifest.json',manifest)


if __name__=='__main__':main()
