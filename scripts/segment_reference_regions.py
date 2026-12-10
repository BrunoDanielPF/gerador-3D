import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.region_masks import segment_head_regions
p=argparse.ArgumentParser();p.add_argument('references',type=Path);p.add_argument('--parts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--detect-accessories',action='store_true');args=p.parse_args()
parts=json.loads(args.parts.read_text(encoding='utf-8'))
accessories=None
if args.detect_accessories:
    from app.parts import detect_head_accessories
    args.output.mkdir(parents=True,exist_ok=True)
    accessories=detect_head_accessories(args.references,parts,args.output/'accessories.json',notify=lambda s:print(s,flush=True))
report=segment_head_regions(args.references,parts,args.output,notify=lambda s:print(s,flush=True),accessories=accessories)
print(json.dumps({'seconds':report['seconds'],'accepted':[r for r,v in report['views'].items() if v['accepted']]},indent=2),flush=True)
