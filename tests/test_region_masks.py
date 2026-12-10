import numpy as np
from app.region_masks import accept_region_mask,closed_eye_regions,closed_eye_features
from PIL import Image,ImageDraw
from app.head_projection import HeadRegion
from app.texturing import pose_matrix


def test_region_mask_rejects_empty_spill_and_low_confidence():
    mask=np.zeros((512,512),bool);mask[100:200,100:200]=True;alpha=np.full((512,512),255)
    accepted,report=accept_region_mask(mask,alpha,[95,95,205,205],.95)
    assert accepted is not None and report['accepted']
    holed=mask.copy();holed[140:150,140:160]=False
    assert accept_region_mask(holed,alpha,[95,95,205,205],.95)[0][145,150]
    assert accept_region_mask(mask,alpha,[95,95,205,205],.6)[0] is None
    assert accept_region_mask(mask,alpha,[95,95,205,205],.99,negative_points=[[150,150]])[0] is None
    assert accept_region_mask(mask,alpha,[95,95,205,205],.99,positive_points=[[250,250]])[0] is None
    assert accept_region_mask(np.zeros_like(mask),alpha,[95,95,205,205],.99)[0] is None
    mask[250:400,250:400]=True
    assert accept_region_mask(mask,alpha,[95,95,205,205],.99)[0] is None
    # Regions in transparent input cannot become foreground.
    assert accept_region_mask(mask,np.zeros_like(alpha),[95,95,205,205],.99)[0] is None


def test_head_region_masks_exclude_accessory_pixels_inside_valid_boxes():
    # Both points are inside the detection box, but one projects into a
    # segmented accessory hole in front and must not be treated as head.
    detection={'box':[150,80,360,230],'score':.9,'label':'animal head'}
    matrix=pose_matrix([0,-3,0],[0,0,0])
    views={r:(None,{},matrix) for r in ('front','left')}
    detections={r:[detection] for r in views}
    ordinary=HeadRegion(views,detections)
    points=np.array([[0,0,.5],[.2,0,.5]])
    assert ordinary.mask(points).all()
    alpha=np.full((512,512),255,np.uint8);alpha[:,270:]=0
    masked=HeadRegion(views,detections,{'front':alpha})
    assert masked.mask(points).tolist()==[True,False]


def test_closed_eye_candidates_keep_two_marks_and_exclude_nostrils():
    image=Image.new('RGB',(512,512),(220,150,80));draw=ImageDraw.Draw(image)
    draw.rectangle((210,120,222,124),fill=(30,15,5));draw.rectangle((282,120,294,124),fill=(30,15,5))
    draw.rectangle((245,132,251,137),fill=(30,15,5));draw.rectangle((265,132,271,137),fill=(30,15,5))
    mask=np.zeros((512,512),np.uint8);mask[90:200,180:330]=255
    candidates=closed_eye_regions(image,mask,[232,126,282,175])
    assert len(candidates)==2 and candidates[0][2]<240 and candidates[1][0]>275
    assert closed_eye_regions(image,np.zeros_like(mask),[232,126,282,175])==[]


def test_lateral_feature_analysis_separates_an_elongated_mark_from_a_round_nostril():
    image=Image.new('RGB',(512,512),(220,150,80));draw=ImageDraw.Draw(image)
    draw.rectangle((210,120,224,124),fill=(30,15,5));draw.rectangle((280,125,286,131),fill=(30,15,5))
    mask=np.zeros((512,512),np.uint8);mask[90:200,180:330]=255
    assert len(closed_eye_features(image,mask))==2
    candidates=closed_eye_features(image,mask,min_aspect=1.6)
    assert len(candidates)==1 and candidates[0]['center']==[217,122]
    assert candidates[0]['contrast']>.08 and candidates[0]['dark_pixels']==75
