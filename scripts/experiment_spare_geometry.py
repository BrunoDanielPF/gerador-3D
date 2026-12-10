"""Fit rear spare depth from two views, hold out a third; export unpainted proof."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.spare_geometry import fit_spare_volume,select_spare,spare_primitive,spare_parts,remove_spare_volume,spare_lod_report,closed_body_lod,flatten_spare_junction
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS
from app.mesh import godot_transform


def main():
    p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--output',type=Path,required=True);p.add_argument('--backplate',action='store_true');p.add_argument('--fit-cache',type=Path);p.add_argument('--closed-lods',action='store_true');p.add_argument('--junction-panel',action='store_true');p.add_argument('--smooth-junction',action='store_true');args=p.parse_args()
    folder=ROOT/'data/models'/args.job;output=args.output;output.mkdir(parents=True,exist_ok=True)
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text())
    mesh=trimesh.load(folder/'model.glb',force='mesh');cameras={};camera_records={};references={}
    rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);z_up=mesh.copy();z_up.apply_transform(rotation)
    cache=json.loads(args.fit_cache.read_text(encoding='utf-8')) if args.fit_cache else None
    for role in ('back','back_left','back_right'):
        references[role]=Image.open(folder/'references'/f'{role}.png').convert('RGBA')
        if cache:
            cam=cache['cameras'][role]['fit'];matrix=np.asarray(cache['cameras'][role]['matrix']);eye=cache['cameras'][role]['position']
        elif role=='back':
            cam=meta['reference_cameras'][role];matrix=pose_matrix(cam['position'],cam['target'],(0,1,0),cam['fov']);eye=cam['position']
        else:
            cam,matrix=fit_reference_camera(z_up,references[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation
            eye=trimesh.transform_points([cam['position']],np.linalg.inv(rotation))[0].tolist()
        cameras[role]=matrix;camera_records[role]=dict(matrix=matrix.tolist(),position=eye,fit=cam)
    wheel=select_spare(parts['detections']['back']);box=np.asarray(wheel['box']);pixel=np.rint((box[:2]+box[2:])/2).astype(int)
    renderer=SurfaceRenderer(mesh)
    try:depth=renderer.render(cameras['back'],512,positions=True)
    finally:renderer.close()
    if depth[pixel[1],pixel[0],3]<.5:raise ValueError('No visible surface at rear spare center.')
    face=depth[pixel[1],pixel[0],:3];distance=np.linalg.norm(np.asarray(camera_records['back']['position'])-face)
    radius=distance*np.tan(np.radians(20))*float(np.mean(box[2:]-box[:2]))/512;width=radius*.55
    initial=np.r_[face+[0,0,width/2],radius,width]
    parameters,fit=fit_spare_volume(cameras,parts['detections'],initial)
    _,reverse=fit_spare_volume(cameras,parts['detections'],initial,('back','back_right'))
    report=dict(job=args.job,fit=fit,reverse=reverse,cameras=camera_records,geometry_changed=False,paint_changed=False,overall_accepted=False,backplate_prior=args.backplate,
        caveat='Controlled unpainted volume hypothesis; not a final painted model. Hidden geometry is inferred.',
        topology_gate=dict(status='not_checked',lods=[]),texture_bleed_gate=dict(status='not_checked',reason='Unpainted structure-only experiment. Review independent rear views on painted LODs.'))
    (output/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if parameters is not None:
        # UV seams/decimation in the exported LOD need not be watertight. Never
        # close those holes speculatively: operate on the saved closed neural
        # volume instead, and rebuild this isolated structural experiment.
        raw=np.load(folder/'reconstruction.npz');solid=trimesh.Trimesh(raw['vertices'],raw['faces'],process=False)
        solid.apply_transform(godot_transform(solid,meta['size_m']))
        if args.smooth_junction:body,report['junction_compression']=flatten_spare_junction(solid,parameters)
        else:body=remove_spare_volume(solid,parameters,backplate=args.backplate,junction_panel=args.junction_panel)
        closed_body_before_lod=body.is_watertight;primitive=spare_primitive(parameters)
        lod_gate=spare_lod_report(body,primitive,closed=args.closed_lods)
        report['topology_gate']=dict(status='passed' if all(row['passed'] for row in lod_gate) else 'failed',lods=lod_gate)
        if args.closed_lods:
            high_body=body;exported=[]
            for level,budget in enumerate((8000,4000,2000)):
                reduced,cleanup=closed_body_lod(high_body,budget-len(primitive.faces));reduced.visual.vertex_colors=[178,190,207,255]
                scene=trimesh.Scene();scene.add_geometry(reduced,node_name='body',geom_name='body')
                for name,part in spare_parts(parameters).items():
                    sharp=part.copy();sharp.unmerge_vertices();scene.add_geometry(sharp,node_name='spare_'+name,geom_name='spare_'+name)
                filename='spare-volume.glb' if level==0 else f'spare-volume-lod{level}.glb';scene.export(output/filename)
                exported.append(dict(file=filename,budget=budget,parts=['body','spare_tire','spare_hub'],cleanup=cleanup))
                if level==0:body=reduced
            report.update(exported_lods=exported,junction_panel_prior=args.junction_panel)
        elif len(body.faces)>8000-len(primitive.faces):
            body=body.simplify_quadric_decimation(face_count=8000-len(primitive.faces))
        body.visual.vertex_colors=[178,190,207,255]
        baseline=solid.simplify_quadric_decimation(face_count=8000);baseline.visual.vertex_colors=[178,190,207,255]
        # Split primitive normals at the cap/side boundary so a planar disk
        # does not look inflated merely due to averaged normals.
        rendered_primitive=primitive.copy();rendered_primitive.unmerge_vertices()
        candidate=trimesh.util.concatenate([body,rendered_primitive])
        if not args.closed_lods:candidate.export(output/'spare-volume.glb')
        report.update(geometry_changed=True,body_watertight=body.is_watertight,primitive_watertight=primitive.is_watertight,
                      body_triangles=len(body.faces),spare_triangles=len(primitive.faces),candidate_triangles=len(candidate.faces),
                      closed_body_before_lod=closed_body_before_lod,
                      source='Closed saved neural volume; this experiment does not reuse the regular-road-wheel builder.',
                      review=['Body/spare seam still needs visual acceptance','No source painting or paw graphic applied','No automatic promotion even if box reprojection passes'])
        canvas=Image.new('RGB',(1536,540*3),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
        for row,role in enumerate(cameras):
            box=np.asarray(select_spare(parts['detections'][role])['box']);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.65;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
            tiles=[references[role]]
            for model in (baseline,candidate):
                renderer=SurfaceRenderer(model,clay=True)
                try:tiles.append(Image.fromarray(np.uint8(np.clip(renderer.render(cameras[role],512),0,1)*255)))
                finally:renderer.close()
            for col,(label,image) in enumerate(zip(('Referência','Forma anterior','Volume candidato'),tiles)):
                image=image.crop(crop).resize((512,512),Image.Resampling.LANCZOS);canvas.paste(image,(512*col,540*row+28),image)
                draw.text((512*col+8,540*row+3),label+' · '+role,fill='white',font=font)
        canvas.save(output/'spare-depth-comparison.png')
    (output/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
