from PIL import Image,ImageDraw
import pytest
from app.multiview_framing import shared_scale_frames

def tile(w,h):
 image=Image.new('RGBA',(256,256))
 ImageDraw.Draw(image).rectangle((8,8,7+w,7+h),fill=(18,61,124,255))
 return image
def bbox(mask):
 ys,xs=(mask[:,:,0]>=128).nonzero()
 return max(xs)-min(xs)+1,max(ys)-min(ys)+1
def test_common_scale_keeps_relative_sizes():
 frames=shared_scale_frames({'front':tile(48,70),'left':tile(120,70)},size=256,border=.15)
 front,side=bbox(frames['front'][1]),bbox(frames['left'][1])
 assert front[1]==side[1] and abs(side[0]/front[0]-2.5)<.05
 assert tuple(frames['front'][0][0,0])==(255,255,255)
def test_restore_original_relative_scale_after_preprocessing():
 frames=shared_scale_frames({'front':tile(100,100),'left':tile(160,160)},
                            size=256,source_extents={'front':(120,120),'left':(240,240)})
 assert abs(bbox(frames['left'][1])[0]/bbox(frames['front'][1])[0]-2)<.03
def test_reject_stretched_or_missing_metadata():
 with pytest.raises(ValueError):
  shared_scale_frames({'left':tile(120,70)},source_extents={'left':(40,240)})
 with pytest.raises(ValueError):
  shared_scale_frames({'left':tile(120,70)},source_extents={})
