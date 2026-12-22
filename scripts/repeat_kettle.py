"""Repeat the original kettle protocol without selecting seeds by outcome."""
import sys, shutil, json
import benchmark_kettle as kettle
from benchmark_kettle import ROOT, trial, sha, save, run_exclusive

BASE=kettle.WORK
DOC=kettle.DEST
SEEDS=(12345,23456,34567)


def setup(seed):
    kettle.WORK=trial.OUT=BASE.parent/f'kettle-seed-{seed}'
    kettle.DEST=DOC/str(seed)


def freeze():
    base=json.loads((DOC/'protocol.json').read_text())
    assert sha(BASE/'source.glb')==base['source']
    for seed in SEEDS[1:]:
        setup(seed)
        kettle.WORK.mkdir(exist_ok=False)
        kettle.DEST.mkdir(exist_ok=False)
        shutil.copyfile(BASE/'source.glb',kettle.WORK/'source.glb')
        files=list(base['code'])+['scripts/repeat_kettle.py']
        manifest=dict(base,seed=seed,planned_seeds=SEEDS,control=sha(DOC/'protocol.json'),
                      code={p:sha(ROOT/p) for p in files})
        for d in (kettle.WORK,kettle.DEST):
            save(d/'protocol.json',manifest)


def action(seed,step):
    if seed not in SEEDS[1:]:
        raise ValueError('Unknown seed')
    setup(seed)
    protocol=trial.check()
    assert seed==protocol['seed']
    if step=='infer':
        trial.infer()
    shape=json.loads((kettle.WORK/'shape.json').read_text())
    assert shape['stats']['seed']==seed
    assert shape['references']==json.loads((BASE/'shape.json').read_text())['references']
    if step=='evaluate':
        trial.evaluate()
    if step=='compare':
        kettle.compare()
        for name in ('shape.json','paint.json','comparison.jpg'):
            shutil.copyfile(kettle.WORK/name,kettle.DEST/('paint.jpg' if name=='comparison.jpg' else name))


if __name__=='__main__':
    if sys.argv[1]=='freeze':
        freeze()
    else:
        run_exclusive(lambda:action(int(sys.argv[1]),sys.argv[2]))
