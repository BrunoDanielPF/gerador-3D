import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from app.parts import detect_reference_parts
p=argparse.ArgumentParser();p.add_argument('references',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
report=detect_reference_parts(args.references,args.output,notify=lambda s:print(s,flush=True))
print('Part detection complete:',report['seconds'],flush=True)
