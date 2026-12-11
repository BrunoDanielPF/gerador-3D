"""Detect and segment lateral vehicle panels; abstain on non-vehicle controls."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from app.components import detect_components
from app.body_paint import segment_body_panels
from app.generation_lock import run_exclusive

CASES=dict(capy='58e682a2-907f-4925-98d4-373c755b190e',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee',chest='ab425c5c-d447-4f1c-a1bb-5158c958e35c')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    folders={case:ROOT/'data/models'/ident for case,ident in CASES.items()}
    detected=detect_components(folders,args.output/'detections',roles=('left','right'),prompt='a car body. a car. a car window. a wheel. a spare tire. a tail light.',notify=lambda s:print(s,flush=True))
    summary={}
    for case,folder in folders.items():
        views=detected['cases'][case];context={}
        for role in ('left','right'):
            raw=views[role]['raw'];cars=[d for d in raw if 'car' in d['label'] and not any(w in d['label'] for w in ('wheel','window')) and d['score']>=.35 and d['box'][1]>153]
            wheels=[]
            for d in raw:
                if 'wheel' not in d['label'] or d['score']<.30:continue
                center=(np.array(d['box'][:2])+d['box'][2:])/2
                if center[1]<300 or any(np.linalg.norm(center-c)<30 for c in wheels):continue
                wheels.append(center)
            context[role]=bool(cars and len(wheels)>=2)
        record=dict(source=folder.name,context=context,accepted=False)
        if all(context.values()):
            refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in views};spare={r:np.zeros((512,512),bool) for r in views}
            for role in views:
                for d in views[role]['raw']:
                    if 'spare' not in d['label'] or d['score']<.25:continue
                    x0,y0,x1,y1=np.clip(np.rint(d['box']).astype(int),0,511);spare[role][y0:y1+1,x0:x1+1]=True
            masks,segmentation=segment_body_panels(refs,views,spare,args.output/case/'masks');record.update(accepted=segmentation['accepted'],segmentation=segmentation)
            record['reference_sha256']={r:hashlib.sha256((folder/'references'/f'{r}.png').read_bytes()).hexdigest() for r in views}
        else:record['reason']='Two lateral vehicle contexts with distinct low wheels are required.'
        summary[case]=record;print(case,record['accepted'],flush=True)
        (args.output/'report.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__=='__main__':run_exclusive(main)
