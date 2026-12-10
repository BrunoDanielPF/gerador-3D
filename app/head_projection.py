"""Conservative part alignment: detect a single head and project coherent patches.

Bounding-box intersection is a 3D region hypothesis. Optional predicted image
masks locate closed-eye marks without refitting cameras or changing geometry.
Missing/ambiguous detections leave the baseline intact.
"""
import numpy as np
import trimesh
from PIL import Image
from app.parts import select_head
from app.texturing import fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS

def project_pixels(points,matrix):
    clip=np.column_stack([points,np.ones(len(points))])@np.asarray(matrix).T
    ndc=clip[:,:2]/clip[:,3:4]
    return (ndc*np.array([.5,-.5])+.5)*511

def expanded_head_box(box):
    box=np.asarray(box);size=box[2:]-box[:2]
    # Detector boxes are tight around the skull. Include the snout and jaw so
    # those surfaces do not retain the conflicting global face projection.
    return np.r_[box[:2]-size*np.array([.12,.06]),box[2:]+size*np.array([.12,.18])]

class HeadRegion:
    def __init__(self,views,detections,region_masks=None):
        self.boxes=[];self.region_masks=region_masks or {}
        for role,(_,camera,matrix) in views.items():
            if role not in ('front','left','right') or not camera.get('projection_enabled',True):continue
            head=select_head(detections.get(role,[]))
            if head:self.boxes.append((role,expanded_head_box(head['box']),np.asarray(matrix)))

    def mask(self,points):
        votes=np.zeros(len(points),int);front=np.zeros(len(points),bool)
        for role,box,matrix in self.boxes:
            pixel=project_pixels(points,matrix);margin=(box[2:]-box[:2])*.025
            inside=np.all((pixel>=box[:2]-margin)&(pixel<=box[2:]+margin),axis=1)
            if role in self.region_masks:
                from scipy.ndimage import map_coordinates
                alpha=map_coordinates(np.asarray(self.region_masks[role],float),[pixel[:,1],pixel[:,0]],order=0,mode='constant',cval=0)
                inside&=alpha>128
            votes+=inside
            if role=='front':front=inside
        return front&(votes>=2)

def build_head_alignment(mesh,views,parts,references,notify=lambda s:None,region_masks=None):
    requested_masks=region_masks is not None
    required={'front','left','right','front_left','front_right'}
    if requested_masks and not required.issubset(region_masks):region_masks=None
    # Keep the established 3D region and camera calibration. Tight mask
    # intersections/refits changed the projection scale and duplicated faces in
    # the controlled trial. Masks constrain SOURCE pixels, not the 3D camera.
    detections=parts['detections'];region=HeadRegion(views,detections)
    report={'applied':False,'method':'detected head boxes + multi-view region intersection + local camera fit',
            'region_views':[r for r,_,_ in region.boxes],'reason':'Insufficient confident head detections.'}
    if region_masks:report.update(method='established head alignment + segmentation-guided facial feature gates',mask_views=list(region_masks))
    report['segmented_head_applied']=bool(region_masks)
    if requested_masks and not region_masks:report['mask_fallback']='Required front/side/oblique masks did not all pass confidence gates.'
    if not any(r=='front' for r,_,_ in region.boxes) or len(region.boxes)<2:return None,{},report
    chosen=region.mask(mesh.triangles_center);fraction=float(chosen.mean())
    report['head_face_fraction']=fraction
    if chosen.sum()<12 or fraction>.4:
        report['reason']='Detected head region is empty or implausibly large.';return None,{},report
    head_mesh=mesh.submesh([chosen],append=True);head_mesh.visual.vertex_colors=[180,130,65,255]
    frontal=parts.get('landmarks',{}).get('front',{})
    if 'nose_box' not in frontal:return None,{},dict(report,reason='A confident frontal muzzle box is required.')
    region.nose_box=np.array(frontal['nose_box'])
    eye_candidates={}
    if region_masks:
        from app.region_masks import closed_eye_regions
        for role in ('front','front_left','front_right'):
            image=Image.open(references/f'{role}.png').convert('RGBA')
            eye_candidates[role]=closed_eye_regions(image,region_masks[role],parts.get('landmarks',{}).get(role,{}).get('nose_box'))
    eyes_confident=bool(len(eye_candidates.get('front',[]))==2 and
                        len(eye_candidates.get('front_left',[]))==1 and len(eye_candidates.get('front_right',[]))==1)
    region.eye_boxes=eye_candidates['front'] if eyes_confident else []
    report['segmented_head_applied']=eyes_confident
    report['eye_projection_guard']=dict(applied=eyes_confident,candidates=eye_candidates,
        limitation='Geometric dark-mark heuristic for stylized closed eyes; not a semantic classifier.')
    if requested_masks and not eyes_confident:
        report['reason']='Requested closed-eye regional refinement lacks validated features; global projection preserved.'
        return None,{},report
    report['muzzle_anchor']='Visible geometry under the detected frontal muzzle box; conflicting side projections are rejected.'
    image_array=np.asarray(views['front'][0],float)/255
    box=select_head(detections['front'])['box'];x0,y0,x1,y1=np.clip(np.rint(box).astype(int),0,511)
    pixels=image_array[y0:y1,x0:x1];valid=(pixels[:,:,3]>.9)&(pixels[:,:,0]>.5)&(pixels[:,:,1]>.25)
    region.fur_color=np.median(pixels[valid,:3],axis=0) if valid.any() else np.array([.85,.5,.23])
    patches={}
    for role in ('front_left','front_right'):
        head=select_head(detections.get(role,[]))
        landmark=parts.get('landmarks',{}).get(role)
        if head is None or landmark is None:continue
        notify('Alinhando a cabeça pela referência '+role)
        rgba=Image.open(references/f'{role}.png').convert('RGBA');box=expanded_head_box(head['box'])
        rounded=np.rint(box).astype(int);cut=rgba.crop(tuple(rounded))
        edge=round(max(cut.size)/.85);offset=np.array([(edge-cut.width)//2,(edge-cut.height)//2]);prepared=Image.new('RGBA',(edge,edge));prepared.alpha_composite(cut,tuple(offset));prepared=prepared.resize((512,512),Image.Resampling.LANCZOS)
        camera,matrix=fit_reference_camera(head_mesh,prepared,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role])
        if camera['silhouette_iou']<.65:continue
        # Hard source clipping exposed wrong global projections at the boundary.
        # Keep the established patch and use masks to locate protected features.
        if eyes_confident:
            camera['eye_boxes']=[((np.array(b).reshape(2,2)-rounded[:2]+offset)*512/edge).ravel().tolist() for b in eye_candidates[role]]
        if 'nose_box' not in landmark:continue
        nose_box=np.array(landmark['nose_box']).reshape(2,2)
        camera['nose_box']=((nose_box-rounded[:2]+offset)*512/edge).ravel().tolist()
        patches[role]=(prepared,camera,matrix)
    if len(patches)<2:
        report['reason']='No oblique head reference passed the local alignment threshold.';return None,{},report
    report.update(applied=True,reason='Local alignment passed confidence gates.',primary=next(iter(patches)),
                  patches={r:{'silhouette_iou':v[1]['silhouette_iou'],'camera':v[1]} for r,v in patches.items()},
                  limitations=['One prominent head only','Predicted region masks are approximate' if region_masks else 'Box-based region, not exact segmentation','No geometry repair or semantic duplicate-face classifier'])
    return region,patches,report
