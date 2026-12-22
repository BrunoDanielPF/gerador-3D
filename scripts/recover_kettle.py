"""Post-hoc recovery of a rejected trial in a separate workspace."""
from repeat_kettle import setup,kettle,trial,sha,save,shutil,json,ROOT
from app.collapsed_faces import closed_reduction_source
import trimesh,sys


def main(seed):
    setup(seed)
    source=kettle.WORK
    dest=kettle.DEST
    protocol=trial.check()
    work=source/'recovery'
    stage=dest/'recovery'
    work.mkdir(exist_ok=False)
    stage.mkdir(exist_ok=False)
    for name in ('shape.json','paint.json','comparison.jpg'):
        shutil.copyfile(source/name,dest/('paint.jpg' if name=='comparison.jpg' else name))
    for name in ('source.glb','paint.json',*[r+'.png' for r in kettle.ROLES]):
        shutil.copyfile(source/name,work/name)
    for name in ('master','direct','transfer'):
        (work/name).mkdir()
        for p in (source/name).glob('model*.glb'):
            shutil.copyfile(p,work/name/p.name)
    before=sha(source/'aligned.glb')
    assert before==json.loads((source/'shape.json').read_text())['aligned']
    mesh=trimesh.load(source/'aligned.glb',force='mesh',process=False)
    fixed,count=closed_reduction_source(mesh)
    assert count>0
    fixed.export(work/'aligned.glb')
    protocol.update(posthoc=True,rejected_original=True,original_sha256=before,
        removed_zero_area=count,corrected_sha256=sha(work/'aligned.glb'),original_topology=kettle.topology(mesh),
        corrected_topology=kettle.topology(fixed))
    for p in ('app/collapsed_faces.py','scripts/recover_kettle.py'):
        protocol['code'][p]=sha(ROOT/p)
    for d in (stage,work):
        save(d/'protocol.json',protocol)
    kettle.WORK=trial.OUT=work
    kettle.DEST=stage
    kettle.compare()
    assert before==sha(source/'aligned.glb')


if __name__=='__main__':
    main(int(sys.argv[1]))
