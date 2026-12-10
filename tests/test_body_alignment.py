import numpy as np
from app.body_alignment import fit_shared_body_registration,image_registration,rear_landmarks
from app.head_projection import project_pixels
from PIL import Image,ImageDraw


def test_shared_alignment_is_checked_on_a_view_excluded_from_fitting():
    points={str(i):np.array(p) for i,p in enumerate([[-.4,.3,0],[.4,.3,0],[-.4,-.3,0],[.4,-.3,0]])}
    matrices={r:np.eye(4) for r in ('back_left','back_right')};parameters=[1.03,-3,2]
    observations={r:{n:project_pixels([p],image_registration(parameters,mirror=r=='back_right'))[0] for n,p in points.items()} for r in matrices}
    fitted,report=fit_shared_body_registration(points,matrices,observations)
    assert fitted is not None and report['accepted'];np.testing.assert_allclose(fitted,parameters,atol=1e-5)
    observations['back_right']['0']+=25
    rejected,heldout=fit_shared_body_registration(points,matrices,observations)
    assert rejected is None and not heldout['accepted']
    np.testing.assert_array_equal(heldout['parameters'],report['parameters'])
    for matrix in matrices.values():np.testing.assert_array_equal(matrix,np.eye(4))


def test_rear_window_selection_uses_lamp_context_and_missing_lamps_abstain():
    image=Image.new('RGBA',(512,512),(240,180,100,255));draw=ImageDraw.Draw(image)
    draw.rectangle((200,100,300,150),fill=(60,80,140,255));draw.rectangle((20,90,180,160),fill=(60,80,140,255))
    draw.rectangle((195,200,215,230),fill=(240,20,20,255));draw.rectangle((285,200,305,230),fill=(240,20,20,255))
    detections=[dict(label='a car window',score=.8,box=[200,100,300,150]),dict(label='a car window',score=.8,box=[20,90,180,160]),dict(label='a tail light',score=.8,box=[195,200,215,230]),dict(label='a tail light',score=.8,box=[285,200,305,230])]
    anchors,_=rear_landmarks(image,detections)
    assert anchors['window_left'][0]>=200 and anchors['window_right'][0]<=300
    assert rear_landmarks(image,detections[:-1])[0] is None
