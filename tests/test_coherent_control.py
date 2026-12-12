import numpy as np
import trimesh
from app.coherent_control import known_cameras
from app.epipolar_audit import audit_pair
from app.head_projection import project_pixels


def test_known_camera_orbit_retains_single_target_scale_and_epipolar_consistency():
    mesh=trimesh.creation.icosphere();mesh.apply_scale([.5,1,.6])
    cameras=known_cameras(mesh)
    distances=[np.linalg.norm(np.asarray(c[0]['position'])-c[0]['target']) for c in cameras.values()]
    np.testing.assert_allclose(distances,distances[0],atol=1e-12)
    assert len(cameras)==8
    point=[.1,.2,.3];front=cameras['front']
    for role in ('left','right','front_left','back_right'):
        side=cameras[role];a=project_pixels([point],front[1])[0];b=project_pixels([point],side[1])[0]
        report=audit_pair(front[1],front[0]['position'],side[1],a,b,0)
        assert report['nominal_distance_pixels']<1e-8


def test_preserved_canvas_uses_native_tensor_scaling_without_recentering(monkeypatch):
    import importlib.util,sys
    from pathlib import Path
    from PIL import Image
    from app.coherent_control import PreserveCanvasProcessor
    path=Path(__file__).resolve().parent.parent/'vendor/Hunyuan3D-2/hy3dgen/shapegen/preprocessors.py'
    spec=importlib.util.spec_from_file_location('control_native_preprocessor',path)
    native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
    monkeypatch.setitem(sys.modules,'hy3dgen.shapegen.preprocessors',native)
    processor=PreserveCanvasProcessor(native.MVImageProcessorV2(size=64))
    image=Image.new('RGBA',(64,64),(255,255,255,0))
    image.paste((0,0,255,255),(8,12,20,30))
    result=processor({'left':image,'front':image})
    assert result['view_idxs']==(0,1)
    assert tuple(result['image'].shape)==(1,2,3,64,64)
    mask=result['mask'][0,0,0].numpy()
    yy,xx=np.nonzero(mask>0)
    assert (xx.min(),yy.min(),xx.max()+1,yy.max()+1)==(8,12,20,30)
    np.testing.assert_allclose(result['image'][0,0,:,15,10].numpy(),[-1,-1,1])
    np.testing.assert_allclose(result['image'][0,0,:,0,0].numpy(),[1,1,1])
