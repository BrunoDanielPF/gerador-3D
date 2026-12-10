"""Experimental detector critique of rendered heads; never an approval oracle."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import torch
from PIL import Image,ImageDraw
from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
from app.parts import PART_MODEL,PART_REVISION,np_box_area

def iou(a,b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return intersection/max(1,np_box_area(a)+np_box_area(b)-intersection)

p=argparse.ArgumentParser();p.add_argument('comparison',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
args.output.mkdir(parents=True,exist_ok=True);sheet=Image.open(args.comparison).convert('RGB')
processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION)
model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION).eval().to('cuda')
records=[];canvas=Image.new('RGB',(1536,2*425),'#151923');draw=ImageDraw.Draw(canvas);started=time.monotonic()
for row,stage in ((1,'before'),(2,'after')):
    for col,role in enumerate(('front_left','back_left','back_right','front_right')):
        image=sheet.crop((col*384,row*425+40,(col+1)*384,row*425+424))
        inputs=processor(images=image,text='an animal nose. a muzzle.',return_tensors='pt').to('cuda')
        with torch.inference_mode():outputs=model(**inputs)
        result=processor.post_process_grounded_object_detection(outputs,inputs.input_ids,threshold=.20,text_threshold=.2,target_sizes=[(384,384)])[0]
        candidates=[{'box':b.cpu().tolist(),'score':float(s),'label':l} for b,s,l in zip(result['boxes'],result['scores'],result['text_labels'])
                    if ('nose' in l or 'muzzle' in l) and .03<np_box_area(b.cpu().tolist())/384**2<.35]
        selected=[]
        for d in sorted(candidates,key=lambda d:-d['score']):
            if all(iou(d['box'],s['box'])<.3 for s in selected):selected.append(d)
        status='potential_duplicate' if len(selected)>1 else 'inconclusive' if not selected else 'no_duplicate_detected'
        records.append({'stage':stage,'role':role,'status':status,'count':len(selected),'detections':selected})
        painter=ImageDraw.Draw(image)
        for d in selected:painter.rectangle(d['box'],outline='red',width=2)
        x=col*384;y=(row-1)*425;canvas.paste(image,(x,y+40));draw.text((x+8,y+10),stage+' '+role+': '+str(len(selected)),fill='white')
report={'model':PART_MODEL,'revision':PART_REVISION,'seconds':time.monotonic()-started,'results':records,
        'limitations':'Hypotheses from a generic detector; missed or spurious detections do not prove semantic correctness.'}
(args.output/'critique.json').write_text(json.dumps(report,indent=2));canvas.save(args.output/'critique.png')
print(json.dumps([{k:r[k] for k in ('stage','role','count','status')} for r in records],indent=2))
