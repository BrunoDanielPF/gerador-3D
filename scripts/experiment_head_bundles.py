"""Local head/ear/accessory bundles, with explicit selection and omissions."""
import argparse,gc,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from app.parts import PART_MODEL,PART_REVISION,select_head,np_box_area
from app.character_selection import select_upper_character_heads
from app.region_masks import MASK_MODEL,MASK_REVISION,accept_region_mask,load_region_masks
from app.region_bundle import accessory_candidate,deduplicate_parts,compose_head_bundle
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES,ROLES


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,value):Path(p).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')


def main():
    import torch
    from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection,SamModel,SamProcessor
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False);records={};images={};selections={}
    manifest=dict(status='running',detector=PART_MODEL,detector_revision=PART_REVISION,sam=MASK_MODEL,sam_revision=MASK_REVISION,prompt='an ear. a hat. an orange fruit with leaves. a scarf. a fishing rod.',bundle_intent=['head_core','ear','hat','fruit'],excluded_intent=['scarf','rod'],source_sha256={},applied_to_final_model=False)
    processor=AutoProcessor.from_pretrained(PART_MODEL,revision=PART_REVISION);model=AutoModelForZeroShotObjectDetection.from_pretrained(PART_MODEL,revision=PART_REVISION,use_safetensors=True).eval().to('cuda')
    try:
        for case,ident in CASES.items():
            folder=ROOT/'data/models'/ident;meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));parts=json.loads((folder/'parts.json').read_text(encoding='utf-8')) if (folder/'parts.json').exists() else dict(detections={});images[case]={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};boxes={r:images[case][r].getchannel('A').getbbox() for r in ROLES}
            compact,compact_report=select_upper_character_heads(parts['detections'],boxes) if meta.get('wheel_structure',{}).get('applied') else ({},None)
            records[case]=dict(source=ident,views={},selection_profile='localized legacy head; compact upper-character fallback only with accepted wheel structure',compact_selection=compact_report);selections[case]={}
            paths=[folder/'metadata.json',*(folder/'references'/f'{r}.png' for r in ROLES)]
            if (folder/'parts.json').exists():paths.append(folder/'parts.json')
            manifest['source_sha256'].update({str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in paths})
            for role in ROLES:
                image=images[case][role];head=select_head(parts['detections'].get(role,[]));object_area=np_box_area(boxes[role])
                if head is None or np_box_area(head['box'])/max(1,object_area)>.35:head=compact.get(role)
                selections[case][role]=head
                if head:
                    b=np.asarray(head['box']);w,h=b[2:]-b[:2];crop=np.rint([b[0]-.5*w,b[1]-.8*h,b[2]+.5*w,b[3]+.4*h]).astype(int)
                else:crop=np.array([0,0,512,512])
                patch=image.crop(tuple(crop)).resize((512,512));rgb=Image.new('RGB',(512,512),'white');rgb.paste(patch,mask=patch.getchannel('A'))
                inputs=processor(images=rgb,text=manifest['prompt'],return_tensors='pt').to('cuda')
                with torch.inference_mode():prediction=model(**inputs)
                found=processor.post_process_grounded_object_detection(prediction,inputs.input_ids,threshold=.25,text_threshold=.25,target_sizes=[(512,512)])[0];raw=[]
                for box,score,label in zip(found['boxes'],found['scores'],found['text_labels']):
                    local=box.cpu().numpy().reshape(2,2);global_box=(local/512*(crop[2:]-crop[:2])+crop[:2]).ravel();raw.append(dict(box=global_box.tolist(),score=float(score),label=label))
                candidates=deduplicate_parts([v for item in raw if (v:=accessory_candidate(item,head['box'])) is not None]) if head else []
                records[case]['views'][role]=dict(head=head,crop=crop.tolist(),raw=raw,components=candidates);print(case,role,'head',bool(head),[(c['kind'],round(c['score'],2)) for c in candidates],flush=True)
            save(args.output/'detections.json',records);save(args.output/'manifest.json',manifest)
    finally:
        del model;gc.collect();torch.cuda.empty_cache()
    processor=SamProcessor.from_pretrained(MASK_MODEL,revision=MASK_REVISION);model=SamModel.from_pretrained(MASK_MODEL,revision=MASK_REVISION,use_safetensors=True).eval().to('cuda');font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    def segment(image,box):
        rgba=np.asarray(image);center=((np.asarray(box)[:2]+np.asarray(box)[2:])/2).tolist();rgb=Image.new('RGB',image.size,'white');rgb.paste(image,mask=image.getchannel('A'));inputs=processor(images=rgb,input_boxes=[[box]],input_points=[[[center]]],input_labels=[[[1]]],return_tensors='pt').to('cuda')
        with torch.inference_mode():prediction=model(**inputs,multimask_output=True)
        predicted=processor.image_processor.post_process_masks(prediction.pred_masks.cpu(),inputs['original_sizes'].cpu(),inputs['reshaped_input_sizes'].cpu())[0][0].numpy();scores=prediction.iou_scores[0,0].cpu().numpy();usable=[];reports=[]
        for mask,score in zip(predicted,scores):
            accepted,report=accept_region_mask(mask,rgba[:,:,3],box,score,[center]);reports.append(report)
            if accepted is not None:usable.append((float(score),accepted))
        return (max(usable,key=lambda x:x[0])[1] if usable else None),reports
    try:
        for case,record in records.items():
            out=args.output/case;out.mkdir();(out/'masks').mkdir();board=Image.new('RGB',(2048,1100),'#151923');draw=ImageDraw.Draw(board);old_folder=ROOT/'data/models'/record['source']/'diagnostics/regions';old=load_region_masks(old_folder) if (old_folder/'regions.json').exists() else {}
            for i,role in enumerate(ROLES):
                entry=record['views'][role];image=images[case][role];rgb=np.array(image.convert('RGB'));head=entry['head'];entry['accepted']=False
                if head:
                    core,core_report=segment(image,head['box']);entry['core_segmentation']=core_report;segments=[];part_reports=[]
                    for component in entry['components']:
                        mask,details=segment(image,component['box']);segments.append(dict(kind=component['kind'],mask=mask));part_reports.append(dict(component,accepted=mask is not None,segmentation=details))
                    entry['component_segmentation']=part_reports
                    if core is not None:
                        bundle,composition=compose_head_bundle(core,segments,np.asarray(image)[:,:,3]);entry.update(composition=composition,accepted=composition['accepted'])
                        if entry['accepted']:
                            Image.fromarray(np.uint8(bundle)*255).save(out/'masks'/f'{role}.png');entry['bundle_bbox']=list(Image.fromarray(np.uint8(bundle)*255).getbbox());entry['mask_sha256']=sha(out/'masks'/f'{role}.png');rgb[bundle]=np.uint8(rgb[bundle]*.55+np.array([30,210,110])*.45)
                        if role in old:
                            entry['legacy_pixels']=int((old[role]>128).sum());entry['new_vs_legacy_iou']=float((bundle&(old[role]>128)).sum()/max(1,(bundle|(old[role]>128)).sum()))
                x=i%4*512;y=i//4*550;board.paste(Image.fromarray(rgb),(x,y+30));draw.text((x+5,y+4),role+' '+('candidate' if entry['accepted'] else 'abstained'),font=font,fill='white')
                print('MASK',case,role,entry['accepted'],flush=True)
            record.update(accepted_roles=[r for r,v in record['views'].items() if v['accepted']],limitation='Explicit head+ear+hat+fruit union. Scarf/rod hypotheses excluded from the intended bundle. Candidate masks still require visual/identity review; no automatic production change.');board.save(out/'comparison.jpg',quality=94);save(out/'report.json',record);save(args.output/'summary.json',records)
        manifest.update(status='completed',source_unchanged=all(sha(ROOT/f)==value for f,value in manifest['source_sha256'].items()));save(args.output/'manifest.json',manifest)
    finally:
        del model;gc.collect();torch.cuda.empty_cache()


if __name__=='__main__':run_exclusive(main)
