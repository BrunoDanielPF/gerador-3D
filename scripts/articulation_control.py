"""Untuned controls for reference-space component proposals."""
from study_articulation import OUT, ROOT, observe
from app.rigid_parts import known_cameras, SurfaceRenderer, digest, prepare
from app.semantic_generation import initial_parts
import numpy as np
import trimesh,json
from PIL import Image


def fixture(openable):
    shell = trimesh.creation.box([2,1.1,1.04])
    shell.apply_translation([0,.55,0])
    shell = shell.subdivide()
    u,v = np.meshgrid(np.arange(512),np.arange(512))
    image = np.zeros((512,512,3),dtype=np.uint8)
    if openable:
        image[:]=[126,64,34]
        image[(v//41)%2==1]=[146,79,43]
        image[(abs(u-74)<16)|(abs(u-438)<16)| (v<20)|(v>490)]=[224,164,54]
        image[abs(v-211)<7]=[37,22,13]
        image[(abs(u-256)<39)&(abs(v-211)<46)]=[237,183,71]
        image[(u-256)**2+(v-211)**2<130]=[42,27,18]
    else:
        image[:]=[57,122,174]
        image[abs(u-256)<48]=[246,190,130]
    uv=np.column_stack([shell.vertices[:,0]/2+.5,shell.vertices[:,1]/1.1])
    shell.visual = trimesh.visual.TextureVisuals(uv=uv,material=trimesh.visual.material.PBRMaterial(
        baseColorTexture=Image.fromarray(image)))
    return shell


def run():
    root=OUT/'holdout'
    root.mkdir(exist_ok=False)
    paths=[]
    for name in ['coffer','block','robot']:
        d=root/name
        d.mkdir()
        if name=='robot':
            ref=ROOT/'data/experiments/reserved-robot-v1/references'
        else:
            ref=d
            mesh=fixture(name=='coffer')
            mesh.export(d/'source.glb')
            renderer=SurfaceRenderer(mesh)
            try:
                for role,(_,matrix) in known_cameras(mesh).items():
                    frame=renderer.render(matrix,512)
                    Image.fromarray(np.uint8(np.clip(frame,0,1)*255)).save(d/f'{role}.png')
            finally:
                renderer.close()
        paths.append((ref,d/'observations.json'))
    protocol=dict(expected=dict(coffer='lid',block='review',robot='review'),seam_y=.6467,
                  code={p:digest(ROOT/p) for p in ['app/semantic_generation.py','app/rigid_parts.py','scripts/articulation_control.py']})
    (root/'protocol.json').write_text(json.dumps(protocol,indent=2))
    observe(paths)
    for ref,out in paths:
        d=out.parent
        path=(ROOT/'data/experiments/reserved-robot-v1/native-aligned.glb' if d.name=='robot' else d/'source.glb')
        mesh=trimesh.load(path,force='mesh',process=False)
        try:
            plan=initial_parts(mesh,ref,json.loads(out.read_text()))
            report=dict(plan=plan,source=digest(path))
            if d.name!='robot' and plan['kind']!='review':
                report['check']=prepare(path,d,plan=plan)
        except ValueError as exc:
            report=dict(error=str(exc))
        (d/'result.json').write_text(json.dumps(report,indent=2))
        print(d.name,str(report)[:180],flush=True)


if __name__=='__main__':
    run()
