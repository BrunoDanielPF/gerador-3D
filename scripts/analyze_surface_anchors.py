import argparse,json,sys,itertools
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
from PIL import Image,ImageDraw,ImageFont
from app.mesh import godot_transform
from app.texturing import pose_matrix
from app.head_projection import HeadRegion,project_pixels
from app.surface_anchors import SurfaceAnchorFitter
from app.parts import select_head

def main():
    parser=argparse.ArgumentParser();parser.add_argument('job');parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    folder=ROOT/'data/models'/args.job;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text())
    data=np.load(folder/'reconstruction.npz');source=trimesh.Trimesh(data['vertices'],data['faces'],process=False);source.visual.vertex_colors=[180,130,65,255]
    mesh=source.simplify_quadric_decimation(face_count=8000);inverse=np.linalg.inv(godot_transform(source,meta['size_m']));global_views={}
    for role,camera in meta['reference_cameras'].items():
        camera=camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],inverse)[0].tolist()
        global_views[role]=(None,camera,pose_matrix(camera['position'],camera['target'],fov=camera['fov']))
    region=HeadRegion(global_views,parts['detections']);head=mesh.submesh([region.mask(mesh.triangles_center)],append=True)
    head.visual.vertex_colors=[180,130,65,255];views={};images={};front=global_views['front'];box=select_head(parts['detections']['front'])['box']
    views['front']=dict(matrix=front[2],position=front[1]['position'],scale=float(np.linalg.norm(np.array(box[2:])-box[:2])))
    images['front']=Image.open(folder/'references/front.png').convert('RGBA')
    for role,patch in meta['head_alignment']['patches'].items():
        camera=patch['camera'];image=Image.open(folder/'diagnostics'/f'head-reference-{role}.png').convert('RGBA');images[role]=image
        bbox=image.getbbox();views[role]=dict(matrix=pose_matrix(camera['position'],camera['target'],fov=camera['fov']),position=camera['position'],scale=float(np.linalg.norm(np.array(bbox[2:])-bbox[:2])))
    fitter=SurfaceAnchorFitter(head,views);front_boxes=meta['head_alignment']['eye_projection_guard']['candidates']['front']
    candidates=[]
    for order in itertools.permutations(range(2)):
        anchors={}
        for i,role in enumerate(('front_left','front_right')):
            camera=meta['head_alignment']['patches'][role]['camera'];a=np.array(front_boxes[order[i]]);b=np.array(camera['eye_boxes'][0])
            observations=[dict(role='front',pixel=((a[:2]+a[2:])/2).tolist()),dict(role=role,pixel=((b[:2]+b[2:])/2).tolist())]
            anchors[role]=fitter.fit(observations)
        cost=sum(sum(e['normalized']**2 for e in a.get('errors',[])) if 'errors' in a else 100 for a in anchors.values())
        candidates.append(dict(order=order,cost=cost,anchors=anchors))
    chosen=min(candidates,key=lambda c:c['cost']);nose=[]
    for role in views:
        box=np.array(parts['landmarks']['front']['nose_box'] if role=='front' else meta['head_alignment']['patches'][role]['camera']['nose_box'])
        nose.append(dict(role=role,pixel=((box[:2]+box[2:])/2).tolist()))
    nose_anchor=fitter.fit(nose)
    args.output.mkdir(parents=True,exist_ok=True)
    report=dict(job=args.job,method='fixed cameras + explicit feature correspondences + visible triangle-constrained fitting',
                candidates=candidates,chosen=chosen,nose=nose_anchor,geometry_changed=False,
                limitations=['Muzzle box center is view dependent','Only two observations per eye','No independent 3D ground truth'])
    (args.output/'anchors.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    canvas=Image.new('RGB',(1536,550),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    for col,(role,view) in enumerate(views.items()):
        tile=Image.new('RGB',(512,512),'#151923');tile.paste(images[role],mask=images[role].getchannel('A'));d=ImageDraw.Draw(tile)
        for name,anchor in list(chosen['anchors'].items())+[('muzzle',nose_anchor)]:
            for error in anchor.get('errors',[]):
                if error['role']!=role:continue
                u,v=error['observed'];x,y=error['projected'];d.ellipse((u-4,v-4,u+4,v+4),outline='#baf16d',width=2);d.line((u,v,x,y),fill='#ef788b',width=2);d.line((x-4,y,x+4,y),fill='#ef788b',width=2);d.line((x,y-4,x,y+4),fill='#ef788b',width=2)
        canvas.paste(tile,(col*512,32));draw.text((col*512+8,7),role+' | verde: observado; rosa: superfície',fill='white',font=font)
    canvas.save(args.output/'anchor-reprojection.png');print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':main()
