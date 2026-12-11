"""Conservative observed panel masks and cross-view body paint; no hole filling."""
import gc
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion, map_coordinates


def artwork_guard(texture):
    """Protect existing dark marks and high-contrast edges, including their margins.

    This conservative contrast guard also protects shadows and UV seams. It is
    not semantic recognition of a paw or a guarantee for every possible decal.
    """
    from scipy.ndimage import maximum_filter,minimum_filter
    rgb=np.asarray(texture.convert('RGB'),float)/255
    contrast=(maximum_filter(rgb,size=(3,3,1))-minimum_filter(rgb,size=(3,3,1))).max(axis=2)
    return binary_dilation((rgb.max(axis=2)<.60)|(contrast>.16),iterations=2)


def panel_candidates(image, vehicle_box, exclusions):
    """Warm panel hypothesis for this experiment, not a universal body classifier."""
    rgba=np.asarray(image.convert('RGBA'));rgb=rgba[:,:,:3]/255
    yy,xx=np.indices(rgba.shape[:2]);x0,y0,x1,y1=vehicle_box
    area=(xx>x0)&(xx<x1)&(yy>y0+.23*(y1-y0))&(yy<y1-.05*(y1-y0))
    warm=(rgb[:,:,0]>.42)&(rgb[:,:,1]>.18)&(rgb[:,:,2]>.025)&(rgb[:,:,0]>rgb[:,:,1])&(rgb[:,:,1]>rgb[:,:,2]*1.12)
    valid=area&warm&(rgba[:,:,3]>240)&~binary_dilation(exclusions,iterations=5)
    return binary_erosion(valid,iterations=2)


def segment_body_panels(references, detections, spare_masks, output):
    import torch
    from transformers import SamProcessor,SamModel
    from pathlib import Path
    from app.region_masks import MASK_MODEL,MASK_REVISION
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION)
    model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval()
    device='cuda' if torch.cuda.is_available() else 'cpu';model.to(device)
    masks={};reports={}
    try:
        for role,image in references.items():
            raw=detections[role]['raw'];cars=[d for d in raw if 'car' in d['label'] and not any(word in d['label'] for word in ('door','wheel','window')) and d['score']>=.25 and d['box'][1]>image.height*.30]
            if not cars:
                reports[role]=dict(accepted=False,reason='No localized vehicle-body box.');continue
            car=max(cars,key=lambda d:d['score']);excluded=spare_masks[role].copy();negative=[]
            yy,xx=np.nonzero(spare_masks[role])
            if len(xx):negative.append([float(np.median(xx)),float(np.median(yy))])
            for d in raw:
                if d['score']<.28 or not any(word in d['label'] for word in ('window','wheel','tail light')):continue
                x0,y0,x1,y1=np.clip(np.rint(d['box']).astype(int),0,511)
                excluded[y0:y1+1,x0:x1+1]=True;negative.append([(x0+x1)/2,(y0+y1)/2])
            seed=panel_candidates(image,car['box'],excluded);yy,xx=np.nonzero(seed)
            if len(xx)<40:
                reports[role]=dict(accepted=False,reason='Insufficient panel seeds.');continue
            # Sample separated panel seeds in horizontal bands, without manual coordinates.
            points=[]
            for portion in np.array_split(np.argsort(xx),4):
                if len(portion):
                    target=np.array([np.median(xx[portion]),np.median(yy[portion])]);dist=(xx[portion]-target[0])**2+(yy[portion]-target[1])**2;idx=portion[np.argmin(dist)];points.append([int(xx[idx]),int(yy[idx])])
            rgb=Image.new('RGB',image.size,'white');rgb.paste(image,mask=image.getchannel('A'))
            inputs=processor(images=rgb,input_boxes=[[car['box']]],input_points=[[points+negative]],input_labels=[[[1]*len(points)+[0]*len(negative)]],return_tensors='pt').to(device)
            with torch.inference_mode():prediction=model(**inputs,multimask_output=True)
            predicted=processor.image_processor.post_process_masks(prediction.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy()
            scores=prediction.iou_scores[0,0].cpu().numpy();candidates=[]
            for mask,score in zip(predicted,scores):
                panel=binary_erosion(mask&seed,iterations=1)
                support=float((mask&seed).sum()/max(1,seed.sum()))
                accepted=bool(score>=.80 and support>=.35 and panel.sum()>=100)
                candidates.append((panel,dict(accepted=accepted,score=float(score),seed_support=support,pixels=int(panel.sum()))))
            usable=[v for v in candidates if v[1]['accepted']]
            reports[role]=dict(accepted=bool(usable),box=car['box'],positive_points=points,negative_points=negative,candidates=[v[1] for v in candidates])
            if usable:
                panel,record=max(usable,key=lambda v:v[1]['seed_support']);masks[role]=panel;reports[role]['selected']=record;Image.fromarray(np.uint8(panel)*255).save(output/f'{role}.png')
        return masks,dict(views=reports,accepted=len(masks)==len(references),model=MASK_MODEL,revision=MASK_REVISION,limitation='Warm painted-panel hypothesis plus box/point-prompted SAM. Windows, lamps, wheels and spare are excluded; unobserved pixels are never filled. Not a general semantic classifier.')
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()


def observed_body_layer(points,normals,colors,parameters,sampler,body_masks,spare_masks,protected,max_disagreement=.12,*,coherent_sources=False):
    """Two visible, independently masked, agreeing sources; abstain on spare overlap."""
    x,y,z,radius,width=np.asarray(parameters,float)
    region=(np.linalg.norm(points[:,:2]-[x,y],axis=1)<radius*1.6)&(np.abs(points[:,2]-z)<width*2.5)&~protected
    index=np.flatnonzero(region);samples=[];valid=[];contradicted=np.zeros(len(index),bool)
    for role,color,weight,facing in sampler.observations(points[index],normals[index]):
        matrix=next(v[3] for v in sampler.views if v[0]==role);clip=np.c_[points[index],np.ones(len(index))]@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*[.5,-.5]+.5)*511
        visible=weight>.0001
        tire=map_coordinates(binary_dilation(spare_masks[role],iterations=5).astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
        body=map_coordinates(body_masks[role].astype(float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
        contradicted|=visible&tire;samples.append(color);valid.append(visible&body&~tire)
    output=colors.copy();accepted=np.zeros(len(index),bool);replacement=np.zeros((len(index),3));best=np.full(len(index),np.inf);pair_support=[np.zeros(len(index),bool) for _ in samples]
    for i in range(len(samples)):
        for j in range(i):
            disagreement=np.max(np.abs(samples[i]-samples[j]),axis=1)
            compatible=valid[i]&valid[j]&~contradicted&(disagreement<=max_disagreement)
            pair_support[i]|=compatible;pair_support[j]|=compatible
            use=compatible&(disagreement<best)
            replacement[use]=(samples[i][use]+samples[j][use])/2;best[use]=disagreement[use];accepted|=use
    eligible=int(accepted.sum());source_regions=[]
    if coherent_sources:
        # One observed source per left/right, upper/lower patch; leave unsupported
        # pixels untouched instead of switching sources inside a painted mark.
        groups=(points[index,0]>x).astype(int)+2*(points[index,1]>y).astype(int)
        applied=np.zeros(len(index),bool)
        for group in range(4):
            scope=(groups==group)&accepted
            counts=[int((scope&v).sum()) for v in pair_support]
            if not counts or max(counts)==0:continue
            source=int(np.argmax(counts));use=scope&pair_support[source]
            replacement[use]=samples[source][use];applied|=use
            source_regions.append(dict(region=group,role=sampler.views[source][0],texels=int(use.sum())))
        accepted=applied
    output[index[accepted]]=replacement[accepted]
    changed=np.zeros(len(points),bool);changed[index[accepted]]=True
    return output,changed,dict(candidate_texels=len(index),two_view_eligible_texels=eligible,two_view_body_texels=int(accepted.sum()),source_regions=source_regions,coherent_sources=coherent_sources,spare_overlap_rejected=int(contradicted.sum()),protected_unchanged=bool(np.array_equal(output[protected],colors[protected])),outside_scope_unchanged=bool(np.array_equal(output[~changed],colors[~changed])),estimated_colors=False,max_rgb_disagreement=max_disagreement)
