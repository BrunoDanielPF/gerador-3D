"""Recover sheet-cell pixel coordinates without inventing image alignment."""
import numpy as np
from PIL import Image


def cell_to_prepared(view,canvas_size=(512,512),crop_size=None):
    box=np.asarray(view['foreground_bbox_in_cell'],float)
    if box.shape!=(4,) or not np.isfinite(box).all() or np.any(box!=np.rint(box)) or np.any(box[:2]<0) or np.any(box[2:]<=box[:2]):raise ValueError('Valid integer foreground box required.')
    width,height=(box[2:]-box[:2]).astype(int)
    if crop_size is None:
        # Legacy prepare_reference_sheet uses thumbnail: it never enlarges a crop.
        probe=Image.new('L',(int(width),int(height)));probe.thumbnail((435,435),Image.Resampling.LANCZOS);crop_size=probe.size
    cw,ch=map(int,crop_size);canvas=np.asarray(canvas_size,int)
    if canvas.shape!=(2,) or np.any(canvas!=512) or not 1<=cw<=435 or not 1<=ch<=435:raise ValueError('Known 512px preparation contract required.')
    padding=(canvas-np.array([cw,ch]))//2;scale=np.array([cw/width,ch/height])
    matrix=np.eye(3);matrix[0,0],matrix[1,1]=scale;matrix[:2,2]=padding+scale*(.5-box[:2])-.5
    return matrix,dict(crop_size=[cw,ch],padding=padding.tolist(),original_crop_size=[int(width),int(height)],resampled=bool((cw,ch)!=(width,height)),legacy_inferred='source_cell_to_prepared' not in view)


def map_pixels(points,matrix):
    points=np.asarray(points,float);matrix=np.asarray(matrix,float)
    if points.ndim!=2 or points.shape[1]!=2 or matrix.shape!=(3,3) or not np.isfinite(points).all() or not np.isfinite(matrix).all():raise ValueError('Finite 2D points and image homography required.')
    mapped=np.c_[points,np.ones(len(points))]@matrix.T
    if np.any(np.abs(mapped[:,2])<1e-12):raise ValueError('Pixel mapped to infinity.')
    return mapped[:,:2]/mapped[:,2:3]


def transform_camera(matrix,pixel_affine,size=512):
    matrix=np.asarray(matrix,float);affine=np.asarray(pixel_affine,float)
    if matrix.shape!=(4,4) or affine.shape!=(3,3) or not np.isfinite(matrix).all() or not np.isfinite(affine).all() or not np.allclose(affine[2],[0,0,1]) or size<2:raise ValueError('Finite projection and pixel affine required.')
    half=(size-1)/2;pixels=np.array([[half,0,half],[0,-half,half],[0,0,1.]])
    output=matrix.copy();output[[0,1,3]]=np.linalg.inv(pixels)@affine@pixels@matrix[[0,1,3]]
    return output


def restore_cell_frames(images,manifest):
    records=manifest.get('views',[]);roles=[v['role'] for v in records]
    if len(roles)!=len(set(roles)) or set(images)!=set(roles) or manifest.get('layout')!='4x2-turnaround-v1':raise ValueError('Complete matching ordered sheet metadata required.')
    sizes=[np.array(v['source_box'][2:])-v['source_box'][:2] for v in records];common=np.max(sizes,axis=0).astype(int)
    if np.any(common<=0) or np.any(common>4096):raise ValueError('Bounded source cell required.')
    restored={};transforms={};reports={}
    for view in records:
        role=view['role'];image=images[role].convert('RGBA')
        if image.size!=(512,512):raise ValueError('Exact prepared canvas required.')
        forward,report=cell_to_prepared(view,crop_size=view.get('prepared_crop_size'))
        if 'source_cell_to_prepared' in view and not np.allclose(forward,view['source_cell_to_prepared'],atol=1e-10):raise ValueError('Recorded crop transformation disagrees with dimensions.')
        cw,ch=report['crop_size'];px,py=report['padding'];actual=image.getchannel('A').getbbox()
        if actual is None or actual[0]<px or actual[1]<py or actual[2]>px+cw or actual[3]>py+ch:raise ValueError('Alpha extends beyond recorded crop; refusing stale metadata.')
        x0,y0,x1,y1=map(int,view['foreground_bbox_in_cell']);cell=Image.new('RGBA',tuple(common))
        crop=image.crop((px,py,px+cw,py+ch))
        if report['resampled']:crop=crop.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS)
        cell.paste(crop,(x0,y0));restored[role]=cell;transforms[role]=np.linalg.inv(forward)
        reports[role]=dict(**report,prepared_to_cell=transforms[role].tolist(),common_cell_size=common.tolist(),photometric_inverse_exact=not report['resampled'],limitation='Restores recorded preparation only; does not align inconsistent drawing poses, scales or perspective.')
    return restored,transforms,reports
