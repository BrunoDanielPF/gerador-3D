"""Local, box-prompted region segmentation with conservative mask acceptance.

Predicted masks remain hypotheses. Scores are the model's own estimates, not
measured correctness. No image is sent to an inference service.
"""
import gc,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from app.parts import select_head

MASK_MODEL='facebook/sam-vit-base'
MASK_REVISION='70c1a07f894ebb5b307fd9eaaee97b9dfc16068f'


def accept_region_mask(mask,alpha,box,score,positive_points=(),negative_points=(),fill_holes=True):
    from scipy.ndimage import binary_fill_holes
    # Dark facial marks are often predicted as holes. A head region is a solid
    # surface: retain interior details while respecting authored transparency.
    mask=np.asarray(mask,bool)
    if fill_holes:mask=binary_fill_holes(mask)
    mask=mask&(np.asarray(alpha)>128)
    x0,y0,x1,y1=np.asarray(box,float);area=max(1,(x1-x0)*(y1-y0))
    yy,xx=np.nonzero(mask)
    if not len(xx):return None,{'accepted':False,'reason':'empty'}
    margin=np.array([x1-x0,y1-y0])*.12
    inside=(xx>=x0-margin[0])&(xx<=x1+margin[0])&(yy>=y0-margin[1])&(yy<=y1+margin[1])
    leak=1-float(inside.mean());ratio=float(mask.sum()/area)
    def hits(points):
        if not len(points):return np.zeros(0,bool)
        xy=np.clip(np.rint(points).astype(int),0,511)
        return mask[xy[:,1],xy[:,0]]
    prompt_ok=bool(hits(positive_points).all() and not hits(negative_points).any())
    accepted=bool(score>=.80 and .35<=ratio<=1.4 and leak<=.025 and prompt_ok)
    report=dict(accepted=accepted,score=float(score),area_ratio=ratio,outside_fraction=leak,
                prompt_consistent=prompt_ok,
                reason='passed size/containment/prompt gates' if accepted else 'prompt inconsistent' if not prompt_ok else 'low confidence or implausible extent')
    return (mask if accepted else None),report


def segment_head_regions(references,parts,output,notify=lambda s:None,accessories=None,head_selections=None):
    import torch
    from transformers import SamModel,SamProcessor
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION)
    model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval()
    device='cuda' if torch.cuda.is_available() else 'cpu';started=time.monotonic()
    canvas=Image.new('RGB',(2048,1100),'#151923');draw=ImageDraw.Draw(canvas);records={}
    roles=('front','front_left','left','back_left','back','back_right','right','front_right')
    try:
        model.to(device)
        for i,role in enumerate(roles):
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA')
            image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'));head=(head_selections.get(role) if head_selections is not None else select_head(parts['detections'].get(role,[])))
            tile=np.array(image).copy();records[role]={'accepted':False,'reason':'No confident head detection.'}
            if head:
                notify('Separando contorno da cabeça: '+role)
                box=np.array(head['box']);cx=(box[0]+box[2])/2;cy=(box[1]+box[3])/2
                points=[[cx,cy],[cx,max(0,box[1]-12)],[cx,min(511,box[3]+12)]]
                for item in (accessories or {}).get('views',{}).get(role,[]):
                    if item['kind'] in ('fruit','scarf'):
                        b=np.array(item['box']);points.append(((b[:2]+b[2:])/2).tolist())
                inputs=processor(images=image,input_boxes=[[box.tolist()]],input_points=[[points]],input_labels=[[[1]+[0]*(len(points)-1)]],return_tensors='pt').to(device)
                with torch.inference_mode():result=model(**inputs,multimask_output=True)
                masks=processor.image_processor.post_process_masks(result.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy()
                scores=result.iou_scores[0,0].cpu().numpy();candidates=[]
                for mask,score in zip(masks,scores):
                    accepted,report=accept_region_mask(mask,np.array(rgba)[:,:,3],box,score,[points[0]],points[1:])
                    candidates.append((accepted,report))
                usable=[candidate for candidate in candidates if candidate[0] is not None]
                if usable:
                    selected,report=max(usable,key=lambda x:x[1]['score']);filename=f'head-{role}.png'
                    Image.fromarray(np.uint8(selected)*255).save(output/filename)
                    records[role]=dict(report,file=filename,box=box.tolist(),candidates=[r for _,r in candidates])
                    tile[selected]=np.uint8(tile[selected]*.55+np.array([60,220,130])*.45)
                else:records[role]=dict(accepted=False,reason='No candidate passed mask gates.',candidates=[r for _,r in candidates])
                del result,inputs
            x=i%4*512;y=i//4*550;canvas.paste(Image.fromarray(tile),(x,y+30));draw.text((x+10,y+10),role+' | '+('accepted' if records[role]['accepted'] else 'fallback'),fill='white')
        canvas.save(output/'region-masks.png')
        report=dict(model=MASK_MODEL,revision=MASK_REVISION,device=device,seconds=round(time.monotonic()-started,2),views=records,accessory_prompts=bool(accessories),
                    selection_source='experimental explicit selections' if head_selections is not None else 'legacy detector selection',
                    limitations=['Box/point prompted masks, not ground truth','One prominent head','Missing or rejected masks retain the previous method'])
        (output/'regions.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()


def load_region_masks(folder):
    folder=Path(folder);report=json.loads((folder/'regions.json').read_text(encoding='utf-8'))
    return {role:np.array(Image.open(folder/item['file']).convert('L')) for role,item in report['views'].items() if item.get('accepted')}


def closed_eye_regions(image,head_mask,nose_box=None):
    """Conservative dark-mark candidates for stylized CLOSED eyes, not a classifier.

    Require the expected candidate count in callers. Outside this narrow
    appearance contract, preserve the existing projection.
    """
    return [feature['box'] for feature in closed_eye_features(image,head_mask,nose_box)]


def closed_eye_features(image,head_mask,nose_box=None,min_aspect=1):
    """Return measurable dark-mark properties; scores are not semantic certainty."""
    import cv2
    mask=np.asarray(head_mask)>128;yy,xx=np.nonzero(mask)
    if not len(xx):return []
    x0,x1=xx.min(),xx.max();y0,y1=yy.min(),yy.max();w=x1-x0;h=y1-y0
    inner=cv2.erode(mask.astype('uint8'),np.ones((5,5),np.uint8))>0
    rgb=np.array(image.convert('RGB'),float)/255;dark=(rgb.mean(axis=2)<.25)&inner
    _,labels,stats,centroids=cv2.connectedComponentsWithStats(dark.astype('uint8'),8);features=[]
    for index,(b,c) in enumerate(zip(stats[1:],centroids[1:]),1):
        x,y,bw,bh,area=b;relative=(c[1]-y0)/max(1,h)
        if not (.12<relative<.5 and .0005<area/max(1,mask.sum())<.025 and min_aspect<=bw/max(1,bh)<=7):continue
        if nose_box is not None:
            nose=np.array(nose_box);margin=(nose[2:]-nose[:2])*.12
            if np.all((c>=nose[:2]+margin)&(c<=nose[2:]-margin)):continue
        padding=max(2,w*.025)
        box=[float(x-padding),float(y-padding),float(x+bw+padding),float(y+bh+padding)]
        gray=rgb.mean(axis=2);component=labels==index
        surround=cv2.dilate(component.astype('uint8'),np.ones((7,7),np.uint8))>0
        surround&=mask&(~component)
        contrast=float(gray[surround].mean()-gray[component].mean()) if surround.any() else 0
        features.append(dict(box=box,center=c.tolist(),dark_pixels=int(area),aspect=float(bw/max(1,bh)),
                             contrast=contrast,method='dark connected component inside predicted head mask'))
    return sorted(features,key=lambda f:f['box'][0])
