import numpy as np
import pytest
from PIL import Image
from app.joint_canvas import joint_frames
from app.coherent_control import known_cameras
from app.epipolar_audit import audit_pair
from app.head_projection import project_pixels
import trimesh


def images():
    result={r:Image.new('RGBA',(512,512)) for r in ('front','left','back','right')}
    for role,image in result.items():image.paste((200,100,50,255),(180,170,280,340))
    result['left']=Image.new('RGBA',(512,512));result['left'].paste((200,100,50,255),(250,170,300,340))
    return result


def test_joint_transform_preserves_offsets_and_relative_size():
    original=images();framed,report=joint_frames(original)
    a=framed['front'].getchannel('A').point(lambda x:255 if x>=128 else 0).getbbox()
    b=framed['left'].getchannel('A').point(lambda x:255 if x>=128 else 0).getbbox()
    scale=report['scale']
    assert abs((b[0]-a[0])-70*scale)<2
    assert abs((a[2]-a[0])/(b[2]-b[0])-2)<.04
    assert report['common_transform'] and original['front'].getchannel('A').getbbox()==(180,170,280,340)


def test_common_affine_retains_two_view_constraint():
    _,report=joint_frames(images());h=np.asarray(report['pixel_affine'])
    n=np.array([[255.5,0,255.5],[0,-255.5,255.5],[0,0,1.]])
    t=np.linalg.inv(n)@h@n;clip=np.eye(4);clip[np.ix_([0,1,3],[0,1,3])]=t
    cameras=known_cameras(trimesh.creation.icosphere());eye=cameras['front'][0]['position'];front=clip@cameras['front'][1];side=clip@cameras['left'][1]
    point=[.05,.1,.15];a=project_pixels([point],front)[0];b=project_pixels([point],side)[0]
    assert audit_pair(front,eye,side,a,b,0)['nominal_distance_pixels']<1e-8
    with pytest.raises(ValueError):joint_frames({r:Image.new('RGBA',(512,512)) for r in images()})
