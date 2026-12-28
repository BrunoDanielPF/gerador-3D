"""Reference-space semantic observations before multiview inference."""
import json
from pathlib import Path
from PIL import Image
from .rigid_parts import PART_MODEL, PART_REVISION, PROMPT, digest
from .coherent_control import ANGLES

DETAILS = 'arm. leg. boot. hand. fishing rod. bag. scarf. eye. nose. mouth. ear.'


def observe(cases,extra_prompts=()):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    processor = AutoProcessor.from_pretrained(PART_MODEL, revision=PART_REVISION)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(
        PART_MODEL, revision=PART_REVISION, use_safetensors=True
    ).to('cuda' if torch.cuda.is_available() else 'cpu').eval()
    for references, output in cases:
        views, hashes, zones = {}, {}, {}
        for role in ANGLES:
            path = references/f'{role}.png'
            hashes[role] = digest(path)
            rgba = Image.open(path).convert('RGBA').resize((512,512))
            image = Image.new('RGB',rgba.size,'white')
            image.paste(rgba,mask=rgba.getchannel('A'))
            views[role] = []
            zones[role] = []
            for prompt in (PROMPT,DETAILS,*extra_prompts):
                inputs = processor(images=image,text=prompt,return_tensors='pt').to(model.device)
                with torch.inference_mode():
                    outputs = model(**inputs)
                found = processor.post_process_grounded_object_detection(
                    outputs,inputs.input_ids,threshold=.22,text_threshold=.2,target_sizes=[(512,512)])[0]
                for label,score,box in zip(found['text_labels'],found['scores'],found['boxes']):
                    (zones if prompt in extra_prompts else views)[role].append(dict(label=label,score=float(score),box=box.tolist()))
        report = dict(views=views,sha256=hashes,revision=PART_REVISION,prompts=[PROMPT,DETAILS])
        if extra_prompts:
            report.update(head_zones=zones,zone_prompts=extra_prompts)
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(report,indent=2))
        print(output,flush=True)


def initial_parts(mesh, references, observations):
    """Lift reference boxes into calibrated space and cut the dense copy before LOD."""
    import numpy as np
    import trimesh
    from .rigid_parts import known_cameras, recognize, partition
    from .structure import project_points
    from .collapsed_faces import closed_reduction_source
    mesh = closed_reduction_source(mesh)[0].copy()
    aligned = {}
    for role, (_,matrix) in known_cameras(mesh).items():
        path = references/f'{role}.png'
        if digest(path)!=observations['sha256'][role]:
            raise ValueError('Reference changed during reconstruction')
        image = Image.open(path).convert('RGBA').resize((512,512))
        bounds = np.array(image.getchannel('A').point(lambda v:255 if v>127 else 0).getbbox())
        xy = project_points(mesh.vertices,matrix,512)
        offset, extent = xy.min(axis=0),np.ptp(xy,axis=0)
        scale = extent/(bounds[2:]-bounds[:2])
        aligned[role] = []
        for item in observations['views'][role]:
            mapped = (np.array(item['box']).reshape(2,2)-bounds[:2])*scale+offset
            aligned[role].append(dict(item,box=mapped.flatten().tolist()))
        if role=='front':
            uv = ((xy-offset)/scale+bounds[:2])/512
            uv[:,1] = 1-uv[:,1]
            mesh.visual = trimesh.visual.TextureVisuals(uv=uv,material=trimesh.visual.material.PBRMaterial(
                baseColorTexture=image.convert('RGB')))
    proposal = recognize(mesh,aligned)
    if proposal['kind']=='review':
        return proposal
    if proposal['kind']=='lid':
        proposal['cavity'] = [float(mesh.extents[0]*.73),float((proposal['level']-mesh.bounds[0,1])*.65),float(mesh.extents[2]*.64)]
    body,parts,_ = partition(mesh,proposal)
    proposal['pivots'] = {n:list(map(float,p)) for n,(_,p,_,_) in parts.items()}
    proposal['dense_faces'] = {'Body':body.num_tri(),**{n:m.num_tri() for n,(m,*_) in parts.items()}}
    return proposal

def deliver(folder, metadata, plan):
    """Publish a complete matching set only after all levels pass."""
    from .rigid_parts import prepare
    from .rig_skin import animate
    from .motion_delivery import build_proxies, write_scene
    from tempfile import TemporaryDirectory
    if plan['kind']=='review':
        return dict(accepted=False, reason=plan['reason'])
    results = []
    with TemporaryDirectory(dir=folder) as stage:
        for index,lod in enumerate(metadata['lods']):
            directory = Path(stage)/str(index)
            directory.mkdir()
            report = prepare(folder/lod['file'],directory,plan=plan)
            if not report['accepted']:
                return dict(accepted=False,reason=report['reason'],level=index)
            results.append(report)
        passenger = None
        if metadata.get('settings',{}).get('passenger_motion') and plan['kind']=='wheels':
            from .passenger import locate, validate
            import trimesh
            try:
                rig=locate(folder,trimesh.load(folder/metadata['lods'][0]['file'],force='mesh',process=False))
                checks=[validate(Path(stage)/str(i)/'parts.glb',rig) for i in range(len(results))]
                plan=dict(plan,rig=rig)
                passenger=dict(applied=True,rig=rig,checks=checks)
            except (ValueError, OSError, KeyError) as exc:
                passenger=dict(applied=False,reason=str(exc))
        for index,report in enumerate(results):
            directory=Path(stage)/str(index)
            name = f'motion-{index}.glb'
            animate(directory/'parts.glb',Path(stage)/name,report['parts'],plan.get('rig'))
            proxies = build_proxies(directory/'parts.glb',plan)
            write_scene(Path(stage),name,proxies)
            report['scene'] = Path(name).stem+'.tscn'
            report['colliders'] = list(proxies['shapes'])
            report['file'] = name
            report['motion_sha256'] = digest(Path(stage)/name)
        for row in results:
            for key in ('file','scene'):
                (Path(stage)/row[key]).replace(folder/row[key])
        (Path(stage)/'motion_body.gd').replace(folder/'motion_body.gd')
    response=dict(accepted=True,levels=results,observations=plan.get('features',{}))
    if passenger is not None:
        response['passenger']=passenger
    return response


def begin_generation(references,folder,head_details=False):
    import torch
    import gc
    try:
        cases=[(references,folder/'observations.json')]
        if head_details:
            from .head_zones import PROMPTS
            observe(cases,extra_prompts=PROMPTS)
        else:
            observe(cases)
    except (OSError,ValueError,RuntimeError,ImportError) as exc:
        return dict(kind='review',reason=f'Observação indisponível ({type(exc).__name__})')
    finally:
        gc.collect()
        torch.cuda.empty_cache()
    return None


def dense_plan(mesh, references, folder, size):
    mesh = mesh.copy()
    mesh.apply_translation([-mesh.bounds.mean(0)[0],-mesh.bounds[0,1],-mesh.bounds.mean(0)[2]])
    mesh.apply_scale(size/mesh.extents.max())
    observations = json.loads((folder/'observations.json').read_text())
    plan = initial_parts(mesh,references,observations)
    plan['features'] = observed_features(observations,plan['kind'])
    if plan['kind']=='head':
        from .biped import biped, locate_accessories
        plan['rig']=biped(mesh,plan['level'],plan['features'])
        if plan['rig'] and any(k in plan['features'] for k in ('fishing rod','bag')):
            locate_accessories(mesh,plan['rig'],observations,references/'front.png')
    return plan


def observed_features(observations, kind):
    """Counts are support across distinct cameras, not counts of physical parts."""
    names = {'head':('arm','leg','boot','hand','fishing rod','bag','eye','nose','mouth','ear'),
             'wheels':('eye','nose','mouth','ear','scarf')}.get(kind,())
    result = {}
    for label in names:
        roles = []
        for role,items in observations['views'].items():
            if label in ('eye','nose','mouth') and role.startswith('back'):
                continue
            if any(d['label']==label and d['score']>.25 for d in items):
                roles.append(role)
        if len(roles)>=2:
            result[label] = roles
    return result
