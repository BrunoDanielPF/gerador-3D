"""Audit published controls, paired cuts, worker package and actual Godot imports."""
from study_articulation import ROOT,OUT,CASES
from app.semantic_generation import observed_features
from app.rigid_parts import digest
from pathlib import Path
import json,hashlib,shutil,subprocess,zipfile
from PIL import Image,ImageDraw,ImageFont

DEST=ROOT/'docs/images/articulation'
DEST.mkdir(exist_ok=True,parents=True)
project=OUT/'godot'
expected=json.loads((project/'expected.json').read_text())
report={}
for name,ident in CASES.items():
    folder=OUT/name
    plan=json.loads((folder/'plan.json').read_text())
    obs=json.loads((folder/'observations.json').read_text())
    assert all(digest(ROOT/'data/models'/ident/'references'/f'{role}.png')==sha for role,sha in obs['sha256'].items())
    levels=[]
    for index,file in enumerate(['model.glb','model-lod1.glb','model-lod2.glb']):
        result=json.loads((folder/str(index)/'report.json').read_text())
        assert result['accepted'] and result['source']==digest(ROOT/'data/experiments/paired-levels-v1'/name/'preserve'/file)
        assert all(spec['pivot']==plan['pivots'][key] for key,spec in result['parts'].items())
        result['motion_sha256']=digest(project/f'{name}{index}.glb')
        levels.append(result)
    report[name]=dict(levels=levels,features=observed_features(obs,plan['kind']))
    print(name, [r['triangles'] for r in levels],min(v['iou'] for r in levels for v in r['views'].values()),
          max(v['mae'] for r in levels for v in r['views'].values()),report[name]['features'])
job=OUT/'job-chest'
meta=json.loads((job/'metadata.json').read_text())
with zipfile.ZipFile(job/'godot-asset.zip') as archive:
    assert archive.testzip() is None
    assert all(lod['file'] in archive.namelist() for lod in meta['lods'])
    for i,row in enumerate(meta['motion']['levels']):
        raw=archive.read(row['file'])
        assert hashlib.sha256(raw).hexdigest()==row['motion_sha256']
        key=f'generated{i}'
        (project/(key+'.glb')).write_bytes(raw)
        expected[key]=row['proposal']['pivots']
assert len(expected)==15
report['worker']={k:meta[k] for k in ['source_triangles','generation_seconds','motion']}
report['controls']={}
holdout=OUT/'holdout'
protocol=json.loads((holdout/'protocol.json').read_text())
report['protocol']=protocol
for name,kind in protocol['expected'].items():
    d=holdout/name
    result=json.loads((d/'result.json').read_text())
    assert result['plan']['kind']==kind
    if name=='coffer':
        assert result['check']['accepted']
    if name!='robot':
        shutil.copyfile(d/'front.png',DEST/f'{name}.png')
    report['controls'][name]=result
(project/'expected.json').write_text(json.dumps(expected))
exe=shutil.which('godot_console') or shutil.which('godot')
for args in (['--editor','--import','--quit'],['--script','res://check.gd']):
    p=subprocess.run([exe,'--headless','--path',str(project),*args],capture_output=True,text=True,timeout=240)
    assert p.returncode==0 and 'ERROR:' not in p.stderr+p.stdout,(p.stdout[-300:],p.stderr[-300:])
passed=json.loads((project/'verified.json').read_text())
assert {key:sorted(names) for key,names in passed.items()}=={key:sorted(parts) for key,parts in expected.items()}
report['godot']=passed
(DEST/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False))
with zipfile.ZipFile(OUT/'Motion-Godot.zip','w',zipfile.ZIP_DEFLATED) as zipout:
    for n in [*(name+'.glb' for name in expected),'project.godot','check.gd','expected.json']:
        zipout.write(project/n,n)
with zipfile.ZipFile(OUT/'Motion-Godot.zip') as archive:
    assert archive.testzip() is None
print('verified',len(passed))
