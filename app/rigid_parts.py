"""Detect mobile components on calibrated views of a textured Godot GLB."""
import json
import hashlib
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image
from .coherent_control import known_cameras
from .texturing import SurfaceRenderer
from .parts import PART_MODEL, PART_REVISION

PROMPT = 'a car wheel. a treasure chest. a hat. a head. a lantern. a teapot.'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def detect(paths):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    processor = AutoProcessor.from_pretrained(PART_MODEL, revision=PART_REVISION)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(
        PART_MODEL, revision=PART_REVISION, use_safetensors=True
    ).to('cuda' if torch.cuda.is_available() else 'cpu').eval()
    for path, folder in paths:
        folder.mkdir(parents=True, exist_ok=True)
        mesh = trimesh.load(path, force='mesh', process=False)
        cameras = known_cameras(mesh)
        views = {}
        renderer = SurfaceRenderer(mesh)
        try:
            for role, (_, matrix) in cameras.items():
                frame = renderer.render(matrix, 512)
                rgba = Image.fromarray(np.uint8(np.clip(frame, 0, 1)*255))
                image = Image.new('RGB', rgba.size, 'white')
                image.paste(rgba, mask=rgba.getchannel('A'))
                image.save(folder/f'{role}.png')
                inputs = processor(images=image, text=PROMPT, return_tensors='pt').to(model.device)
                with torch.inference_mode():
                    outputs = model(**inputs)
                result = processor.post_process_grounded_object_detection(
                    outputs, inputs.input_ids, threshold=.2, text_threshold=.2,
                    target_sizes=[image.size[::-1]])[0]
                views[role] = [dict(label=l, score=float(s), box=b.tolist()) for l,s,b in
                               zip(result['text_labels'], result['scores'], result['boxes'])]
        finally:
            renderer.close()
        report = dict(source=digest(path), model=PART_MODEL, revision=PART_REVISION, prompt=PROMPT, views=views)
        (folder/'detections.json').write_text(json.dumps(report, indent=2))
        print(folder, flush=True)

def evidence(views, label, threshold=.4):
    return {r:max(candidates, key=lambda i:i['score']) for r,items in views.items()
            if (candidates := [i for i in items if i['label'].split()[-1] == label and i['score'] >= threshold])}


def surface(mesh):
    renderer = SurfaceRenderer(mesh)
    try:
        matrix = known_cameras(mesh)['front'][1]
        return renderer.render(matrix, 512), renderer.render(matrix, 512, positions=True)
    finally:
        renderer.close()


def recognize(mesh, views):
    from .vehicle_structure import fit_vehicle_wheels
    cameras = {r:c[1] for r,c in known_cameras(mesh).items()}
    size = float(mesh.extents.max())
    width, height, depth = mesh.extents
    low = mesh.bounds[0,1]
    params, fit = fit_vehicle_wheels(cameras, views, width, size)
    if params is not None and abs(low)<.02*size and params[1]-params[2]>2.5*params[4]:
        return dict(kind='wheels', fit=fit)
    heads = evidence(views, 'head')
    hats = evidence(views, 'hat')
    if height > 1.5*max(width,depth) and 'front' in heads and len(hats)>=3:
        box = heads['front']['box']
        _, xyz = surface(mesh)
        x, y = int((box[0]+box[2])/2), int(box[3])-3
        band = xyz[y-2:y+3,x-10:x+11]
        points = band[band[:,:,3]>.5]
        if len(points)>20:
            center = np.median(points, axis=0)
            # Keep the narrowest cross-section near the jaw, excluding tall props.
            samples = []
            for level in np.linspace(center[1]-.05*height,center[1]+.015*height,24):
                lines = trimesh.intersections.mesh_plane(mesh,[0,1,0],[0,level,0])
                near = np.abs(lines[:,:,0].mean(axis=1)-center[0])<width*.25
                if near.any():
                    samples.append((np.linalg.norm(lines[near,0]-lines[near,1],axis=1).sum(),level))
            if samples:
                level = min(samples)[1]
                if .65 < (level-low)/height < .9:
                    return dict(kind='head', level=float(level), hats=len(hats), center_x=float(center[0]))
    boxes = evidence(views, 'chest', .5)
    if {'front','back'} <= boxes.keys() and width>1.25*max(height,depth):
        rgb, xyz = surface(mesh)
        x0,y0,x1,y1 = boxes['front']['box']
        x = slice(int(x0+.12*(x1-x0)),int(x1-.12*(x1-x0)))
        start,end = int(y0+.30*(y1-y0)),int(y0+.69*(y1-y0))
        values = rgb[start:end,x,:3].mean(axis=2)
        line = np.median(values,axis=1)
        row = int(line.argmin())
        contrast = float(np.median(line)-line[row])
        pts = xyz[start+row,x]
        valid = pts[pts[:,3]>.5]
        if contrast>.09 and len(valid)>.7*len(pts) and 2<=row<len(line)-2:
            level = float(np.median(valid[:,1]))
            if .25 < (level-low)/height < .75:
                return dict(kind='lid',level=level,contrast=contrast)
    return dict(kind='review', reason='Insufficient joint evidence from views and shape')


def solid(mesh):
    import manifold3d as mf
    raw = mf.Mesh(np.array(np.c_[mesh.vertices,mesh.visual.uv],dtype='f'),
                  np.array(mesh.faces,dtype='I'))
    raw.merge()
    result = mf.Manifold(raw)
    if result.status()!=mf.Error.NoError or result.volume()<=0:
        raise ValueError('Expected a closed, oriented UV mesh')
    return result


def partition(mesh, proposal):
    import manifold3d as mf
    source = solid(mesh)
    body = source
    moving = {}
    kind = proposal['kind']
    if kind == 'wheels':
        track, front, back, y, radius, width = proposal['fit']['parameters']
        for axle,z in [('Front',front),('Rear',back)]:
            for side,sign in [('Left',1),('Right',-1)]:
                pivot = [track*sign,y,z]
                # Extend the circular cut outwards, keeping the central chassis.
                length = mesh.extents[0]
                cutter = mf.Manifold.cylinder(length,radius,-1,96,True).rotate([0,90,0])
                cutter = cutter.translate([sign*(track-width*.60+length/2),y,z])
                part, body = body.split(cutter)
                moving['Wheel'+axle+side] = (part,pivot,[1,0,0],30)
    elif kind in ('lid','head'):
        y = proposal['level']
        top, body = source.split_by_plane([0,1,0],y)
        if kind == 'lid':
            vertices = top.to_mesh().vert_properties
            rim = vertices[np.abs(vertices[:,1]-y)<1e-6*mesh.extents.max()]
            if not len(rim):
                raise ValueError('Missing hinge edge')
            pivot = [float(mesh.bounds.mean(0)[0]),y,float(rim[:,2].min())]
            moving['Lid'] = (top,pivot,[1,0,0],-45)
        else:
            pieces = sorted(top.decompose(),key=lambda p:p.volume(),reverse=True)
            head = pieces[0]
            for extra in pieces[1:]:
                body = body + extra
            bounds = np.asarray(head.bounding_box()).reshape(2,3)
            if bounds[0,0] < proposal['center_x']-.46*mesh.extents[0]:
                raise ValueError('Possible prop attached to head')
            pivot = [proposal['center_x'],y,bounds.mean(0)[2]]
            moving['Head'] = (head,pivot,[0,1,0],8)
    else:
        raise ValueError('No confirmed movable component')
    if body.volume()<source.volume()*.12:
        raise ValueError('Invalid body')
    for piece,_,_,_ in moving.values():
        if piece.volume()<source.volume()*.002 or len(piece.decompose())!=1:
            raise ValueError('Missing or disconnected component')
    if abs(body.volume()+sum(p.volume() for p,*_ in moving.values())-source.volume())>source.volume()*1e-5:
        raise ValueError('Volume changed during partition')
    return body,moving,source.to_mesh().run_original_id[0]


def cap_uv(material, kind):
    # Select a low-contrast swatch on the existing atlas, away from seams.
    from scipy.ndimage import uniform_filter
    rgb = np.asarray(material.baseColorTexture.convert('RGB'),dtype=np.float32)
    h,w = rgb.shape[:2]
    target = [43,33,30] if kind=='wheels' else [78,44,25]
    mean = uniform_filter(rgb,size=(7,7,1))
    cost = ((mean-target)**2 + uniform_filter(rgb*rgb,size=(7,7,1))-mean**2).sum(axis=2)
    y,x = np.unravel_index(cost[4:-4,4:-4].argmin(),(h-8,w-8))
    return [(x+4.5)/w,1-(y+4.5)/h]


def textured(piece, material, original, swatch):
    data = piece.to_mesh()
    props = data.vert_properties
    if props.shape[1]!=5 or not np.isfinite(props).all():
        raise ValueError('Invalid UV data')
    faces = data.tri_verts.copy()
    interior = np.zeros(len(faces),dtype=bool)
    for i,run in enumerate(data.run_original_id):
        if run!=original:
            interior[data.run_index[i]//3:data.run_index[i+1]//3] = True
    indices, remap = np.unique(faces[interior],return_inverse=True)
    faces[interior] = len(props)+remap.reshape(-1,3)
    caps = props[indices].copy()
    caps[:,3:] = swatch
    props = np.vstack([props,caps])
    return trimesh.Trimesh(props[:,:3], faces, process=False,
                           visual=trimesh.visual.TextureVisuals(uv=props[:,3:],material=material))


def assembled(scene, parts, fraction):
    meshes = []
    for name in scene.graph.nodes_geometry:
        matrix, geom = scene.graph[name]
        obj = scene.geometry[geom].copy()
        if name in parts:
            record = parts[name]
            matrix = matrix @ trimesh.transformations.rotation_matrix(
                np.radians(record['degrees']*fraction),record['axis'])
        obj.apply_transform(matrix)
        meshes.append(obj)
    merged = trimesh.util.concatenate([trimesh.Trimesh(m.vertices,m.faces,process=False) for m in meshes])
    merged.visual = trimesh.visual.TextureVisuals(uv=np.vstack([m.visual.uv for m in meshes]),
                                                 material=meshes[0].visual.material)
    return merged


def inspect_rest(mesh, result):
    cameras = known_cameras(mesh)
    renderers = [SurfaceRenderer(m) for m in (mesh,result)]
    scores = {}
    try:
        for role,(_,matrix) in cameras.items():
            a,b = [rr.render(matrix,512) for rr in renderers]
            common = (a[:,:,3]>.5)&(b[:,:,3]>.5)
            union = (a[:,:,3]>.5)|(b[:,:,3]>.5)
            scores[role] = dict(iou=float(common.sum()/max(union.sum(),1)),
                                mae=float(np.abs(a[common,:3]-b[common,:3]).mean()) if common.any() else 1.)
    finally:
        for rr in renderers:
            rr.close()
    return scores


def prepare(path, folder, *, plan=None):
    folder = Path(folder)
    report = (json.loads((folder/'detections.json').read_text()) if plan is None
              else dict(source=digest(path)))
    if digest(path)!=report['source']:
        raise ValueError('Source changed since detection')
    scene = trimesh.load(path,force='scene',process=False)
    if len(scene.geometry)!=1 or len(scene.graph.nodes_geometry)!=1:
        raise ValueError('Use a single textured mesh')
    mesh = scene.to_mesh()
    if mesh.visual.kind!='texture' or getattr(mesh.visual.material,'baseColorTexture',None) is None:
        raise ValueError('Missing base color atlas')
    proposal = recognize(mesh,report['views']) if plan is None else plan
    result = dict(source=report['source'],proposal=proposal,accepted=False)
    if proposal['kind']=='review':
        return result
    body,moving,original = partition(mesh,proposal)
    removed = 0.
    if plan is not None:
        if set(moving)!=set(plan['pivots']):
            raise ValueError('Part mismatch between levels')
        moving = {n:(piece,plan['pivots'][n],axis,deg) for n,(piece,_,axis,deg) in moving.items()}
        if proposal['kind']=='lid':
            import manifold3d as mf
            size = np.array(plan['cavity'])
            origin = np.array([-size[0]/2,proposal['level']-size[1],-size[2]/2])
            cutter = mf.Manifold.cube(size*[1,1.05,1]).translate(origin)
            hollow = body - cutter
            removed = float(body.volume()-hollow.volume())
            if abs(removed-np.prod(size))>1e-5*mesh.volume or len(hollow.decompose())!=1:
                raise ValueError('Cavity breaches outer wall')
            body = hollow
            result['removed_interior_volume'] = removed
    swatch = cap_uv(mesh.visual.material,proposal['kind'])
    exported = trimesh.Scene()
    parts = {}
    for name,(piece,pivot,axis,degrees) in dict(Body=(body,[0,0,0],None,0),**moving).items():
        obj = textured(piece, mesh.visual.material, original, swatch)
        obj.apply_translation(-np.asarray(pivot))
        exported.add_geometry(obj,node_name=name,geom_name=name,
                              transform=trimesh.transformations.translation_matrix(pivot))
        if name=='Body':
            continue
        overlaps = []
        angles = (list(range(15,361,15)) if name.startswith('Wheel') else
                  [-8,-4,4,8] if name=='Head' else [-10,-20,-30,-45])
        for angle in angles:
            rotated = piece.translate(-np.array(pivot)).rotate(np.array(axis)*angle).translate(pivot)
            overlaps.append(float(abs((rotated ^ body).volume())/piece.volume()))
        parts[name] = dict(pivot=pivot,axis=axis,degrees=degrees,sampled_degrees=angles,overlap=overlaps)
    blob = exported.export(file_type='glb')
    import io
    checked = trimesh.load(io.BytesIO(blob),file_type='glb',force='scene',process=False)
    if set(checked.graph.nodes_geometry)!=set(parts)|{'Body'}:
        raise ValueError('Node names changed')
    volume = 0
    for name in checked.graph.nodes_geometry:
        mat, geom = checked.graph[name]
        node = checked.geometry[geom]
        volume += solid(node).volume()
        if name in parts and not np.allclose(mat[:3,3],parts[name]['pivot']):
            raise ValueError('Pivot changed')
        if node.visual.material.baseColorTexture is None:
            raise ValueError('Missing texture')
    rest = assembled(checked,parts,0)
    views = inspect_rest(mesh,rest)
    result.update(parts=parts,views=views,triangles=len(rest.faces),original_triangles=len(mesh.faces),
                  relative_volume_error=float(abs(volume+removed-mesh.volume)/mesh.volume))
    if (result['relative_volume_error']>1e-5 or any(v['iou']<.999 or v['mae']>.005 for v in views.values())
            or any(max(p['overlap'])>.001 for p in parts.values())):
        result['reason']='Rest fidelity or sampled collision check failed'
        return result
    if digest(path)!=report['source']:
        raise ValueError('Source changed during reconstruction')
    out = folder/'parts.glb'
    with out.open('xb') as f:
        f.write(blob)
    result.update(accepted=True,sha256=digest(out))
    return result
