from pathlib import Path
import sys
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from compare_painted_levels import score
from summarize_painted_levels import summarize


def test_fine_strut_and_shared_mask():
    rgba=np.ones((64,64,4))
    pos=np.zeros_like(rgba)
    pos[24:56,20:44,3]=1
    pos[5:24,31:33,3]=1
    truncated=pos.copy()
    truncated[:24]=0
    other=rgba.copy()
    other[:24,:,:3]=0
    a,b=score((rgba,pos),[(other,truncated),(rgba,pos)],1)
    assert a['missed']>0 and b['missed']==0
    assert a['thin_count']==b['thin_count']
    assert a['rgb']==b['rgb']==0
    assert a['silhouette']['contour_pixels']>0


def test_empty_mask_cannot_count_as_success():
    arr=np.zeros((64,64,4))
    with pytest.raises(ValueError):
        score((arr,arr),[(arr,arr)]*2,1)


def test_summary_checks_equal_thin_denominators():
    with pytest.raises(AssertionError):
        summarize([(1,dict(views=dict(front=[dict(thin_count=4),dict(thin_count=5)])))])


def test_reducer_preserves_separate_bodies_and_budget():
    import trimesh
    from app.topology_lod import reduce_closed
    a=trimesh.creation.icosphere(subdivisions=2)
    mesh=trimesh.util.concatenate([a,a.copy().apply_translation([3,0,0])])
    result=reduce_closed(mesh,240)
    assert result.is_watertight and result.body_count==2
    assert result.euler_number==4 and len(result.faces)<=240
    assert len(mesh.faces)==640
    mesh.update_faces(np.arange(639))
    with pytest.raises(ValueError):
        reduce_closed(mesh,200)


def test_opt_in_export_and_reopened_geometry(tmp_path):
    import trimesh
    from app.models3d import Reconstruction
    from app.mesh import export_asset
    from app.topology_lod import verify_export
    opts=dict(asset_id='fixture',engine='hunyuan-mv',export_mode='game',preserve_topology=True)
    for bad in (dict(export_mode='faithful'),dict(engine='triposr'),dict(regular_wheels=True),dict(preserve_thin_parts=True)):
        with pytest.raises(ValueError):
            Reconstruction(**{**opts,**bad})
    source=trimesh.creation.icosphere(subdivisions=4)
    source.visual.vertex_colors=[33,104,176,255]
    request=Reconstruction(**opts)
    meta=export_asset(source,tmp_path,1200,2,False,settings=request.model_dump())
    assert len(meta['lods'])==3
    for lod in meta['lods']:
        assert lod['reduction_validation']['components']==1
        verify_export(source,tmp_path/lod['file'],1200)
    other=trimesh.util.concatenate([source,source.copy().apply_translation([4,0,0])])
    with pytest.raises(ValueError,match='topologia'):
        verify_export(other,tmp_path/'model.glb',1200)
