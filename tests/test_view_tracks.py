import cv2
import numpy as np
import pytest
from PIL import Image
from app.view_tracks import three_view_tracks,mutual_matches


def test_three_original_crops_recover_spatially_distinct_known_image_tracks():
    random=np.random.default_rng(42);rgb=np.full((512,512,3),240,np.uint8)
    for _ in range(100):
        x,y=random.integers(50,460,2);color=tuple(int(v) for v in random.integers(0,200,3))
        cv2.circle(rgb,(int(x),int(y)),int(random.integers(3,10)),color,-1)
    images={}
    offsets=[(0,0),(7,4),(-5,8)]
    for role,(dx,dy) in zip(['a','b','c'],offsets):
        image=cv2.warpAffine(rgb,np.float32([[1,0,dx],[0,1,dy]]),(512,512),borderValue=(240,240,240))
        images[role]=Image.fromarray(image)
    tracks,report=three_view_tracks(images)
    assert report['sufficient'] and len(tracks)>=6
    errors=[]
    for track in tracks.values():
        pixels=np.array([o['pixel'] for o in track]);expected=np.asarray(offsets)-offsets[0]
        errors.append(np.max(np.linalg.norm((pixels-pixels[0])-expected,axis=1)))
    # Appearance cycles are hypotheses, not guarantees: geometry validation
    # must still reject false matches among repeated marks.
    assert np.mean(np.asarray(errors)<2)>.95
    for role in range(3):
        points=np.array([track[role]['pixel'] for track in tracks.values()]);distance=np.linalg.norm(points[:,None]-points[None,:],axis=2)
        np.fill_diagonal(distance,np.inf);assert distance.min()>=12


def test_blank_or_insufficient_views_abstain_without_inventing_tracks():
    tracks,report=three_view_tracks({r:Image.new('RGBA',(512,512),'white') for r in ['a','b','c']})
    assert not tracks and not report['sufficient']
    assert mutual_matches(None,None)=={}
    with pytest.raises(ValueError,match='three'):three_view_tracks({'a':Image.new('RGB',(10,10))})
