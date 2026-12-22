"""Production export integration on the previously evaluated kettle master."""
from benchmark_kettle import WORK, DEST, trimesh, json, verify_paths, sha, save
from app.models3d import Reconstruction
from app.turnaround import export_turnaround
from app.topology_lod import verify_export
from zipfile import ZipFile


def main():
    out=WORK/'game-option'
    out.mkdir(exist_ok=False)
    shape=json.loads((WORK/'shape.json').read_text())
    assert sha(WORK/'aligned.glb')==shape['aligned']
    assert all(sha(WORK/(r+'.png'))==h for r,h in shape['references'].items())
    mesh=trimesh.load(WORK/'aligned.glb',force='mesh',process=False)
    request=Reconstruction(asset_id='kettle',engine='hunyuan-mv',export_mode='game',
                           triangles=20000,coherent_parts=False,preserve_topology=True)
    metadata=export_turnaround(mesh,WORK,out,request.model_dump(),shape['stats'],notify=lambda i,msg:print(i,msg,flush=True))
    unpacked=out/'unpacked'
    with ZipFile(out/'godot-asset.zip') as archive:
        archive.extractall(unpacked)
    assert len(metadata['lods'])==3
    paths=[]
    for i,item in enumerate(metadata['lods']):
        path=unpacked/item['file']
        assert sha(path)==sha(out/item['file'])
        verify_export(mesh,path,request.triangles//(2**i))
        paths.append(path)
    verify_paths(paths,out/'godot')
    report=json.loads((out/'godot/report.json').read_text())
    report['input_sha256']={p.name:sha(p) for p in paths}
    report['package_sha256']=sha(out/'godot-asset.zip')
    report['validation']=[m['reduction_validation'] for m in metadata['lods']]
    save(DEST/'integrated.json',report)


if __name__=='__main__':
    main()
