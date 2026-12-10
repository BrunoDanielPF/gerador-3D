"""Detect named components on preserved development cases with the local GPU."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.components import detect_components,PROMPT
from app.generation_lock import run_exclusive


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--prompt',default=PROMPT);p.add_argument('--roles',nargs='+',default=['front','back_left','back','back_right'],choices=['front','front_left','left','back_left','back','back_right','right','front_right']);args=p.parse_args()
    ids=dict(capy='58586698-fe2e-4c0a-8507-299597fc7e84',cat='70563453-41f7-4c18-99b0-1822614d8890',fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee',chest='ab425c5c-d447-4f1c-a1bb-5158c958e35c')
    detect_components({k:ROOT/'data/models'/v for k,v in ids.items()},args.output,roles=tuple(args.roles),prompt=args.prompt,notify=lambda s:print(s,flush=True))


if __name__=='__main__':run_exclusive(main)
