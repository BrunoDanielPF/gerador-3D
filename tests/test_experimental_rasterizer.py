import numpy as np
import pytest
import torch
from app.experimental_rasterizer import PaintRasterizer


def test_native_pixel_coordinates_orientation_and_perspective_weights():
    raster=PaintRasterizer()
    pos=torch.tensor([[[-.8,-.7,.2,1],[1.2,-1.4,.4,2],[0,.8,.2,1]]])
    tri=torch.tensor([[0,1,2]],dtype=torch.int32)
    ids,bary=raster.rasterize(pos,tri,(32,48))
    screen=(pos[0,:,:2]/pos[0,:,3:]*.5+.5)*torch.tensor([47,31])+.5
    for y,x in [(10,22),(12,20),(17,22)]:
        expected=np.linalg.solve(np.vstack((screen.numpy().T,np.ones(3))),[x+.5,y+.5,1])
        expected/=pos[0,:,3].numpy();expected/=expected.sum()
        assert ids[y,x]==1
        np.testing.assert_allclose(bary[y,x],expected,atol=2e-6)
    assert ids[0,0]==0 and not bary[0,0].any()
    attr=torch.eye(3).unsqueeze(0)
    np.testing.assert_allclose(raster.interpolate(attr,ids,bary,tri)[0].numpy(),bary.numpy(),atol=1e-7)


def test_occlusion_uses_nearest_face_and_background_stays_empty():
    raster=PaintRasterizer()
    pos=torch.tensor([[[-.8,-.8,.5,1],[.8,-.8,.5,1],[0,.8,.5,1],[-.8,-.8,-.5,1],[.8,-.8,-.5,1],[0,.8,-.5,1]]])
    ids,bary=raster.rasterize(pos,torch.tensor([[0,1,2],[3,4,5]]),(32,32))
    assert ids[15,15]==2
    assert bary[15,15].sum().item()==pytest.approx(1)
    assert ids[31,31]==0
    with pytest.raises(ValueError):raster.rasterize(pos,torch.tensor([[0,1,2]]),(32,32),use_depth_prior=1)
