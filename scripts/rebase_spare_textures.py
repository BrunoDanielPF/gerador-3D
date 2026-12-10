"""Keep an experiment's paint while retaining the source GLB attribute buffers."""
import argparse,copy,hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from app.asset_attributes import load_paint_mesh,replace_base_color_texture


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--experiment',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    report=json.loads((args.experiment/'report.json').read_text());meta=json.loads((args.job/'metadata.json').read_text(encoding='utf-8'))
    if report['job']!=args.job.name or not report.get('applied'):raise ValueError('Matching completed paint experiment required.')
    args.output.mkdir(parents=True,exist_ok=False);validation=[]
    for level,lod in enumerate(meta['lods']):
        source=args.job/lod['file'];control=load_paint_mesh(source)
        for mode in ('masked','registered','component'):
            legacy=load_paint_mesh(args.experiment/f'{mode}-{level}.glb')
            if not np.array_equal(control.vertices,legacy.vertices) or not np.allclose(control.visual.uv,legacy.visual.uv,atol=1e-7,rtol=0):raise ValueError('Paint atlas differs from its source.')
            destination=args.output/f'{mode}-{level}.glb';replace_base_color_texture(source,destination,legacy.visual.material.baseColorTexture);candidate=load_paint_mesh(destination)
            for key in ('_PART_ID','_TANGENT'):
                if not np.array_equal(control.vertex_attributes.get(key),candidate.vertex_attributes.get(key)):raise ValueError('Attribute preservation failed.')
            if not np.array_equal(control.vertices,candidate.vertices) or not np.array_equal(control.visual.uv,candidate.visual.uv) or not np.array_equal(control.vertex_normals,candidate.vertex_normals):raise ValueError('Original geometry frames changed.')
        validation.append(dict(file=lod['file'],source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),geometry_uv_normals_part_ids_tangents_identical=True,
                               control_bytes=source.stat().st_size,candidate_bytes=(args.output/f'component-{level}.glb').stat().st_size))
    for name in ('masks','comparison-mobile.jpg','spare-region.png','estimated-body-source.png'):
        source=args.experiment/name
        if source.is_dir():shutil.copytree(source,args.output/name)
        elif source.exists():shutil.copyfile(source,args.output/name)
    report=copy.deepcopy(report);report.update(texture_only_export='Append-only PNG replacement; original attribute buffers retained',paint_reused_from=str(args.experiment),attribute_validation=validation)
    (args.output/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(validation,indent=2))


if __name__=='__main__':main()
