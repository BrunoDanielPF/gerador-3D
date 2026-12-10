"""SAM mask experiment using the explicitly selected upper character heads."""
import json,sys
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.character_selection import select_upper_character_heads
from app.region_masks import segment_head_regions
from app.generation_lock import run_exclusive


def main():
    for name,job in [('cat','70563453-41f7-4c18-99b0-1822614d8890'),('capy','58586698-fe2e-4c0a-8507-299597fc7e84')]:
        folder=ROOT/'data/models'/job;parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'))
        boxes={p.stem:list(Image.open(p).getchannel('A').getbbox()) for p in (folder/'references').glob('*.png') if p.stem in parts['detections']}
        selected,selection=select_upper_character_heads(parts['detections'],boxes)
        out=ROOT/'data/experiments/semantic-structure-v2'/name
        report=segment_head_regions(folder/'references',parts,out,notify=lambda s: print(name,s,flush=True),head_selections=selected)
        (out/'selection.json').write_text(json.dumps(selection,indent=2),encoding='utf-8')
        print(name,'accepted',list(r for r,item in report['views'].items() if item['accepted']),flush=True)


if __name__=='__main__':run_exclusive(main)
