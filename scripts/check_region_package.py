"""Validate a completed regional vehicle job from the delivered ZIP alone."""
from pathlib import Path
from io import BytesIO
import json
import sys
import zipfile
import numpy as np
import trimesh


def verify(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        meta=json.loads(z.read('metadata.json'))
        report=meta['geometry_engine']['regional_head']
        assert meta['wheel_atlas_applied'] and meta['motion']['accepted']
        assert len(meta['lods'])==len(meta['motion']['levels'])==3
        for level in meta['motion']['levels']:
            assert level['file'] in z.namelist() and level['scene'] in z.namelist()
        for level in meta['lods']:
            assert level['file'] in z.namelist()
        if not report['applied']:
            assert 'model-regional.glb' not in z.namelist()
            return report

        def read(name):
            return trimesh.load(BytesIO(z.read(name)),file_type='glb',force='mesh',process=False)

        raw=read('model-high.glb')
        result=read(meta['regional_mesh'])
        assert np.isfinite(result.vertices).all()
        np.testing.assert_array_equal(np.sort(raw.faces,axis=1),np.sort(result.faces,axis=1))
        np.testing.assert_array_equal(raw.vertices[:,1],result.vertices[:,1])
        protected=(raw.bounds[1,1]-raw.vertices[:,1])/raw.extents[1]>=report['cutoff']
        np.testing.assert_array_equal(raw.vertices[protected],result.vertices[protected])
        assert protected.sum()==report['protected_vertices']
        assert not np.array_equal(raw.vertices,result.vertices)
        assert report['gain']>=.10
        def normal(mesh):
            a,b,c=mesh.vertices[raw.faces].transpose(1,0,2)
            return np.cross(b-a,c-a)
        a,b=normal(raw),normal(result)
        length=np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1)
        assert np.array_equal(a[length==0],b[length==0])
        minimum=np.min((a*b).sum(1)[length>0]/length[length>0])
        assert minimum>=.3,minimum
        return dict(strength=report['strength'],gain=report['gain'],
                    protected_vertices=int(protected.sum()),min_cos=float(minimum),
                    seconds=meta['generation_seconds'])


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
