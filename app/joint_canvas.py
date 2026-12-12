"""One image-plane affine transform for all cardinal conditioning views."""
import math
import numpy as np
from PIL import Image
from app.coherent_control import PreserveCanvasProcessor


def joint_frames(images,size=512,border=.15):
    if set(images)!={'front','left','back','right'} or not .05<=border<=.3 or not 64<=size<=1024:
        raise ValueError('Four cardinal images and bounded framing required.')
    rgba={r:image.convert('RGBA') for r,image in images.items()}
    if len({image.size for image in rgba.values()})!=1:raise ValueError('Source canvases must share dimensions.')
    boxes=[image.getchannel('A').point(lambda x:255 if x>=16 else 0).getbbox() for image in rgba.values()]
    if any(box is None for box in boxes):raise ValueError('Nonempty conditioning views required.')
    bounds=np.array([min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)])
    edge=math.ceil(max(bounds[2:]-bounds[:2])/(1-border));center=(bounds[:2]+bounds[2:])/2
    left,top=np.floor(center-edge/2).astype(int);crop=(int(left),int(top),int(left+edge),int(top+edge))
    scale=size/edge
    # Pixel-center mapping used by PIL resizing, identical for every view.
    affine=np.array([[scale,0,scale*(.5-left)-.5],[0,scale,scale*(.5-top)-.5],[0,0,1.]])
    framed={r:image.crop(crop).resize((size,size),Image.Resampling.LANCZOS) for r,image in rgba.items()}
    return framed,dict(crop=list(crop),scale=scale,pixel_affine=affine.tolist(),border=border,
        roles=list(images),common_transform=True,source_canvases=[list(image.size) for image in rgba.values()],
        limitation='Preserves relations in supplied canvases; cannot undo previous independent normalizations or inconsistent drawings.')


class JointCanvasProcessor(PreserveCanvasProcessor):
    def __call__(self,image_dict,**kwargs):
        images,self.last_transform=joint_frames(image_dict,size=self.size)
        return super().__call__(images,**kwargs)
