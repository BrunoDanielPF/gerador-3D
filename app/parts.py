"""Optional local text-guided detection, with explicit confidence/shape gates."""
import gc,json,time
from pathlib import Path
from PIL import Image,ImageDraw

PART_MODEL='IDEA-Research/grounding-dino-tiny'
PART_REVISION='a2bb814dd30d776dcf7e30523b00659f4f141c71'

def detect_reference_parts(references,output,notify=lambda s:None):
    import torch
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval()
    start=time.monotonic();records={};canvas=Image.new('RGB',(512*4,550*2),'#151923');draw=ImageDraw.Draw(canvas)
    roles=['front','front_left','left','back_left','back','back_right','right','front_right']
    try:
        model.to(device)
        for i,role in enumerate(roles):
            notify('Localizando cabeça e rodas: '+role)
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA')
            image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'))
            inputs=processor(images=image,text='an animal head. a wheel.',return_tensors='pt').to(device)
            with torch.inference_mode():outputs=model(**inputs)
            result=processor.post_process_grounded_object_detection(outputs,inputs.input_ids,threshold=.20,text_threshold=.20,target_sizes=[image.size[::-1]])[0]
            records[role]=[{'box':box.cpu().tolist(),'score':float(score),'label':label}
                           for box,score,label in zip(result['boxes'],result['scores'],result['text_labels'])]
            tile=image.copy();annotation=ImageDraw.Draw(tile)
            for item in records[role]:
                annotation.rectangle(item['box'],outline='red' if 'head' in item['label'] else 'blue',width=2)
                annotation.text(tuple(item['box'][:2]),f"{item['label']} {item['score']:.2f}",fill='black')
            x=i%4*512;y=i//4*550;canvas.paste(tile,(x,y+30));draw.text((x+10,y+10),role,fill='white')
        landmarks={}
        for role in ('front','front_left','front_right'):
            head=select_head(records[role])
            if head is None:continue
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA')
            box=np_round_box(head['box']);crop=rgba.crop(box).resize((512,512))
            image=Image.new('RGB',(512,512),'white');image.paste(crop,mask=crop.getchannel('A'))
            inputs=processor(images=image,text='an animal nose. a muzzle.',return_tensors='pt').to(device)
            with torch.inference_mode():outputs=model(**inputs)
            result=processor.post_process_grounded_object_detection(outputs,inputs.input_ids,threshold=.18,text_threshold=.2,target_sizes=[(512,512)])[0]
            items=[{'box':b.cpu().tolist(),'score':float(s),'label':l} for b,s,l in zip(result['boxes'],result['scores'],result['text_labels'])]
            nose=select_nose(items)
            if nose:
                center=[(nose['box'][0]+nose['box'][2])/2,(nose['box'][1]+nose['box'][3])/2]
                landmarks[role]={'nose':[box[0]+center[0]*(box[2]-box[0])/512,box[1]+center[1]*(box[3]-box[1])/512],
                                 'nose_box':[box[0]+nose['box'][0]*(box[2]-box[0])/512,box[1]+nose['box'][1]*(box[3]-box[1])/512,
                                             box[0]+nose['box'][2]*(box[2]-box[0])/512,box[1]+nose['box'][3]*(box[3]-box[1])/512],
                                 'score':nose['score'],'method':'local detector on the selected head crop'}
        report={'model':PART_MODEL,'revision':PART_REVISION,'device':device,'seconds':round(time.monotonic()-start,2),
                'landmarks':landmarks,
                'detections':records,'limitations':'Bounding boxes are hypotheses, not semantic masks or proof of pose correctness.'}
        (output/'parts.json').write_text(json.dumps(report,indent=2),encoding='utf-8');canvas.save(output/'parts.png')
        return report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()

def select_head(detections,size=(512,512)):
    candidates=[];w,h=size
    for item in detections:
        x0,y0,x1,y1=item['box'];area=(x1-x0)*(y1-y0)/(w*h)
        if 'head' in item['label'] and item['score']>=.25 and .008<area<.35 and (y0+y1)/2<h*.52:
            candidates.append(item)
    # The detector may also label the whole animal as "head". Prefer a nested
    # confident head box over a much larger enclosing animal/body hypothesis.
    precise=[]
    for outer in candidates:
        a=np_box_area(outer['box']);contained=False
        for inner in candidates:
            if inner is outer:continue
            x0,y0,x1,y1=outer['box'];u0,v0,u1,v1=inner['box']
            overlap=max(0,min(x1,u1)-max(x0,u0))*max(0,min(y1,v1)-max(y0,v0))
            inner_area=np_box_area(inner['box'])
            if inner_area<a*.75 and overlap>inner_area*.9 and inner['score']>=outer['score']*.6:contained=True
        if not contained:precise.append(outer)
    return max(precise,key=lambda d:d['score']) if precise else None

def np_box_area(box):
    return max(0,box[2]-box[0])*max(0,box[3]-box[1])

def np_round_box(box):return tuple(round(v) for v in box)

def select_nose(items):
    candidates=[d for d in items if ('nose' in d['label'] or 'muzzle' in d['label']) and d['score']>=.20
                and .03<np_box_area(d['box'])/512**2<.35 and (d['box'][1]+d['box'][3])/2>512*.4]
    return max(candidates,key=lambda d:d['score']) if candidates else None


def detect_head_accessories(references,parts,output,notify=lambda s:None):
    """Separate local hypotheses for fruit, scarf and ears around a detected head."""
    import torch
    import numpy as np
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION)
    model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval()
    device='cuda' if torch.cuda.is_available() else 'cpu';records={}
    try:
        model.to(device)
        for role,items in parts['detections'].items():
            head=select_head(items)
            if head is None:continue
            notify('Identificando orelhas e acessórios: '+role)
            box=np.array(head['box']);w,h=box[2:]-box[:2]
            crop_box=np.rint([box[0]-.25*w,max(0,box[1]-.45*h),box[2]+.25*w,box[3]+.55*h]).astype(int)
            rgba=Image.open(Path(references)/f'{role}.png').convert('RGBA').crop(tuple(crop_box)).resize((512,512))
            image=Image.new('RGB',(512,512),'white');image.paste(rgba,mask=rgba.getchannel('A'))
            inputs=processor(images=image,text='an orange fruit. an animal ear. a scarf.',return_tensors='pt').to(device)
            with torch.inference_mode():result=model(**inputs)
            found=processor.post_process_grounded_object_detection(result,inputs.input_ids,threshold=.20,text_threshold=.20,target_sizes=[(512,512)])[0]
            records[role]=[]
            for b,s,label in zip(found['boxes'],found['scores'],found['text_labels']):
                b=b.cpu().numpy().reshape(2,2);b=(b/512*(crop_box[2:]-crop_box[:2])+crop_box[:2]).ravel()
                area=np_box_area(b);ratio=area/max(1,w*h);center=(b[:2]+b[2:])/2
                kind='fruit' if 'fruit' in label else 'scarf' if 'scarf' in label else 'ear' if 'ear' in label else None
                if kind is None or not .002<ratio<(.25 if kind=='fruit' else .65):continue
                if kind=='fruit' and center[1]>(box[1]+box[3])/2:continue
                if kind=='scarf' and center[1]<(box[1]+box[3])/2:continue
                records[role].append(dict(box=b.tolist(),score=float(s),label=label,kind=kind))
        report=dict(model=PART_MODEL,revision=PART_REVISION,views=records)
        Path(output).write_text(json.dumps(report,indent=2),encoding='utf-8');return report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()
