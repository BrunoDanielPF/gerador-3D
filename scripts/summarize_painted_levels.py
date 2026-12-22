"""Aggregate matched LOD export scores and check hashes against the Godot run."""
import json
from pathlib import Path
import numpy as np

DEST=Path(__file__).resolve().parents[1]/'docs/images/paired-levels'


def summarize(pairs):
    rows=[p for _,level in pairs for p in level['views'].values()]
    assert rows and all(len(p)==2 and p[0]['thin_count']==p[1]['thin_count'] for p in rows)
    output=dict(views=len(rows),thin_samples=sum(p[0]['thin_count'] for p in rows))
    for idx,method in enumerate(('current','preserve')):
        assets=[level['assets'][method] for _,level in pairs]
        output[method]=dict(missed=sum(p[idx]['missed'] for p in rows),
            components_preserved=sum(level['assets'][method]['components']==n for n,level in pairs),
            closed=sum(a['topology']['watertight'] and a['topology']['consistent'] for a in assets),
            coverage=float(np.mean([a['transferred'] for a in assets])))
    for metric in ('rgb','depth','p95','contour_pixels'):
        values=np.array([[o['silhouette'][metric] if metric=='contour_pixels' else o[metric]
                          for o in row] for row in rows])
        assert np.isfinite(values).all()
        a,b=values.mean(axis=0)
        output[metric]=dict(current=float(a),preserve=float(b),gain_percent=float(100*(1-b/a)) if a else None,
            improved=int((values[:,1]<values[:,0]).sum()),worse=int((values[:,1]>values[:,0]).sum()))
    return output


def main():
    results=json.loads((DEST/'metrics.json').read_text())
    godot=json.loads((DEST/'godot.json').read_text())
    assert godot['passed'] and godot['source_unchanged'] and godot['asset_count']==30
    assert len(results)==5
    groups={}
    for case,item in results.items():
        assert len(item['levels'])==3
        for level,row in item['levels'].items():
            assert len(row['views'])==8
            for key,asset in row['assets'].items():
                file='model.glb' if level=='0' else f'model-lod{level}.glb'
                assert asset['sha256']==godot['input_sha256'][f'{case}/{key}/{file}']
            for group in (case,'lod'+level,'all'):
                groups.setdefault(group,[]).append((item['components'],row))
    stats={k:summarize(g) for k,g in groups.items()}
    (DEST/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    for k,v in stats.items():
        print(k,v['thin_samples'],v['current']['missed'],v['preserve']['missed'],
              *[round(v[m]['gain_percent'],2) for m in ('rgb','depth','p95','contour_pixels')])


if __name__=='__main__':
    main()
