"""Run the bounded head shape/paint assessment on a preserved local job."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from app.head_cycle import run_cycle
from app.generation_lock import run_exclusive

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args();run_exclusive(lambda:run_cycle(args.job,args.output))
