"""Paint-only spare component layer; original body and geometry stay fixed."""
import gc,json
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
from app.region_masks import MASK_MODEL,MASK_REVISION,accept_region_mask


def body_source_without_spare(image,mask):
    """Estimate hidden body colors from same-row neighbors; keep observations fixed."""
    from scipy.ndimage import binary_dilation
    rgba=np.asarray(image.convert('RGBA'));rgb=rgba[:,:,:3]/255;excluded=binary_dilation(mask,iterations=3)
    output=rgb.copy();valid=np.zeros(mask.shape,bool)
    for y in range(mask.shape[0]):
        xs=np.flatnonzero(excluded[y])
        if not len(xs):continue
        left,right=int(xs.min()),int(xs.max())
        samples=[]
        for indices in (np.arange(max(0,left-16),max(0,left-2)),np.arange(min(512,right+3),min(512,right+17))):
            values=rgb[y,indices];alpha=rgba[y,indices,3]>230
            # Do not spread near-black outlines or saturated red rear lamps.
            usable=alpha&(values.mean(1)>.15)&~((values[:,0]-values[:,1]>.35)&(values[:,1]<.35))
            samples.append(np.median(values[usable],axis=0) if usable.sum()>=3 else None)
        if samples[0] is None and samples[1] is None:continue
        if samples[0] is None:samples[0]=samples[1]
        if samples[1] is None:samples[1]=samples[0]
        t=(xs-left)/max(1,right-left);output[y,xs]=samples[0]*(1-t[:,None])+samples[1]*t[:,None];valid[y,xs]=True
    return output,valid,excluded


def repair_body_projection(points,normals,colors,labels,parameters,matrix,source,valid):
    x,y,z,radius,width=np.asarray(parameters,float);radial=np.linalg.norm(points[:,:2]-[x,y],axis=1)/radius
    near=(radial<1.5)&(np.abs(points[:,2]-z)<width*2.5)&(labels==0)
    # Never erase original frontal wheel artwork if the mask vote abstained.
    protected=(spare_membership(points,normals,parameters)>0)&(normals[:,2]<-.65)
    clip=np.column_stack([points,np.ones(len(points))])@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*[.5,-.5]+.5)*511
    inferred=map_coordinates(valid.astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
    selected=near&~protected&inferred&(clip[:,3]>0)
    result=colors.copy();sampled=np.column_stack([map_coordinates(source[:,:,c],[xy[selected,1],xy[selected,0]],order=1,mode='nearest') for c in range(3)])
    result[selected]=sampled
    return result,selected,dict(estimated_body_texels=int(selected.sum()),outside_scope_unchanged=bool(np.array_equal(result[~selected],colors[~selected])),
        limitation='Hidden body colors are estimated from source-image row neighbors. This removes spare graphics from a local body source; it does not reconstruct hidden geometry or texture.')


def segment_spare_sources(references,selections,output):
    import torch
    from transformers import SamModel,SamProcessor
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION)
    model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval();device='cuda' if torch.cuda.is_available() else 'cpu'
    masks={};reports={}
    try:
        model.to(device)
        for role,item in selections.items():
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA');image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'))
            box=np.asarray(item['box']);center=(box[:2]+box[2:])/2
            inputs=processor(images=image,input_boxes=[[box.tolist()]],return_tensors='pt').to(device)
            with torch.inference_mode():prediction=model(**inputs,multimask_output=True)
            predicted=processor.image_processor.post_process_masks(prediction.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy();scores=prediction.iou_scores[0,0].cpu().numpy();candidates=[]
            for mask,score in zip(predicted,scores):
                accepted,report=accept_region_mask(mask,np.asarray(rgba)[:,:,3],box,score,[center.tolist()])
                if accepted is not None:
                    yy,xx=np.nonzero(accepted);span=np.array([np.ptp(xx),np.ptp(yy)])/(box[2:]-box[:2]);report['span_fraction']=span.tolist()
                    if np.min(span)<.70:accepted=None;report.update(accepted=False,reason='Mask covers only an inner fragment of the spare.')
                candidates.append((accepted,report))
            usable=[c for c in candidates if c[0] is not None];reports[role]=dict(candidates=[c[1] for c in candidates],accepted=bool(usable))
            if usable:
                mask,report=max(usable,key=lambda c:c[1]['score']);masks[role]=mask;Image.fromarray(np.uint8(mask)*255).save(output/f'{role}.png');reports[role]['selected']=report
        report=dict(model=MASK_MODEL,revision=MASK_REVISION,views=reports,accepted=len(masks)==3,
                    limitation='SAM masks and confidence are hypotheses. Filling mask holes preserves intentional marks such as the paw.')
        (output/'masks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        return masks,report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()


def box_registration(predicted,observed,max_shift=8,max_scale=.15):
    predicted=np.asarray(predicted,float);observed=np.asarray(observed,float)
    size=predicted[2:]-predicted[:2];target=observed[2:]-observed[:2]
    if min(*size,*target)<=0:raise ValueError('Invalid component boxes.')
    scale=target/size;center=(predicted[:2]+predicted[2:])/2;destination=(observed[:2]+observed[2:])/2;shift=destination-center
    accepted=bool(np.max(np.abs(shift))<=max_shift and np.max(np.abs(scale-1))<=max_scale)
    # Pixel-space box correction as a clip-space transform, without changing eye.
    transform=np.eye(4);transform[0,0]=scale[0];transform[1,1]=scale[1]
    translation=destination-scale*center
    transform[0,3]=2*translation[0]/511+scale[0]-1
    transform[1,3]=1-scale[1]-2*translation[1]/511
    return transform,dict(accepted=accepted,scale=scale.tolist(),center_shift_pixels=shift.tolist(),
                          limitation='Component-only image-plane registration from boxes; global cameras and physical depth are unchanged.')


def spare_membership(points,normals,parameters):
    x,y,z,radius,width=np.asarray(parameters,float)
    radial=np.linalg.norm(points[:,:2]-[x,y],axis=1)/radius
    inside=(radial<=1.03)&(np.abs(points[:,2]-z)<=width*.65)
    hub=inside&(radial<.63)&(points[:,2]<z)&(normals[:,2]<-.35)
    labels=np.zeros(len(points),int);labels[inside]=9;labels[hub]=10
    return labels


def spare_surface_votes(points,normals,parameters,sampler,masks):
    """Require positive visible component evidence and no visible contradiction."""
    from scipy.ndimage import binary_dilation
    x,y,z,radius,width=np.asarray(parameters,float);radial=np.linalg.norm(points[:,:2]-[x,y],axis=1)/radius
    near=(radial<=1.25)&(np.abs(points[:,2]-z)<=width*1.75)
    indices=np.flatnonzero(near);positive=np.zeros(len(indices),int);negative=np.zeros(len(indices),int);body_votes=np.zeros(len(indices),int)
    for role,color,weight,facing in sampler.observations(points[indices],normals[indices]):
        matrix=next(v[3] for v in sampler.views if v[0]==role);clip=np.column_stack([points[indices],np.ones(len(indices))])@matrix.T
        xy=(clip[:,:2]/clip[:,3:4]*[.5,-.5]+.5)*511
        inside=map_coordinates(masks[role].astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
        expanded=map_coordinates(binary_dilation(masks[role],iterations=5).astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
        visible=weight>.0001;positive+=visible&inside;negative+=visible&~inside;body_votes+=visible&~expanded
    accepted=indices[(positive>0)&(negative==0)];labels=np.zeros(len(points),int);labels[indices]=-1
    confirmed_body=indices[(positive==0)&(body_votes>=2)];labels[confirmed_body]=0;labels[accepted]=9
    hub=(radial[accepted]<.63)&(points[accepted,2]<z)&(normals[accepted,2]<-.35);labels[accepted[hub]]=10
    return labels,dict(positive_visible_texels=int((positive>0).sum()),contradicted_texels=int((negative>0).sum()),
        accepted_texels=len(accepted),confirmed_body_texels=len(confirmed_body),uncertain_texels=int((labels<0).sum()),
        limitation='Unseen or contradictory surfaces are explicitly unknown (-1). Body needs two visible observations outside expanded spare masks; geometric neighborhood is still a prior.')


def spare_color_layer(points,normals,colors,parameters,sampler,masks,boxes,priors,labels=None):
    labels=spare_membership(np.asarray(points),np.asarray(normals),parameters) if labels is None else np.asarray(labels);selected=np.flatnonzero(labels>0)
    output=np.asarray(colors).copy();accepted=np.zeros(len(selected),bool);best=np.zeros(len(selected));sources=np.full(len(selected),-1)
    # Existing frontal artwork is already coherent: do not recreate the paw
    # or introduce a new orange disk boundary while cleaning the side band.
    protected=(labels[selected]==10)|((normals[selected,2]<-.65)&(points[selected,2]<parameters[2]))
    output[selected[~protected]]=priors[9]
    for index,(role,color,weight,facing) in enumerate(sampler.observations(points[selected],normals[selected])):
        view=next(v for v in sampler.views if v[0]==role);matrix=view[3];p=points[selected]
        clip=np.column_stack([p,np.ones(len(p))])@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5)*511
        inside=map_coordinates(masks[role].astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
        box=np.asarray(boxes[role]);center=(box[:2]+box[2:])/2;radius=(box[2:]-box[:2])/2
        radial=np.linalg.norm((xy-center)/radius,axis=1)
        # One frontal hub source retains one coherent paw. Other views supply
        # only the tire band; no car-window/leaf pixels may enter either part.
        allowed=inside&(~protected)&(labels[selected]==9)&(radial>.70)
        use=allowed&(weight>best)&(weight>.0001)
        output[selected[use]]=color[use];best[use]=weight[use];accepted|=use;sources[use]=index
    editable=~protected
    return output,labels,dict(spare_texels=len(selected),editable_band_texels=int(editable.sum()),preserved_front_texels=int(protected.sum()),
        observed_fraction=float(accepted[editable].mean()) if editable.any() else 0,
        estimated_fraction=float((~accepted[editable]).mean()) if editable.any() else 0,body_unchanged=bool(np.array_equal(output[labels<=0],colors[labels<=0])),
        uncertain_unchanged=bool(np.array_equal(output[labels<0],colors[labels<0])),
        frontal_artwork_unchanged=bool(np.array_equal(output[selected[protected]],colors[selected[protected]])),
        changed_spare_fraction=float((np.max(np.abs(output[selected]-colors[selected]),axis=1)>1/255).mean()) if len(selected) else 0,
        source_subregions='tire r>.70 from three masks; original hub and frontal artwork preserved',
        limitation='Existing neural shape is labelled by an approximate fitted cylinder, not separated into animation-ready parts. Hidden tire areas use a measured flat prior.')
