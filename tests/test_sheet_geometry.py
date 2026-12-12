import numpy as np
import pytest
from PIL import Image
from app.sheet_geometry import cell_to_prepared,restore_cell_frames,map_pixels,transform_camera
from app.texturing import pose_matrix
from app.head_projection import project_pixels


def test_legacy_restores_native_pixels_and_relative_positions_exactly():
    images={};views=[]
    for role,box in [('front',[12,20,52,80]),('left',[22,25,82,85])]:
        matrix,stats=cell_to_prepared({'foreground_bbox_in_cell':box});px,py=stats['padding'];cw,ch=stats['crop_size'];image=Image.new('RGBA',(512,512));crop=Image.new('RGBA',(cw,ch),(70,40,10,200));image.paste(crop,(px,py));images[role]=image;views.append(dict(role=role,source_box=[0,0,100,110],foreground_bbox_in_cell=box))
    restored,transforms,reports=restore_cell_frames(images,dict(layout='4x2-turnaround-v1',views=views))
    assert restored['front'].getbbox()==(12,20,52,80) and restored['left'].getbbox()==(22,25,82,85)
    assert restored['front'].getpixel((12,20))==(70,40,10,200)
    for role in images:
        np.testing.assert_allclose(map_pixels([images[role].getbbox()[:2]],transforms[role]),[restored[role].getbbox()[:2]])
        assert reports[role]['photometric_inverse_exact']
    corrupt=images['front'].copy();corrupt.putpixel((0,0),(1,2,3,255));images['front']=corrupt
    with pytest.raises(ValueError):restore_cell_frames(images,dict(layout='4x2-turnaround-v1',views=views))


def test_camera_conjugation_matches_pixel_transform_for_perspective_and_parallel():
    points=np.array([[.2,.1,0],[-.3,.2,.1],[.1,-.4,.2]]);affine=np.array([[1.1,0,-20],[0,.9,12],[0,0,1.]])
    for camera in (pose_matrix([0,0,3],[0,0,0],(0,1,0)),np.eye(4)):
        expected=map_pixels(project_pixels(points,camera),affine)
        np.testing.assert_allclose(project_pixels(points,transform_camera(camera,affine)),expected,atol=1e-11)


def test_downsampled_source_is_explicitly_lossy_and_stored_transform_is_verified():
    view=dict(role='front',source_box=[0,0,600,900],foreground_bbox_in_cell=[10,20,510,820]);matrix,stats=cell_to_prepared(view);view.update(prepared_crop_size=stats['crop_size'],source_cell_to_prepared=matrix.tolist());image=Image.new('RGBA',(512,512));px,py=stats['padding'];image.paste(Image.new('RGBA',tuple(stats['crop_size']),'red'),(px,py))
    _,_,reports=restore_cell_frames({'front':image},dict(layout='4x2-turnaround-v1',views=[view]));assert not reports['front']['photometric_inverse_exact']
    view['source_cell_to_prepared'][0][2]+=1
    with pytest.raises(ValueError):restore_cell_frames({'front':image},dict(layout='4x2-turnaround-v1',views=[view]))
