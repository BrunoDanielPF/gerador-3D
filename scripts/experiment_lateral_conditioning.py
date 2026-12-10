"""Probe the geometry checkpoint's lateral slots without changing user view labels."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import trimesh,numpy as np
from PIL import Image
from app.geometry import clean_fragments,generate_hunyuan
from app.generation_lock import run_exclusive
from app.mesh import godot_transform

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--variant',choices=('swap-slots','no-laterals','shared-scale'),required=True)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=False)
    order={'front':'front','left':'right','back':'back','right':'left'} if a.variant=='swap-slots' else ({'front':'front','back':'back'} if a.variant=='no-laterals' else {k:k for k in ('front','left','back','right')})
    original=a.job/'model-high.glb'
    before=hashlib.sha256(original.read_bytes()).hexdigest()
    source={role:Image.open(a.job/'references'/f'{observed}.png').convert('RGBA') for role,observed in order.items()}
    cfg=json.loads((a.job/'metadata.json').read_text(encoding='utf-8'))
    extents=None
    if a.variant=='shared-scale':
        named=json.loads((a.job/'references'/'references.json').read_text(encoding='utf-8'))
        extents={}
        for row in named['views']:
            if row['role'] in order:
                x,y,xx,yy=row['foreground_bbox_in_cell'];extents[row['role']]=(xx-x,yy-y)
    raw,info=generate_hunyuan(source,cfg['geometry_engine']['shape_resolution'],cfg['geometry_engine']['shape_steps'],multiview=True,
                             notify=lambda m:print(m,flush=True),shared_scale_extents=extents)
    clean=clean_fragments(raw)
    clean.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    clean.apply_transform(godot_transform(clean,cfg['settings']['size_m']))
    clean.visual=trimesh.visual.ColorVisuals(mesh=clean,vertex_colors=np.tile([145,158,174,255],(len(clean.vertices),1)))
    path=a.output/'volume_sem_textura.glb'
    clean.export(path,include_normals=True)
    report={'source':a.job.name,'variant':a.variant,'slot_to_input':order,'engine':info,'triangles':len(clean.faces),
            'watertight':bool(clean.is_watertight),'connected_components':len(clean.split(only_watertight=False)),
            'source_sha256':before,'candidate_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'shared_scale_input_extents':extents,'labels_changed':False,'texture_or_lods_generated':False}
    assert before==hashlib.sha256(original.read_bytes()).hexdigest()
    (a.output/'relatorio.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)
if __name__=='__main__': run_exclusive(main)

