"""Local neural facial-mark hypotheses on enlarged crops, never approval."""
import argparse,gc,hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw
from app.parts import PART_MODEL,PART_REVISION,select_head,np_box_area
from app.generation_lock import run_exclusive

CASES=dict(capy='58e682a2-907f-4925-98d4-373c755b190e',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee')


def main():
    import torch
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--prompt',default='an eye. a nose. a mouth.');args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION);model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval().to('cuda');summary={};started=time.monotonic()
    try:
        for case,ident in CASES.items():
            folder=ROOT/'data/models'/ident;parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));records={};board=Image.new('RGB',(1536,550),'#151923');draw=ImageDraw.Draw(board)
            for col,role in enumerate(('front','front_left','front_right')):
                rgba=Image.open(folder/'references'/f'{role}.png').convert('RGBA');yy,xx=np.nonzero(np.asarray(rgba)[:,:,3]>128);object_area=max(1,np.ptp(xx)*np.ptp(yy));head=select_head(parts['detections'].get(role,[]));identity_confirmed=True
                if head is None or np_box_area(head['box'])/object_area>.35:
                    possible=[d for d in parts['detections'].get(role,[]) if 'head' in d['label'] and d['score']>=.20 and .015<np_box_area(d['box'])/object_area<.30]
                    if len(possible)!=1:records[role]=dict(accepted=False,reason='No unique localized crop hypothesis.');continue
                    head=possible[0];identity_confirmed=False
                b=np.asarray(head['box']);center=(b[:2]+b[2:])/2;edge=max(b[2:]-b[:2])*1.15;crop=np.rint(np.r_[center-edge/2,center+edge/2]).astype(int);patch=rgba.crop(tuple(crop)).resize((512,512));image=Image.new('RGB',(512,512),'white');image.paste(patch,mask=patch.getchannel('A'))
                inputs=processor(images=image,text=args.prompt,return_tensors='pt').to('cuda')
                with torch.inference_mode():outputs=model(**inputs)
                found=processor.post_process_grounded_object_detection(outputs,inputs.input_ids,threshold=.25,text_threshold=.25,target_sizes=[(512,512)])[0];items=[];painter=ImageDraw.Draw(image)
                for box,score,label in zip(found['boxes'],found['scores'],found['text_labels']):
                    local=box.cpu().numpy();global_box=np.r_[crop[:2]+local[:2]*(crop[2:]-crop[:2])/512,crop[:2]+local[2:]*(crop[2:]-crop[:2])/512]
                    items.append(dict(label=label,score=float(score),box=global_box.tolist(),crop_box=local.tolist()));painter.rectangle(local.tolist(),outline='red',width=2);painter.text(tuple(local[:2]),label+' '+str(round(float(score),2)),fill='black')
                records[role]=dict(crop=crop.tolist(),head_box=head['box'],head_score=head['score'],crop_identity_confirmed=identity_confirmed,detections=items,reference_sha256=hashlib.sha256((folder/'references'/f'{role}.png').read_bytes()).hexdigest(),accepted_for_automatic_repair=False)
                board.paste(image,(col*512,30));draw.text((col*512+8,6),role+' | neural hypotheses',fill='white');print(case,role,[(d['label'],round(d['score'],2)) for d in items],flush=True)
            summary[case]=dict(source=ident,views=records);board.save(args.output/(case+'.jpg'),quality=94)
            (args.output/'report.json').write_text(json.dumps(dict(model=PART_MODEL,revision=PART_REVISION,prompt=args.prompt,cases=summary,seconds=time.monotonic()-started,applied_to_final_model=False,limitation='Generic text-grounded detector, not a specialist facial landmark model. Enlarged crops can hallucinate or miss marks; unconfirmed crop identity never authorizes repair.'),indent=2),encoding='utf-8')
    finally:
        del model;gc.collect();torch.cuda.empty_cache()


if __name__=='__main__':run_exclusive(main)
