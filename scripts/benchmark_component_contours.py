"""Compare bounded contour registration across characters, spare and chest."""
import argparse,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import cv2,numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh
from app.component_contours import fit_component_contours,envelope_mask
from app.head_projection import HeadRegion
from app.parts import select_head
from app.region_masks import load_region_masks
from app.texturing import pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS
from app.generation_lock import run_exclusive

CASES=dict(capy='58e682a2-907f-4925-98d4-373c755b190e',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee',chest='ab425c5c-d447-4f1c-a1bb-5158c958e35c')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    summary={};font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    for case,ident in CASES.items():
        started=time.monotonic();folder=ROOT/'data/models'/ident;out=args.output/case;out.mkdir();mesh=load_paint_mesh(folder/'model.glb');digest=hashlib.sha256((folder/'model.glb').read_bytes()).hexdigest()
        meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ('front','left','right','front_left','front_right')};matrices={};views={}
        rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);zup=mesh.copy();zup.apply_transform(rotation)
        for role,image in images.items():
            if role in meta['reference_cameras']:
                camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
            else:
                camera,matrix=fit_reference_camera(zup,image,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation
            matrices[role]=matrix;views[role]=(image,camera,matrix)
        if case=='chest':
            masks={r:np.asarray(im)[:,:,3]>128 for r,im in images.items()};points=mesh.vertices;component='whole-chest';identity_roles=[]
        else:
            masks=load_region_masks(folder/'diagnostics/regions');parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'))
            region=HeadRegion(views,parts['detections'],region_masks=masks);chosen=region.mask(mesh.triangles_center);head=select_head(parts['detections'].get('front',[]))
            alpha=np.asarray(images['front'])[:,:,3]>128;yy,xx=np.nonzero(alpha);area=max(1,np.ptp(xx)*np.ptp(yy));relative=np.prod(np.asarray(head['box'])[2:]-np.asarray(head['box'])[:2])/area if head else 1
            if chosen.sum()<12 or chosen.mean()>=.4 or relative>.35:
                record=dict(source=ident,accepted=False,reason='Ambiguous or insufficient target-head identity.',head_face_fraction=float(chosen.mean()),head_box_relative_area=float(relative),source_sha256=digest,source_unchanged=hashlib.sha256((folder/'model.glb').read_bytes()).hexdigest()==digest,applied_to_final_model=False,texture_changed=False);summary[case]=record;(out/'report.json').write_text(json.dumps(record,indent=2),encoding='utf-8');continue
            points=mesh.vertices[np.unique(mesh.faces[chosen])];component='head';identity_roles=['front','left','right']
        records=[];tiles=[]
        for training,validation in [(('front','left'),('front_left',)),(('front','right'),('front_right',)),(('front','left','right'),('front_left','front_right'))]:
            if any(r not in masks for r in (*training,*validation)):
                records.append(dict(accepted=False,training_roles=list(training),validation_roles=list(validation),reason='Missing accepted component mask.'));continue
            moved,record=fit_component_contours(points,matrices,masks,training,validation);record['source']=ident;record['component']=component;records.append(record)
            np.savez_compressed(out/('-'.join(validation)+'-hypothesis.npz'),points=moved,parameters=record['parameters'])
            if len(validation)==2:
                for reserved in validation:
                    rgb=np.array(images[reserved].convert('RGB'))
                    for pts,color in [(points,(255,80,70)),(moved,(40,230,140))]:
                        mask=envelope_mask(pts,matrices[reserved],512).astype(np.uint8);contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE);cv2.drawContours(rgb,contours,-1,color,2)
                    tiles.append((reserved,Image.fromarray(rgb)))
            print(case,validation,record['accepted'],[(r,round(v['before']['chamfer_pixels'],3),round(v['after']['chamfer_pixels'],3)) for r,v in record['views'].items()],flush=True)
        report=dict(source=ident,component=component,identity_roles=identity_roles,folds=records,seconds=round(time.monotonic()-started,2),source_sha256=digest,source_unchanged=hashlib.sha256((folder/'model.glb').read_bytes()).hexdigest()==digest,reference_sha256={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in images},applied_to_final_model=False,texture_changed=False,limitation='Convex-envelope registration, no reconstructed depth or painted/edited GLB. Known development cases, not a blind test.')
        summary[case]=report;(out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        board=Image.new('RGB',(1024,570),'#151923');draw=ImageDraw.Draw(board);draw.text((8,6),case+' | Vermelho: controle; verde: hipotese de contorno',font=font,fill='white')
        for i,(role,tile) in enumerate(tiles):board.paste(tile,(i*512,55));draw.text((i*512+8,31),role+' (reservada)',font=font,fill='white')
        board.save(out/'comparison.jpg',quality=94);(args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    # The spare uses its existing three-view masks and fitted-volume prior,
    # independently of head/chest registration. This is not the actual mesh.
    prior=ROOT/'data/experiments/spare-component-v8/capy';old=json.loads((prior/'report.json').read_text(encoding='utf-8'))
    from app.spare_geometry import spare_points
    matrices={r:np.asarray(m) for r,m in old['matrices'].items()};masks={r:np.asarray(Image.open(prior/'masks'/f'{r}.png'))>128 for r in matrices};rows=[]
    for key,heldout in [('fit','back_right'),('reverse_fit','back_left')]:
        fit=old[key];points=spare_points(fit['parameters']);_,record=fit_component_contours(points,matrices,masks,fit['training_roles'],[heldout]);rows.append(record);print('spare-prior',heldout,record['accepted'],flush=True)
    summary['spare-prior']=dict(folds=rows,actual_mesh_changed=False,limitation='Circular spare prior, not identified neural-mesh faces.')
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__=='__main__':run_exclusive(main)
