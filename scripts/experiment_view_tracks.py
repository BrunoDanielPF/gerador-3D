"""Cross-validate three-image appearance tracks before testing new paint sources."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.view_tracks import three_view_tracks
from app.texturing import fit_reference_camera,SurfaceRenderer,pose_matrix
from app.turnaround import CANONICAL_AZIMUTHS
from app.angular_calibration import angular_calibration,orbit_view


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--center-role',choices=['front','back'],default='back');args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    if (args.output/'report.json').exists():raise FileExistsError('Use a fresh output folder.')
    roles=['back_left','back','back_right'] if args.center_role=='back' else ['front_left','front','front_right']
    images={r:Image.open(args.job/'references'/f'{r}.png').convert('RGBA').resize((512,512)) for r in roles}
    tracks,extraction=three_view_tracks(images)
    report=dict(job=args.job.name,tracks=tracks,extraction=extraction,accepted=False,production_changed=False,
        limitation='Raw image appearance matches can be false. Reserved tracks do not enter either fit, but extraction uses the same drawing set; not independent 3D ground truth.')
    mesh=next(iter(trimesh.load(args.job/'model.glb',force='scene',process=False).geometry.values())).copy(include_cache=True)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    views={};masks={};renderer=SurfaceRenderer(mesh)
    try:
        for r,image in images.items():
            camera,matrix=fit_reference_camera(mesh,image,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[r])
            views[r]=dict(matrix=matrix,position=camera['position'],scale=512)
            masks[r]=(renderer.render(matrix,512,positions=True)[:,:,3]>.5,np.asarray(image)[:,:,3]>128)
            print('CAMERA',r,flush=True)
        report['baseline_views']={r:dict(v,matrix=v['matrix'].tolist()) for r,v in views.items()}
        if extraction['sufficient']:
            # Interleave spatially sorted tracks, never duplicate one mark in
            # training and validation. Both folds must independently pass.
            names=sorted(tracks,key=lambda k:tuple(tracks[k][1]['pixel']))
            groups=[names[::2],names[1::2]];folds={}
            for i,training in enumerate(groups):
                folds[str(i)]=angular_calibration(mesh,views,masks,tracks,training,fixed_role=args.center_role,max_nfev=80)
                print('FOLD',i,folds[str(i)]['accepted'],flush=True)
            report['folds']=folds;report['accepted']=all(f['accepted'] for f in folds.values())
            if report['accepted']:
                report['candidate_views']={r:dict(v,matrix=v['matrix'].tolist()) for r,v in
                    {r:orbit_view(v,folds['0']['center'],folds['0']['corrections'][r]) for r,v in views.items()}.items()}
        else:report['reason']='Insufficient spatially distinct three-view tracks for two-fold validation.'
    finally:renderer.close()
    canvas=Image.new('RGB',(1080,460),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    for col,(r,image) in enumerate(images.items()):
        tile=Image.new('RGB',(512,512),'#eee9df');tile.paste(image,mask=image.getchannel('A'));d=ImageDraw.Draw(tile)
        for index,track in enumerate(tracks.values()):
            point=track[col]['pixel'];x,y=point;color=(40+(index*73)%210,80+(index*47)%170,80+(index*97)%170)
            d.ellipse((x-6,y-6,x+6,y+6),outline=color,width=3);d.text((x+8,y-8),str(index),fill=(220,20,20),font=font)
        canvas.paste(tile.resize((350,350)),(col*360+5,55));draw.text((col*360+8,15),r,font=font,fill='white')
    draw.text((10,419),f'{len(tracks)} traços distintos · ajuste '+('passou nos dois folds' if report['accepted'] else 'recusado / evidência insuficiente'),font=font,fill='white')
    canvas.save(args.output/'tracks.jpg',quality=94);(args.output/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(dict(job=args.job.name,distinct=len(tracks),accepted=report['accepted'],folds={k:dict(accepted=v['accepted'],reason=v.get('reason'),before=v.get('validation_before',{}).get('mean_pixels'),after=v.get('validation_after',{}).get('mean_pixels'),gates=v.get('gates')) for k,v in report.get('folds',{}).items()})),flush=True)


if __name__=='__main__':main()
