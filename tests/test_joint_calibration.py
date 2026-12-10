import json
import numpy as np
from PIL import Image,ImageDraw
from app.texturing import pose_matrix
from app.head_projection import project_pixels
from app.joint_calibration import (image_plane_matrix,transform_pixels,nostril_features,
                                  joint_image_calibration,evaluate_tracks)


def test_image_plane_projection_matches_pixel_transform_and_leaves_depth_fixed():
    matrix=pose_matrix([0,-4,0],[0,0,0]);points=np.array([[.1,0,.2],[-.2,.1,-.1]])
    correction=[8,-6,np.log(1.025)];changed=image_plane_matrix(matrix,correction)
    assert np.allclose(project_pixels(points,changed),transform_pixels(project_pixels(points,matrix),correction))
    assert np.array_equal(matrix[2:],changed[2:])


def test_nostril_gate_excludes_mouth_and_requires_eye_support():
    image=Image.new('RGB',(512,512),'#dc9049');d=ImageDraw.Draw(image)
    for x in (225,270):d.ellipse((x,230,x+9,238),fill='#20160f')
    d.line((251,247,251,280),fill='#20160f',width=5)
    mask=np.zeros((512,512),np.uint8);mask[150:350,170:340]=255
    eyes=[dict(center=[220,220]),dict(center=[285,220])]
    marks=nostril_features(image,mask,eyes,[210,225,290,290])
    assert len(marks)==2 and all(m['center'][1]<240 for m in marks)
    assert nostril_features(image,mask,[])==[]


def calibration_fixture():
    views={r:dict(matrix=pose_matrix(eye,[0,0,0]),position=eye,scale=512) for r,eye in
           [('front',[0,-4,0]),('oblique',[3,-3,.5]),('side',[4,0,0])]}
    points=[[-.25,-.2,.25],[.25,-.2,.25],[-.15,-.4,-.1],[.15,-.4,-.1]]
    tracks={str(i):[dict(role=r,pixel=project_pixels([p],v['matrix'])[0].tolist()) for r,v in views.items()] for i,p in enumerate(points)}
    mask=np.zeros((512,512),bool);mask[130:380,150:365]=True
    return views,{r:(mask.copy(),mask.copy()) for r in views},tracks


def test_joint_fit_does_not_claim_improvement_for_already_consistent_views():
    views,masks,tracks=calibration_fixture()
    report=joint_image_calibration(views,masks,tracks,['0','1'])
    assert not report['accepted'] and not report['automatic_application']
    assert report['validation_tracks']==['2','3']
    assert report['validation_after']['mean_pixels']<.001
    assert report['corrections']['front']==[0,0,0]
    assert all(np.max(np.abs(c[:2]))<=12 for c in report['corrections'].values())
    json.dumps(report,allow_nan=False)


def test_heldout_marks_do_not_leak_into_training_camera_solution():
    views,masks,tracks=calibration_fixture()
    baseline=joint_image_calibration(views,masks,tracks,['0','1'])
    changed={k:[dict(o,pixel=list(o['pixel'])) for o in v] for k,v in tracks.items()}
    changed['2'][2]['pixel'][0]+=75
    rejected=joint_image_calibration(views,masks,changed,['0','1'])
    assert not rejected['accepted']
    for r in views:assert np.allclose(baseline['corrections'][r],rejected['corrections'][r])
    assert rejected['validation_after']['mean_pixels']>baseline['validation_after']['mean_pixels']+1
    assert not joint_image_calibration(views,masks,tracks,['0'])['accepted']


def test_joint_fit_recovers_bounded_framing_error_with_independent_validation():
    import cv2
    views,masks,tracks=calibration_fixture();corrected={}
    for role,view in views.items():
        correction=[0,0,0] if role=='front' else [5,-4,0]
        corrected[role]=dict(view,matrix=image_plane_matrix(view['matrix'],correction))
        a,b=masks[role]
        masks[role]=(a,cv2.warpAffine(b.astype('uint8'),np.float32([[1,0,correction[0]],[0,1,correction[1]]]),(512,512))>0)
    points=[[-.25,-.2,.25],[.25,-.2,.25],[-.15,-.4,-.1],[.15,-.4,-.1]]
    observed={str(i):[dict(role=r,pixel=project_pixels([p],v['matrix'])[0].tolist()) for r,v in corrected.items()] for i,p in enumerate(points)}
    report=joint_image_calibration(views,masks,observed,['0','1'])
    assert report['accepted'] and report['validation_improvement']>.5
    assert not report['automatic_application']
    assert report['validation_after']['mean_pixels']<1


def test_joint_fit_rejects_invalid_inputs_without_nonfinite_report():
    views,masks,tracks=calibration_fixture();tracks['2'][0]['pixel'][0]=float('nan')
    report=joint_image_calibration(views,masks,tracks,['0','1'])
    assert not report['accepted'] and report['reason']=='Invalid or insufficient three-view observations.'
    json.dumps(report,allow_nan=False)
    views,masks,tracks=calibration_fixture();masks['side']=(np.zeros((32,32)),np.zeros((32,32)))
    assert not joint_image_calibration(views,masks,tracks,['0','1'])['accepted']
