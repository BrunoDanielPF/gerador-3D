"""Experimental source masks and multi-view identity for a visible hat."""
import gc,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import map_coordinates
from app.parts import PART_MODEL,PART_REVISION,np_box_area
from app.region_masks import MASK_MODEL,MASK_REVISION,accept_region_mask

HAT_PART_ID=20


def select_hat(items,object_box):
    if object_box is None:return None
    x,y,u,v=object_box;height=max(1,v-y);width=max(1,u-x);area=height*width;selected=[]
    for item in items:
        b=np.asarray(item['box'],float);bw,bh=b[2:]-b[:2];cx,cy=(b[:2]+b[2:])/2
        if ('hat' in item['label'] and item['score']>=.35 and .015<np_box_area(b)/area<.30 and
            0<bh<height*.38 and width*.18<bw<width*1.1 and y<=cy<y+height*.35):selected.append(item)
    return max(selected,key=lambda d:d['score']) if selected else None


def segment_hat(references,output,notify=lambda s:None):
    import torch
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection,SamProcessor,SamModel
    output=Path(output);output.mkdir(parents=True,exist_ok=True);roles=('front','left','back','right')
    device='cuda' if torch.cuda.is_available() else 'cpu';start=time.monotonic();records={};images={}
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION)
    model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval().to(device)
    try:
        for role in roles:
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA');image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'));images[role]=(rgba,image)
            notify('Localizando chapéu: '+role);inputs=processor(images=image,text='a hat. a human face.',return_tensors='pt').to(device)
            with torch.inference_mode():result=model(**inputs)
            found=processor.post_process_grounded_object_detection(result,inputs.input_ids,threshold=.20,text_threshold=.20,target_sizes=[image.size[::-1]])[0]
            items=[dict(box=b.cpu().tolist(),score=float(s),label=l) for b,s,l in zip(found['boxes'],found['scores'],found['text_labels'])]
            head=select_hat(items,rgba.getchannel('A').getbbox())
            faces=[d for d in items if 'face' in d['label'] and d['score']>=.35 and head is not None and (d['box'][1]+d['box'][3])/2>head['box'][1]+(head['box'][3]-head['box'][1])*.35]
            face=max(faces,key=lambda d:d['score']) if faces else None
            records[role]=dict(detections=items,selected=head,excluded_face=face,accepted=False,reason='No confident compact hat hypothesis.' if head is None else 'Mask pending.')
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION)
    model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval().to(device);masks={}
    canvas=Image.new('RGB',(2048,552),'#151923');draw=ImageDraw.Draw(canvas)
    try:
        for i,role in enumerate(roles):
            rgba,image=images[role];record=records[role];tile=np.asarray(image).copy();selected=record['selected']
            if selected:
                notify('Separando chapéu e rosto: '+role);box=np.asarray(selected['box']);center=(box[:2]+box[2:])/2
                points=[[center[0],box[1]+(box[3]-box[1])*.22],[center[0],min(511,box[3]+12)]]
                if record['excluded_face']:
                    b=np.asarray(record['excluded_face']['box']);points.append(((b[:2]+b[2:])/2).tolist())
                inputs=processor(images=image,input_boxes=[[box.tolist()]],input_points=[[points]],input_labels=[[[1]+[0]*(len(points)-1)]],return_tensors='pt').to(device)
                with torch.inference_mode():result=model(**inputs,multimask_output=True)
                predicted=processor.image_processor.post_process_masks(result.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy();scores=result.iou_scores[0,0].cpu().numpy();usable=[];candidates=[]
                for mask,score in zip(predicted,scores):
                    mask,report=accept_region_mask(mask,np.asarray(rgba)[:,:,3],box,score,[points[0]],points[1:],fill_holes=False)
                    candidates.append(report)
                    if mask is not None:usable.append((mask,report))
                record['candidates']=candidates
                if usable:
                    mask,report=max(usable,key=lambda v:v[1]['score']);masks[role]=mask;filename=f'hat-{role}.png';Image.fromarray(np.uint8(mask)*255).save(output/filename)
                    record.update(report,file=filename);tile[mask]=np.uint8(tile[mask]*.5+np.array([40,200,145])*.5)
                else:record.update(accepted=False,reason='Mask candidates failed confidence/containment/face-exclusion checks.')
                del result,inputs
            canvas.paste(Image.fromarray(tile),(i*512,40));draw.text((i*512+12,12),role+' | '+('accepted' if record['accepted'] else 'abstained'),fill='white')
        canvas.save(output/'hat-masks.png');report=dict(model=PART_MODEL,mask_model=MASK_MODEL,seconds=round(time.monotonic()-start,2),views=records,masks_ready=len(masks)==4,production_applied=False,limitations=['One visible hat','Boxes/masks are hypotheses, not semantic ground truth','Canonical cameras may misalign part boundaries'])
        (output/'regions.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return (masks if len(masks)==4 else None),report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()


class MultiViewRegion:
    def __init__(self,masks,views,min_votes=3,visible_surfaces=None,extent=1):
        self.masks=masks;self.views=views;self.min_votes=min_votes;self.visible_surfaces=visible_surfaces or {};self.extent=extent
        if len(set(masks)&set(views))<min_votes:raise ValueError('Insufficient independent views for region identity.')

    def votes(self,points):
        votes=np.zeros(len(points),int)
        for role,mask in self.masks.items():
            if role not in self.views:continue
            matrix=self.views[role][2];clip=np.column_stack([points,np.ones(len(points))])@matrix.T
            safe=np.where(np.abs(clip[:,3])>1e-8,clip[:,3],1e-8);xy=(clip[:,:2]/safe[:,None]*np.array([.5,-.5])+.5)*511
            inside=map_coordinates(np.asarray(mask,float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            votes+=inside&(clip[:,3]>0)
        return votes

    def mask(self,points):
        selected=self.votes(points)>=self.min_votes
        for role,depth in self.visible_surfaces.items():
            if role not in self.masks or role not in self.views:continue
            clip=np.column_stack([points,np.ones(len(points))])@self.views[role][2].T
            safe=np.where(np.abs(clip[:,3])>1e-8,clip[:,3],1e-8)
            xy=(clip[:,:2]/safe[:,None]*np.array([.5,-.5])+.5)*511
            inside=map_coordinates(np.asarray(self.masks[role],float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            surface=np.column_stack([map_coordinates(depth[:,:,c],[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0) for c in range(3)])
            visible=(map_coordinates(depth[:,:,3],[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5)&(clip[:,3]>0)&(np.linalg.norm(surface-points,axis=1)<self.extent*.015)
            selected&=~(visible&(~inside))
        return selected


def label_region_triangles(mesh,region,part_id=HAT_PART_ID,whole_triangles=False):
    """Split only part boundaries, retaining original positions and normals."""
    import trimesh
    chosen=region.mask(mesh.triangles_center)
    if whole_triangles:chosen&=region.mask(mesh.triangles.reshape(-1,3)).reshape(-1,3).all(axis=1)
    fraction=float(chosen.mean())
    if chosen.sum()<8 or fraction>.30:raise ValueError('Hat surface is absent or implausibly large.')
    labels=np.asarray(mesh.vertex_attributes.get('_PART_ID',np.zeros(len(mesh.vertices))),int).reshape(-1)
    face_labels=labels[mesh.faces]
    if np.any(np.ptp(face_labels,axis=1)!=0):raise ValueError('Input triangles already cross part identities.')
    face_labels=face_labels[:,0].copy();face_labels[chosen]=part_id
    pairs=np.column_stack([mesh.faces.ravel(),np.repeat(face_labels,3)])
    unique,inverse=np.unique(pairs,axis=0,return_inverse=True);mapping=unique[:,0]
    result=trimesh.Trimesh(mesh.vertices[mapping],inverse.reshape(-1,3),vertex_normals=mesh.vertex_normals[mapping],process=False)
    result.vertex_attributes['_PART_ID']=unique[:,1].astype('float32')[:,None]
    result.visual.vertex_colors=mesh.visual.vertex_colors[mapping] if mesh.visual.kind=='vertex' else np.tile([183,123,62,255],(len(mapping),1))
    result.metadata=mesh.metadata.copy()
    return result,dict(part_id=part_id,selected_triangles=int(chosen.sum()),selected_fraction=fraction,whole_triangle_required=whole_triangles,independent_votes=region.min_votes,visible_contradiction_veto=bool(region.visible_surfaces),positions_preserved=True,normals_preserved=True)


class MaskedRegionSampler:
    def __init__(self,base,masks,fallback,part_id=HAT_PART_ID,preserve_unobserved=False):
        self.base=base;self.masks=masks;self.fallback=np.asarray(fallback);self.part_id=part_id;self.coverage=base.coverage;self.preserve_unobserved=preserve_unobserved

    def sample_surface_parts(self,points,normals,ids):
        colors=self.base.sample_surface(points,normals);before=colors.copy();selected=ids==self.part_id;indices=np.flatnonzero(selected);p=points[selected];n=normals[selected]
        best=np.zeros(len(indices));rejected=np.zeros(len(indices),bool)
        if not self.preserve_unobserved:colors[selected]=self.fallback
        for role,color,weight,facing in self.base.observations(p,n):
            if role not in self.masks:continue
            matrix=next(v[3] for v in self.base.views if v[0]==role);clip=np.column_stack([p,np.ones(len(p))])@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5)*511
            allowed=map_coordinates(np.asarray(self.masks[role],float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            rejected|=(weight>.0001)&(~allowed);use=allowed&(weight>best)&(weight>.0001)
            colors[indices[use]]=color[use];best[use]=weight[use]
        self.last_labels=self.base.last_labels.copy();self.last_report=dict(self.base.last_report,masked_region=dict(part_id=self.part_id,texels=len(indices),source_observed_fraction=float((best>0).mean()) if len(indices) else 0,prior_fraction=float((best==0).mean()) if len(indices) and not self.preserve_unobserved else 0,unobserved_preserved_fraction=float((best==0).mean()) if len(indices) and self.preserve_unobserved else 0,rejected_candidate_fraction=float(rejected.mean()) if len(indices) else 0,changed_fraction=float((np.max(np.abs(colors[selected]-before[selected]),axis=1)>1/255).mean()) if len(indices) else 0,scope='hat only; other regions preserved',limitations='3D region is multi-view mask consensus; unobserved details retain baseline painting' if self.preserve_unobserved else '3D region is multi-view mask consensus; hidden details use an inferred flat color'))
        diagnostic=np.tile([.2,.25,.35],(len(points),1));diagnostic[selected]=[1,.55,.05];diagnostic[indices[best>0]]=[.1,.8,.35]
        self.last_diagnostics=dict(self.base.last_diagnostics,**{'hat-paint-sources':diagnostic})
        return colors
