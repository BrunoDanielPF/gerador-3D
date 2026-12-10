"""Preserve a common image scale across views of a consistent 4x2 board."""
from numbers import Real
from PIL import Image
import numpy as np

def shared_scale_frames(images,*,size=512,border=.15,source_extents=None):
    if not 64<=size<=2048 or not .01<=border<.5 or not images:
        raise ValueError("Invalid shared-scale framing.")
    tiles={}
    if source_extents is not None and set(source_extents)!=set(images):
        raise ValueError("Source extents must cover exactly the supplied views.")
    for role,image in images.items():
        rgba=image.convert("RGBA")
        box=rgba.getchannel("A").point(lambda v:255 if v>=16 else 0).getbbox()
        if box is None:raise ValueError(f"Empty conditioning view: {role}")
        crop=rgba.crop(box)
        observed=(crop.width,crop.height)
        extent=tuple(source_extents[role]) if source_extents is not None else observed
        if len(extent)!=2 or any(not isinstance(d,Real) or not 4<=d<=8192 for d in extent):
            raise ValueError(f"Invalid source extent: {role}")
        # Reject inconsistent crop metadata; independent stretching would deform a view.
        if abs(extent[0]/extent[1]/(observed[0]/observed[1])-1)>.12:
            raise ValueError(f"Source extent does not match the prepared crop: {role}")
        tiles[role]=(crop,extent)
    scale=(size*(1-border))/max(max(v[1]) for v in tiles.values())
    framed={}
    for role,(crop,extents) in tiles.items():
        wh=tuple(max(1,round(x*scale)) for x in extents)
        tile=crop.resize(wh,Image.Resampling.LANCZOS)
        canvas=Image.new("RGBA",(size,size),(255,255,255,0))
        canvas.alpha_composite(tile,((size-wh[0])//2,(size-wh[1])//2))
        composite=Image.new("RGBA",(size,size),"white")
        composite.alpha_composite(canvas)
        framed[role]=(np.asarray(composite.convert("RGB")).copy(),np.asarray(canvas.getchannel("A")).copy()[:,:,None])
    return framed

class SharedScaleImageProcessor:
    return_view_idx=True
    def __init__(self,previous,source_extents):
        self.previous=previous
        self.source_extents=source_extents
        self.size=previous.size
    def __call__(self,image_dict,border_ratio=.15,to_tensor=True,**kwargs):
        if not to_tensor:raise ValueError("Shared-scale conditioning expects tensors.")
        import torch
        from hy3dgen.shapegen.preprocessors import array_to_tensor
        border=self.previous.border_ratio if self.previous.border_ratio is not None else border_ratio
        frames=shared_scale_frames(image_dict,size=self.size,border=border,source_extents=self.source_extents)
        ordered=sorted((self.previous.view2idx[role],rgb,mask) for role,(rgb,mask) in frames.items())
        return {"image":torch.cat([array_to_tensor(v[1]) for v in ordered],0).unsqueeze(0),
                "mask":torch.cat([array_to_tensor(v[2]) for v in ordered],0).unsqueeze(0),
                "view_idxs":tuple(v[0] for v in ordered)}
