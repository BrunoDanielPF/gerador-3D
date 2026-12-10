"""Experimental per-wheel image masks and part-conditioned texture sampling."""
import gc,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import map_coordinates
from app.vehicle_structure import select_road_wheels
from app.region_masks import accept_region_mask,MASK_MODEL,MASK_REVISION


class WheelMasks(dict):
    def __init__(self):
        super().__init__();self.subregions={}


def segment_road_wheels(references,detections,output,notify=lambda s:None):
    import torch
    from transformers import SamModel,SamProcessor
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION)
    model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval()
    device='cuda' if torch.cuda.is_available() else 'cpu';started=time.monotonic();records={};masks=WheelMasks();priors={}
    canvas=Image.new('RGB',(1024,552),'#151923');draw=ImageDraw.Draw(canvas)
    try:
        model.to(device)
        for column,(role,side) in enumerate((('left',1),('right',-1))):
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA');image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'))
            tile=np.array(image).copy();items=select_road_wheels(detections.get(role,[]));items.sort(key=lambda d:(d['box'][0]+d['box'][2])*side)
            for rear,item in enumerate(items):
                group=rear*2+(0 if side==-1 else 1);box=np.asarray(item['box']);center=(box[:2]+box[2:])/2
                notify('Delimitando roda '+role+(' traseira' if rear else ' dianteira'))
                points=[center.tolist(),[center[0],max(0,box[1]-8)],[center[0],min(511,box[3]+8)]]
                inputs=processor(images=image,input_boxes=[[box.tolist()]],input_points=[[points]],input_labels=[[[1,0,0]]],return_tensors='pt').to(device)
                with torch.inference_mode():result=model(**inputs,multimask_output=True)
                predicted=processor.image_processor.post_process_masks(result.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy()
                scores=result.iou_scores[0,0].cpu().numpy();candidates=[]
                for mask,score in zip(predicted,scores):
                    mask,report=accept_region_mask(mask,np.array(rgba)[:,:,3],box,score,[points[0]],points[1:])
                    candidates.append((mask,report))
                usable=[v for v in candidates if v[0] is not None]
                key=str(group);records[key]=dict(role=role,box=box.tolist(),accepted=False,candidates=[v[1] for v in candidates])
                if usable:
                    mask,report=max(usable,key=lambda v:v[1]['score']);file=f'wheel-{group}.png';Image.fromarray(np.uint8(mask)*255).save(output/file)
                    masks[group]=(role,mask);yy,xx=np.indices(mask.shape);r=np.sqrt(((xx-center[0])/max(1,(box[2]-box[0])/2))**2+((yy-center[1])/max(1,(box[3]-box[1])/2))**2)
                    rgb=np.asarray(image)/255
                    masks.subregions[group*2+1]=mask&(r>.70)
                    masks.subregions[group*2+2]=mask&(r<.60)
                    for part,region in ((group*2+1,mask&(r>.75)),(group*2+2,mask&(r<.50))):
                        values=rgb[region];priors[part]=np.median(values,axis=0).tolist() if len(values)>8 else None
                    records[key].update(report,file=file,role=role,box=box.tolist(),priors={str(i):priors[i] for i in (group*2+1,group*2+2)})
                    tile[mask]=np.uint8(tile[mask]*.5+np.array([40,200,150])*.5)
                del result,inputs
            canvas.paste(Image.fromarray(tile),(column*512,40));draw.text((column*512+10,12),role,fill='white')
        canvas.save(output/'wheel-masks.png');report=dict(model=MASK_MODEL,revision=MASK_REVISION,seconds=round(time.monotonic()-started,2),views=records,
                applied=False,scope='four road wheels only; spare and tail excluded',source_gates='tire r>.70; hub r<.60 inside accepted instance mask',limitations=['SAM masks are hypotheses','Tire/hub source split is an estimated ellipse, not independent semantic segmentation','Unobserved surfaces use a measured per-wheel color prior'])
        (output/'wheels.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        if len(masks)!=4 or any(value is None for value in priors.values()):return None,report
        report['applied']=True;(output/'wheels.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return (masks,priors),report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()


class WheelPaintSampler:
    """Reject incompatible sources for known wheel IDs; retain the body sampler."""
    def __init__(self,base,masks,priors,scope="four road wheels; body unchanged"):
        self.base=base;self.masks=masks;self.priors=priors;self.coverage=base.coverage;self.scope=scope
        self.subregions=getattr(masks,'subregions',{})

    def sample_surface_parts(self,points,normals,part_ids):
        colors=self.base.sample_surface(points,normals);before=colors.copy()
        wheel=part_ids>0;indices=np.flatnonzero(wheel);ids=part_ids[wheel];p=points[wheel];n=normals[wheel]
        if any(int(i) not in self.priors for i in np.unique(ids)):raise ValueError('Unknown wheel identity.')
        best=np.zeros(len(indices));rejected=np.zeros(len(indices),bool);accepted=np.zeros(len(indices),bool)
        for part in np.unique(ids):colors[indices[ids==part]]=self.priors[int(part)]
        for role,color,weight,facing in self.base.observations(p,n):
            view=next(v for v in self.base.views if v[0]==role);matrix=view[3]
            clip=np.column_stack([p,np.ones(len(p))])@matrix.T;ndc=clip[:,:2]/clip[:,3:4]
            xy=(ndc*np.array([.5,-.5])+.5)*511
            allowed=np.zeros(len(p),bool)
            for group,(source_role,mask) in self.masks.items():
                if role!=source_role:continue
                inside=map_coordinates(mask.astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
                instance=((ids-1)//2==group)&inside
                if self.subregions:
                    for part in (group*2+1,group*2+2):
                        region=self.subregions.get(part)
                        if region is not None:
                            part_inside=map_coordinates(region.astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
                            allowed|=instance&(ids==part)&part_inside
                else:allowed|=instance
            rejected|=(weight>.0001)&(~allowed)
            use=allowed&(weight>best)&(weight>.0001);colors[indices[use]]=color[use];best[use]=weight[use];accepted|=use
        self.last_labels=self.base.last_labels.copy()
        self.last_observed=getattr(self.base,'last_observed',self.last_labels>=0).copy();self.last_observed[indices]=accepted
        self.last_protected=getattr(self.base,'last_protected',np.zeros(len(points),bool))|wheel
        self.last_report=dict(self.base.last_report,wheel_paint=dict(applied=True,scope=self.scope,
            wheel_texels=len(indices),observed_fraction=float(accepted.mean()) if len(indices) else 0,
            material_prior_fraction=float((~accepted).mean()) if len(indices) else 0,
            incompatible_source_candidate_fraction=float(rejected.mean()) if len(indices) else 0,
            changed_fraction=float((np.max(np.abs(colors[wheel]-before[wheel]),axis=1)>1/255).mean()) if len(indices) else 0,
            identity='part IDs carried through LOD and UV; nearest source mask gate',
            source_subregions=bool(self.subregions),
            limitations='Tire/hub source split is an estimated ellipse; priors are inferred flat colors, not recovered hidden texture'))
        diagnostic=np.tile([.2,.25,.35],(len(points),1));diagnostic[indices]=[1,.55,.05];diagnostic[indices[accepted]]=[.1,.8,.35]
        self.last_diagnostics=dict(self.base.last_diagnostics,**{'wheel-paint-sources':diagnostic})
        return colors
