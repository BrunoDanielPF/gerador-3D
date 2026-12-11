"""Paired GPU inference: original framing versus shared-scale conditioning."""
import argparse,json,sys,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh,torch
from PIL import Image,ImageDraw,ImageFont
from app.geometry import generate_hunyuan,clean_fragments
from app.mesh import godot_transform
from app.region_masks import load_region_masks
from app.parts import select_head
from app.shape_proportions import head_band_error,assess_scale_candidate
from app.texturing import SurfaceRenderer,pose_matrix
from app.generation_lock import run_exclusive

CASES=dict(capy='58e682a2-907f-4925-98d4-373c755b190e',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee')

def assess_existing(output):
    summary={}
    for path in sorted(output.glob('*/report.json')):
        report=json.loads(path.read_text(encoding='utf-8'))
        if set(report.get('variants',{}))!={'original','shared'}:raise ValueError(f'Incomplete experiment: {path}')
        report['assessment']=assess_scale_candidate(report)
        path.write_text(json.dumps(report,indent=2),encoding='utf-8')
        summary[report['case']]=report
        print(report['case'],json.dumps(report['assessment']),flush=True)
    if not summary:raise ValueError('No completed paired reports found.')
    (output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--cases',nargs='+',choices=list(CASES),default=list(CASES));p.add_argument('--assess-existing',action='store_true');args=p.parse_args()
    if args.assess_existing:
        assess_existing(args.output);return
    args.output.mkdir(parents=True,exist_ok=False)
    summary={};font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    for case in args.cases:
        folder=ROOT/'data/models'/CASES[case];out=args.output/case;out.mkdir();meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));masks=load_region_masks(folder/'diagnostics/regions');roles=('front','left','back','right')
        images={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in roles}
        refs=json.loads((folder/'references/references.json').read_text(encoding='utf-8'));extents={r['role']:(r['foreground_bbox_in_cell'][2]-r['foreground_bbox_in_cell'][0],r['foreground_bbox_in_cell'][3]-r['foreground_bbox_in_cell'][1]) for r in refs['views'] if r['role'] in roles}
        hashes={f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in ['model.glb','model-lod1.glb','model-lod2.glb','model-high.glb','metadata.json']}
        report=dict(source=folder.name,case=case,variants={},source_reference_sha256={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in roles},shared_scale_extents=extents,seed=12345,steps=8,resolution=256,texture_generated=False)
        def save():(out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        renders={};alpha={};matrices={r:pose_matrix(meta['reference_cameras'][r]['position'],meta['reference_cameras'][r]['target'],(0,1,0),meta['reference_cameras'][r]['fov']) for r in roles}
        for mode in ('original','shared'):
            start=time.monotonic();torch.cuda.reset_peak_memory_stats();print('START',case,mode,flush=True)
            raw,stats=generate_hunyuan(images,256,8,multiview=True,shared_scale_extents=extents if mode=='shared' else None,notify=lambda s:print(s,flush=True))
            mesh=clean_fragments(raw);mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]));mesh.apply_transform(godot_transform(mesh,meta['settings']['size_m']));mesh.export(out/f'{mode}.glb')
            record=dict(engine=stats,wall_seconds=round(time.monotonic()-start,2),peak_allocated_mb=round(torch.cuda.max_memory_allocated()/1024**2,2),peak_reserved_mb=round(torch.cuda.max_memory_reserved()/1024**2,2),triangles=len(mesh.faces),closed=bool(mesh.is_watertight),views={})
            renderer=SurfaceRenderer(mesh,clay=True);renders[mode]={};alpha[mode]={}
            try:
                for r in roles:
                    rgba=renderer.render(matrices[r],512);a=rgba[:,:,3]>.5;ref=np.asarray(images[r])[:,:,3]>128
                    values=dict(silhouette_iou=float((a&ref).sum()/max(1,(a|ref).sum())))
                    if r in masks:
                        head=select_head(parts['detections'].get(r,[]));yy,xx=np.nonzero(ref);object_area=max(1,np.ptp(xx)*np.ptp(yy));box=np.asarray(head['box']) if head else np.zeros(4)
                        if head and np.prod(box[2:]-box[:2])/object_area<.35:values['head']=head_band_error(np.asarray(images[r])[:,:,3],a,masks[r])
                        else:values['head']=dict(valid=False,reason='Target head is ambiguous relative to the complete object.')
                    record['views'][r]=values;renders[mode][r]=Image.fromarray(np.uint8(np.clip(rgba,0,1)*255));alpha[mode][r]=a
            finally:renderer.close()
            report['variants'][mode]=record;save();print('MEASURED',case,mode,record['wall_seconds'],record['peak_allocated_mb'],flush=True)
        report['source_assets_unchanged']=all(hashlib.sha256((folder/f).read_bytes()).hexdigest()==digest for f,digest in hashes.items());report['assessment']=assess_scale_candidate(report);save();summary[case]=report
        canvas=Image.new('RGB',(1080,1150),'#151923');draw=ImageDraw.Draw(canvas)
        for col,label in enumerate(('Referência','Original · cinza','Escala comum · cinza')):draw.text((col*360+5,10),label,font=font,fill='white')
        for row,r in enumerate(('front','left','right')):
            head=select_head(parts['detections'].get(r,[]));box=np.asarray(head['box']) if head else np.array([100,50,410,260]);center=(box[:2]+box[2:])/2;edge=max(box[2:]-box[:2])*1.5;crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
            for col,image in enumerate((images[r],renders['original'][r],renders['shared'][r])):
                tile=image.crop(crop).resize((350,350),Image.Resampling.NEAREST);bg=Image.new('RGB',(350,350),'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(col*360+5,60+row*360))
        canvas.save(out/'comparison.jpg',quality=95)
        (args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')

if __name__=='__main__':run_exclusive(main)
