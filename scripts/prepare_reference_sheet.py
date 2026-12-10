"""Prepare an explicitly ordered 4x2 model reference sheet."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from app.reference_sheet import prepare_reference_sheet
p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
prepare_reference_sheet(args.image,args.output,notify=lambda role:print('Prepared',role,flush=True))
