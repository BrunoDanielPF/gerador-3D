"""Split an explicitly ordered 4x2 turnaround sheet, removing labels/background.

Order: front, front-left 3/4, left, back-left 3/4,
       back, back-right 3/4, right, front-right 3/4.
This layout is an input contract, not automatic view recognition.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

REFERENCE_ROLES = ('front','front_left','left','back_left','back','back_right','right','front_right')

def validate_reference_roles(roles=None):
    if roles is None:
        return REFERENCE_ROLES
    if not isinstance(roles, (tuple, list)) or len(roles)!=len(REFERENCE_ROLES) or any(not isinstance(r,str) or r not in REFERENCE_ROLES for r in roles) or len(set(roles))!=len(REFERENCE_ROLES):
        raise ValueError('Use cada uma das oito vistas da prancha uma única vez.')
    return tuple(roles)

def refine_reference_alpha(image,alpha):
    """Preserve source-supported accessories on a uniform bright background.

    Source contrast is used only on verified flat bright borders. Components
    touching the cell edge are excluded to avoid restoring sheet grid lines.
    Textured/dark backgrounds keep the previous model-based behavior.
    """
    import cv2
    rgb=np.asarray(image.convert('RGB'));alpha=np.asarray(alpha).copy();h,w=alpha.shape
    count,labels,stats,_=cv2.connectedComponentsWithStats(np.uint8(alpha>100),8)
    keep=np.zeros_like(alpha,bool);minimum=max(40,.002*alpha.size)
    for label in range(1,count):
        if stats[label,cv2.CC_STAT_AREA]>=minimum:keep|=labels==label
    filtered=np.where(keep,alpha,0).astype('uint8')
    border=np.concatenate([rgb[2,2:-2],rgb[-3,2:-2],rgb[2:-2,2],rgb[2:-2,-3]]) if min(h,w)>6 else rgb.reshape(-1,3)
    background=np.median(border,axis=0);deviation=np.max(np.abs(border.astype(float)-background),axis=1)
    uniform=bool(background.min()>=245 and np.percentile(deviation,85)<=8)
    restored=np.zeros_like(keep)
    if uniform:
        contrast=np.max(np.abs(rgb.astype(float)-background),axis=2)>22
        count,source_labels,source_stats,_=cv2.connectedComponentsWithStats(np.uint8(contrast),8)
        for label in range(1,count):
            x,y,cw,ch,area=source_stats[label]
            if x<=0 or y<=0 or x+cw>=w or y+ch>=h:continue
            component=source_labels==label
            if (component&keep).sum()>=max(8,area*.02):restored|=component
        # Restore elongated lost components, excluding the ground-contact band.
        # Otherwise a cast shadow connected to a boot/tire becomes false geometry.
        yy,xx=np.nonzero(keep)
        if len(yy):
            bottom=yy.max();height=max(1,bottom-yy.min());added=restored&(~keep)
            count,added_labels,added_stats,_=cv2.connectedComponentsWithStats(added.astype('uint8'),8)
            accepted=np.zeros_like(keep);rejected_ground=0
            for label in range(1,count):
                x,y,cw,ch,area=added_stats[label]
                py,px=np.nonzero(added_labels==label)
                if y>=bottom-height*.12 or (py>=bottom-height*.12).mean()>.5:
                    rejected_ground+=int(area);continue
                if area<max(12,.0002*alpha.size) or max(cw,ch)<h*.12:continue
                covariance=np.cov(np.column_stack([px,py]),rowvar=False)
                eigen=np.linalg.eigvalsh(covariance);elongation=float(np.sqrt(max(eigen[-1],0)/max(eigen[0],.25)))
                if elongation>=3:accepted|=added_labels==label
            restored=accepted
        else:restored[:]=False;rejected_ground=0
        filtered[restored]=255
    return filtered,dict(method='model alpha + elongated source-supported accessories; ground band excluded v2',
        uniform_bright_background=uniform,background_rgb=background.tolist(),
        restored_pixels=int((restored&(alpha<=100)).sum()),rejected_ground_pixels=rejected_ground if uniform else 0,
        recovered_filtered_pixels=int((restored&(~keep)&(alpha>100)).sum()),minimum_component_area=minimum)


def prepare_reference_sheet(image_path,output,notify=lambda role:None,roles=None):
    import rembg
    image_path=Path(image_path);output=Path(output)
    output.mkdir(parents=True,exist_ok=True);source=Image.open(image_path).convert('RGB');w,h=source.size
    roles=validate_reference_roles(roles)
    session=rembg.new_session('u2net',providers=['CPUExecutionProvider']);records=[]
    canvas=Image.new('RGB',(512*4,550*2),'#30313b');draw=ImageDraw.Draw(canvas)
    for i,role in enumerate(roles):
        col=i%4;row=i//4
        box=(round(col*w/4),round(row*h/2),round((col+1)*w/4),round(row*h/2+h/2*.84))
        crop=source.crop(box);crop.save(output/f'{role}-cell.png')
        cut=rembg.remove(crop,session=session);alpha=np.array(cut.getchannel('A'),copy=True)
        alpha,alpha_report=refine_reference_alpha(crop,alpha)
        # rembg can zero RGB in transparent pixels; restored alpha needs the
        # original source colors, including every recovered accessory pixel.
        cut=Image.fromarray(np.dstack([np.asarray(crop.convert('RGB')),alpha]));bbox=cut.getbbox()
        if not bbox:raise ValueError(f'Empty segmentation: {role}')
        cut=cut.crop(bbox);cut.thumbnail((435,435),Image.Resampling.LANCZOS)
        from app.sheet_geometry import cell_to_prepared
        pixel_transform,_=cell_to_prepared({'foreground_bbox_in_cell':bbox},crop_size=cut.size)
        prepared=Image.new('RGBA',(512,512));prepared.alpha_composite(cut,((512-cut.width)//2,(512-cut.height)//2))
        prepared.save(output/f'{role}.png')
        canvas.paste(prepared,(col*512,row*550+30),prepared);draw.text((col*512+15,row*550+10),role,fill='white')
        records.append({'role':role,'file':role+'.png','source_box':box,'foreground_bbox_in_cell':bbox,
                        'prepared_crop_size':list(cut.size),'source_cell_to_prepared':pixel_transform.tolist(),
                        'use':'shape conditioning' if role in ('front','left','back','right') else 'held out from shape conditioning',
                        'texture_candidate':True,'alpha_refinement':alpha_report})
        notify(role)
    canvas.save(output/'prepared-sheet.png')
    manifest={'layout':'4x2-turnaround-v1','source_sha256':hashlib.sha256(image_path.read_bytes()).hexdigest(),
        'source_size':[w,h],'views':records,'labels_excluded':True,'background_removed':True,'manual_layout_contract':True,'source_roles':list(roles)}
    (output/'references.json').write_text(json.dumps(manifest,indent=2))
    return manifest
