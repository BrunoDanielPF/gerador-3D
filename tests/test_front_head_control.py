import numpy as np
import trimesh
from app.front_head_control import supported_upper_region
from app.texturing import pose_matrix
from app.head_projection import project_pixels


def test_region_keeps_detached_accessory_without_including_rod():
    head=trimesh.creation.icosphere(subdivisions=1,radius=.4);head.apply_translation([0,2,0])
    fruit=trimesh.creation.icosphere(subdivisions=1,radius=.1);fruit.apply_translation([0,2.55,0])
    rod=trimesh.creation.box([.05,1.5,.05]);rod.apply_translation([2,2,0])
    body=trimesh.creation.box([.8,1,.5]);body.apply_translation([0,.5,0])
    source=trimesh.util.concatenate([head,fruit,rod,body]);original=source.vertices.copy()
    cameras=dict(front=pose_matrix([0,2,8],[0,2,0],(0,1,0),40),left=pose_matrix([8,2,0],[0,2,0],(0,1,0),40))
    masks={}
    for role,matrix in cameras.items():
        points=project_pixels(np.vstack([head.vertices,fruit.vertices]),matrix);low=np.floor(points.min(axis=0)-4).astype(int);high=np.ceil(points.max(axis=0)+4).astype(int)
        mask=np.zeros((512,512),np.uint8);mask[low[1]:high[1]+1,low[0]:high[0]+1]=255;masks[role]=mask
    selected,report=supported_upper_region(source,1.5,cameras,masks)
    assert report['accepted_components']==2 and len(selected.faces)==len(head.faces)+len(fruit.faces)
    assert selected.bounds[1,0]<1
    np.testing.assert_array_equal(original,source.vertices)
