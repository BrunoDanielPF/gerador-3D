"""Local component hypotheses with context/extent gates and explicit abstention."""
import gc,json,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from app.parts import PART_MODEL,PART_REVISION,np_box_area

PROMPT='a car. a wooden chest. a person. a spare tire. an animal tail. a boot. a lock. a hinge.'


def component_candidates(items,role,alpha,vehicle_context=False):
    yy,xx=np.nonzero(np.asarray(alpha)>128)
    if not len(xx):return []
    object_area=max(1,(xx.max()-xx.min())*(yy.max()-yy.min()))
    vehicles=[d for d in items if d['label'].strip()=='a car' and d['score']>=(.20 if vehicle_context else .30) and np_box_area(d['box'])/object_area>.25]
    records=[]
    for item in items:
        kinds=[k for k,word in [('spare','spare tire'),('tail','tail'),('boot','boot'),('lock','lock'),('hinge','hinge')] if word in item['label']]
        if len(kinds)!=1:continue
        kind=kinds[0];box=np.asarray(item['box']);w,h=box[2:]-box[:2];center=(box[:2]+box[2:])/2
        area=np_box_area(box)/object_area
        accepted=bool(item['score']>=.30 and min(w,h)>=5 and .0005<area<dict(spare=.22,tail=.35,boot=.18,lock=.08,hinge=.05)[kind])
        reason='Confidence and extent gates passed.' if accepted else 'Low confidence or implausible component extent.'
        if kind=='spare':
            accepted=accepted and role in ('back','back_left','back_right') and bool(vehicles) and (.55 if role=='back' else .35)<w/max(h,1)<1.5
            if accepted:
                vehicle=max(vehicles,key=lambda v:v['score']);b=np.asarray(vehicle['box']);vw,vh=b[2:]-b[:2]
                accepted=bool(b[1]+.20*vh<center[1]<b[3]-.15*vh)
                if role=='back':accepted=accepted and abs(center[0]-(b[0]+b[2])/2)<.18*vw
            if not accepted:reason='Spare needs rear view, vehicle context and a plausible elevated compact wheel.'
        records.append(dict(item,kind=kind,accepted=bool(accepted),area_fraction=float(area),reason=reason))
    return records


def confirm_spare_component(views,alphas):
    """Require local evidence in all three rear views and two vehicle contexts."""
    vehicle_roles=[r for r,v in views.items() if any(d['label'].strip()=='a car' and d['score']>=.30 for d in v['raw'])]
    report=dict(accepted=False,vehicle_context_roles=vehicle_roles,views={},
                limitation='Three-view component boxes remain hypotheses; mask and geometric cross-validation are separate gates.')
    if len(vehicle_roles)<2:return None,dict(report,reason='Vehicle context is not supported in two images.')
    selections={}
    for role in ('back','back_left','back_right'):
        candidates=component_candidates(views.get(role,{}).get('raw',[]),role,alphas[role],vehicle_context=True)
        candidates=[c for c in candidates if c['kind']=='spare' and c['accepted']]
        candidates.sort(key=lambda c:c['score'],reverse=True)
        report['views'][role]=candidates
        if not candidates:return None,dict(report,reason='No accepted spare in '+role+'.')
        if len(candidates)>1 and candidates[1]['score']>candidates[0]['score']*.8:return None,dict(report,reason='Ambiguous spare instances in '+role+'.')
        selections[role]=candidates[0]
    return selections,dict(report,accepted=True,reason='Three rear component observations and repeated vehicle context passed.')


def detect_components(cases,output,roles=('front','back_left','back','back_right'),notify=print,prompt=PROMPT):
    import torch
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    if (output/'components.json').exists():raise FileExistsError('Use a fresh component output folder.')
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION)
    model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval()
    device='cuda' if torch.cuda.is_available() else 'cpu';started=time.monotonic();records={}
    try:
        model.to(device)
        for name,folder in cases.items():
            records[name]={};canvas=Image.new('RGB',(1024,1080),'#151923');draw=ImageDraw.Draw(canvas)
            for index,role in enumerate(roles):
                rgba=Image.open(Path(folder)/'references'/f'{role}.png').convert('RGBA');image=Image.new('RGB',rgba.size,'white');image.paste(rgba,mask=rgba.getchannel('A'))
                inputs=processor(images=image,text=prompt,return_tensors='pt').to(device)
                with torch.inference_mode():prediction=model(**inputs)
                found=processor.post_process_grounded_object_detection(prediction,inputs.input_ids,threshold=.20,text_threshold=.20,target_sizes=[image.size[::-1]])[0]
                raw=[dict(box=b.cpu().tolist(),score=float(s),label=l) for b,s,l in zip(found['boxes'],found['scores'],found['text_labels'])]
                candidates=component_candidates(raw,role,np.asarray(rgba)[:,:,3]);records[name][role]=dict(raw=raw,components=candidates)
                tile=image.copy();d=ImageDraw.Draw(tile)
                for item in candidates:
                    d.rectangle(item['box'],outline='green' if item['accepted'] else 'red',width=2);d.text(tuple(item['box'][:2]),f"{item['kind']} {item['score']:.2f}",fill='black')
                x=index%2*512;y=index//2*540;canvas.paste(tile,(x,y+25));draw.text((x+8,y+5),role,fill='white')
                notify(name+' '+role+' '+str([(c['kind'],round(c['score'],2),c['accepted']) for c in candidates]))
            canvas.save(output/f'{name}-components.jpg',quality=94)
        report=dict(model=PART_MODEL,revision=PART_REVISION,prompt=prompt,seconds=round(time.monotonic()-started,2),cases=records,
                    limitation='Local detector boxes and scores are hypotheses, not masks or proof of semantic identity. No geometry or painting is changed.')
        (output/'components.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return report
    finally:
        del model;gc.collect()
        if torch.cuda.is_available():torch.cuda.empty_cache()
