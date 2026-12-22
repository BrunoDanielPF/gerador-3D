from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.rigid_parts import detect

DATA = ROOT/'data/experiments'
CASES = {name:DATA/'paired-levels-v1'/name/'preserve/model.glb'
         for name in ('cat','capy','chest','fisher','lantern')}
OUT = DATA/'rigid-parts-v2'
if __name__ == '__main__':
    detect((path, OUT/name) for name,path in CASES.items())
