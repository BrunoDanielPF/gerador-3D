from benchmark_stage_quality import CASES, ROOT
from app.semantic_generation import observe

OUT = ROOT/'data/experiments/articulation-v1'
if __name__ == '__main__':
    observe((ROOT/'data/models'/ident/'references',OUT/name/'observations.json') for name,ident in CASES.items())
