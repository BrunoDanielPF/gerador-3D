"""Experimental hat-band extraction and cross-view planar-strip validation."""
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image,ImageDraw
from scipy.optimize import least_squares


def _palette(features,count=4):
    center=features[np.argmin(np.linalg.norm(features-np.median(features,axis=0),axis=1))];centers=[center]
    for _ in range(count-1):
        distance=np.min(np.sum((features[:,None]-np.asarray(centers)[None])**2,axis=2),axis=1)
        if distance.max()<4:break
        centers.append(features[np.argmax(distance)])
    centers=np.asarray(centers,float)
    for _ in range(30):
        labels=np.argmin(np.sum((features[:,None]-centers[None])**2,axis=2),axis=1)
        updated=np.asarray([np.mean(features[labels==i],axis=0) if np.any(labels==i) else c for i,c in enumerate(centers)])
        if np.max(np.abs(updated-centers))<.01:break
        centers=updated
    return centers


def extract_band(images,hat_masks,output=None):
    """Select a consistent elongated color component, without prescribing its RGB."""
    features={};rgbs={};samples=[]
    for role,image in images.items():
        rgb=np.asarray(image.convert('RGB'),dtype='float32')/255;lab=cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB);lab[:,:,0]*=.35
        features[role]=lab;rgbs[role]=rgb;samples.append(lab[hat_masks[role]])
    centers=_palette(np.concatenate(samples))
    all_features=np.concatenate(samples);all_labels=np.argmin(np.sum((all_features[:,None]-centers[None])**2,axis=2),axis=1)
    dominant=int(np.argmax(np.bincount(all_labels,minlength=len(centers))))
    hypotheses=[]
    for cluster in range(len(centers)):
        per_view={};score=0.;masks={}
        for role,f in features.items():
            hat=np.asarray(hat_masks[role],bool);yy,xx=np.nonzero(hat)
            if not len(xx):continue
            x0,x1=xx.min(),xx.max();y0,y1=yy.min(),yy.max();width=max(1,x1-x0);height=max(1,y1-y0)
            labels=np.argmin(np.sum((f[:,:,None]-centers[None,None])**2,axis=3),axis=2)
            binary=np.uint8((labels==cluster)&hat);binary=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))&np.uint8(hat)
            count,connected,stats,_=cv2.connectedComponentsWithStats(binary,8);candidates=[]
            for label in range(1,count):
                x,y,w,h,area=stats[label];cy=(y+h/2-y0)/height
                if not (w>width*.35 and 1.5<w/max(1,h) and .04<h/height<.80 and .15<cy<.72 and .015<area/hat.sum()<.42):continue
                by,bx=np.nonzero(connected==label);line=np.polyfit(bx,by,1);residual=by-np.polyval(line,bx);thickness=float(np.quantile(residual,.95)-np.quantile(residual,.05))
                if not 2<=thickness<height*.35:continue
                merit=float(w/width*(1-area/max(1,w*h)*.05))
                candidates.append((merit,label,dict(box=[int(x),int(y),int(x+w),int(y+h)],area=int(area),centerline=line.tolist(),thickness_pixels=thickness,relative_center_y=float(cy))))
            if candidates:
                merit,label,record=max(candidates,key=lambda v:v[0]);per_view[role]=record;masks[role]=connected==label;score+=merit
        contrast=float(np.linalg.norm(centers[cluster]-centers[dominant]))
        hypotheses.append(dict(cluster=cluster,score=score*contrast,contrast=contrast,views=per_view,masks=masks))
    usable=[h for h in hypotheses if len(h['views'])==len(images) and h['contrast']>=8]
    selected=max(usable,key=lambda h:h['score']) if usable else None
    report=dict(accepted=selected is not None,method='shared Lab palette + elongated mid-hat components; RGB not prescribed',palette_features=centers.tolist(),candidates=[{k:v for k,v in h.items() if k!='masks'} for h in hypotheses],reason='Consistent band component found in all views.' if selected else 'No consistent narrow mid-hat color component across views.')
    if selected:
        masks=selected['masks'];report.update(cluster=selected['cluster'],views=selected['views'],color=np.median(np.concatenate([rgbs[r][m] for r,m in masks.items()]),axis=0).tolist())
    else:masks=None
    if output is not None:
        output=Path(output);output.mkdir(parents=True,exist_ok=True);canvas=Image.new('RGB',(512*len(images),552),'#151923');draw=ImageDraw.Draw(canvas)
        for i,(role,image) in enumerate(images.items()):
            tile=np.asarray(image.convert('RGB')).copy()
            if masks is not None:
                m=masks[role];Image.fromarray(np.uint8(m)*255).save(output/f'band-{role}.png');tile[m]=np.uint8(tile[m]*.45+np.array([30,225,230])*.55)
            canvas.paste(Image.fromarray(tile),(i*512,40));draw.text((i*512+12,12),role+' | '+('band found' if masks else 'abstained'),fill='white')
        canvas.save(output/'band-masks.png');(output/'band.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return masks,report


def strip_distance(points,parameters):
    a,b,c,half_width=parameters
    return (points[:,1]-a*points[:,0]-b*points[:,2]-c)/np.sqrt(1+a*a+b*b)


def fit_strip(observations,roles):
    """Fit a bounded slanted Y-up plane and stripe half-width to image bands."""
    points=np.concatenate([observations[r]['points'] for r in roles]);labels=np.concatenate([observations[r]['band'] for r in roles]);band=points[labels]
    if len(band)<30:raise ValueError('Insufficient band observations.')
    linear=np.column_stack([band[:,0],band[:,2],np.ones(len(band))]);abc=np.linalg.lstsq(linear,band[:,1],rcond=None)[0]
    extent=max(1e-6,float(np.ptp(points,axis=0).max()))
    bounds=([-.7,-.7,band[:,1].min()-extent*.15,extent*.005],[.7,.7,band[:,1].max()+extent*.15,extent*.25])
    initial=np.clip(np.r_[abc,extent*.05],np.asarray(bounds[0])+1e-6,np.asarray(bounds[1])-1e-6)
    # Uniformly sample each view and class so a broad crown cannot drown the band.
    data=[]
    for r in roles:
        for value in (False,True):
            indices=np.flatnonzero(observations[r]['band']==value);indices=indices[np.linspace(0,len(indices)-1,min(1200,len(indices))).astype(int)]
            prior=float((observations[r]['band']==value).mean())
            data.append((observations[r]['points'][indices],value,prior))
    softness=extent*.008
    def residual(p):
        values=[]
        for pts,positive,prior in data:
            d=np.abs(strip_distance(pts,p))-p[3]
            prediction=1/(1+np.exp(np.clip(d/softness,-40,40)))
            values.extend((prediction-float(positive))*np.sqrt(prior/max(1,len(pts))))
        return values
    result=least_squares(residual,initial,bounds=bounds,max_nfev=160)
    return result.x


def strip_score(observation,parameters):
    predicted=np.abs(strip_distance(observation['points'],parameters))<=parameters[3];truth=observation['band']
    union=(predicted|truth).sum();intersection=(predicted&truth).sum()
    return dict(iou=float(intersection/max(1,union)),precision=float(intersection/max(1,predicted.sum())),recall=float(intersection/max(1,truth.sum())),pixels=len(truth),band_pixels=int(truth.sum()))


def cross_validate_strip(observations):
    roles=list(observations);checks=[]
    if len(roles)<4:return None,dict(accepted=False,reason='Four canonical observations required.')
    for held in roles:
        training=[r for r in roles if r!=held];parameters=fit_strip(observations,training)
        checks.append(dict(held_out=held,training=training,parameters=parameters.tolist(),score=strip_score(observations[held],parameters)))
    accepted=all(c['score']['iou']>=.60 and c['score']['precision']>=.70 for c in checks)
    parameters=fit_strip(observations,roles)
    report=dict(accepted=accepted,checks=checks,all_view_parameters=parameters.tolist(),all_view_scores={r:strip_score(observations[r],parameters) for r in roles},method='bounded planar strip; leave-one-view-out validation',limitations=['Band masks and fitted cameras are hypotheses','A plane cannot represent an arbitrary wavy band','No geometry modification'])
    return (parameters if accepted else None),report


def curved_strip_mask(points,model):
    origin=np.asarray(model['origin']);scale=model['scale'];q=(points-origin)/scale
    x,z=q[:,0],q[:,2];p=np.asarray(model['parameters'])
    center=p[0]+p[1]*x+p[2]*z+p[3]*x*x+p[4]*x*z+p[5]*z*z
    width=np.exp(np.clip(p[6]+p[7]*x+p[8]*z,-7,-.9))
    return np.abs(q[:,1]-center)<=width


def fit_curved_strip(observations,roles):
    points=np.concatenate([observations[r]['points'] for r in roles]);origin=points.mean(axis=0);scale=max(1e-6,float(np.ptp(points,axis=0).max()))
    data=[]
    for role in roles:
        o=observations[role]
        for value in (False,True):
            indices=np.flatnonzero(o['band']==value)
            if not len(indices):raise ValueError('Both band and hat background observations are required.')
            indices=indices[np.linspace(0,len(indices)-1,min(1000,len(indices))).astype(int)]
            prior=float((o['band']==value).mean())
            data.append(((o['points'][indices]-origin)/scale,float(value),prior))
    pts=np.concatenate([a for a,_,_ in data]);truth=np.concatenate([np.full(len(a),b) for a,b,_ in data]);weights=np.concatenate([np.full(len(a),np.sqrt(prior/len(a))) for a,_,prior in data])
    x,y,z=pts.T;features=np.column_stack([np.ones(len(x)),x,z,x*x,x*z,z*z]);positive=truth>.5
    ridge=np.diag([.0001,.001,.001,.02,.02,.02]);abc=np.linalg.solve(features[positive].T@features[positive]+ridge,features[positive].T@y[positive])
    initial=np.r_[np.clip(abc,-.8,.8),np.log(.045),0,0]
    lower=np.r_[np.full(6,-1.),-6.,-3.,-3.];upper=np.r_[np.full(6,1.),-1.,3.,3.]
    def residual(p):
        center=features@p[:6];width=np.exp(np.clip(p[6]+p[7]*x+p[8]*z,-7,-.9))
        distance=np.abs(y-center)-width;prediction=1/(1+np.exp(np.clip(distance/.008,-40,40)))
        return np.r_[(prediction-truth)*weights,p[3:6]*.04,p[7:9]*.01]
    result=least_squares(residual,initial,bounds=(lower,upper),max_nfev=200)
    return dict(origin=origin.tolist(),scale=scale,parameters=result.x.tolist())


def _mask_score(predicted,truth):
    overlap=int((predicted&truth).sum())
    return dict(iou=overlap/max(1,int((predicted|truth).sum())),precision=overlap/max(1,int(predicted.sum())),recall=overlap/max(1,int(truth.sum())),pixels=len(truth),band_pixels=int(truth.sum()))


def cross_validate_curved_strip(observations):
    roles=list(observations);checks=[]
    if len(roles)<4:return None,dict(accepted=False,reason='Four canonical observations required.')
    for held in roles:
        training=[r for r in roles if r!=held];model=fit_curved_strip(observations,training);o=observations[held]
        checks.append(dict(held_out=held,training=training,model=model,score=_mask_score(curved_strip_mask(o['points'],model),o['band'])))
    model=fit_curved_strip(observations,roles);accepted=all(c['score']['iou']>=.60 and c['score']['precision']>=.70 for c in checks)
    report=dict(accepted=accepted,checks=checks,all_view_model=model,all_view_scores={r:_mask_score(curved_strip_mask(observations[r]['points'],model),observations[r]['band']) for r in roles},method='bounded quadratic strip with variable width; leave-one-view-out validation',limitations=['Higher flexibility can overfit; held-out checks are required','Source masks and fitted cameras are not ground truth','No geometry modification'])
    return (model if accepted else None),report


class CoherentHatSampler:
    """Experimental stable source ranking by position around one convex hat."""
    def __init__(self,base,masks,center,part_id=20):
        self.base=base;self.masks=masks;self.center=np.asarray(center,dtype=float);self.part_id=part_id;self.coverage=base.coverage

    def sample_surface_parts(self,points,normals,ids):
        from scipy.ndimage import map_coordinates
        colors=self.base.sample_surface(points,normals);before=colors.copy();selected=ids==self.part_id;indices=np.flatnonzero(selected);p=points[selected];n=normals[selected]
        radial=p[:,[0,2]]-self.center[[0,2]];radius=np.linalg.norm(radial,axis=1);radial/=np.maximum(radius[:,None],1e-8)
        best=np.zeros(len(indices));chosen=np.full(len(indices),-1);rejected=np.zeros(len(indices),bool)
        for index,(role,color,weight,facing) in enumerate(self.base.observations(p,n)):
            if role not in self.masks:continue
            view=next(v for v in self.base.views if v[0]==role);matrix=view[3];clip=np.column_stack([p,np.ones(len(p))])@matrix.T;xy=(clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5)*511
            inside=map_coordinates(np.asarray(self.masks[role],float),[xy[:,1],xy[:,0]],order=0,mode='constant',cval=0)>.5
            direction=np.asarray(view[2]['position'])[[0,2]]-self.center[[0,2]];direction/=np.maximum(np.linalg.norm(direction),1e-8)
            rank=np.maximum(radial@direction,0)**4
            # A near-horizontal crown is a single patch; prefer the same source
            # rather than alternating between images on noisy vertex normals.
            top=(n[:,1]>.65)|(radius<.025)
            rank[top]=1 if role=='front' else .7 if role=='back' else .5
            usable=inside&(weight>.0001);rejected|=(weight>.0001)&(~inside)
            rank*=usable;use=rank>best;colors[indices[use]]=color[use];best[use]=rank[use];chosen[use]=index
        self.last_labels=self.base.last_labels.copy();self.last_labels[indices[chosen>=0]]=chosen[chosen>=0]
        self.last_report=dict(self.base.last_report,coherent_hat=dict(applied=True,texels=len(indices),observed_fraction=float((best>0).mean()) if len(indices) else 0,preserved_fraction=float((best==0).mean()) if len(indices) else 0,changed_fraction=float((np.max(np.abs(colors[selected]-before[selected]),axis=1)>1/255).mean()) if len(indices) else 0,method='radial source ranking with one crown source; original depth and masks remain mandatory',limitations=['Assumes one convex hat crown','No band geometry is imposed','Source disagreement can still leave seams']))
        palette=np.array([[.9,.2,.2],[.2,.8,.3],[.2,.4,.9],[.9,.7,.1]])
        diagnostic=np.tile([.2,.25,.35],(len(points),1));diagnostic[selected]=[.7,.4,.8]
        for index in range(len(self.base.views)):diagnostic[indices[chosen==index]]=palette[index%4]
        self.last_diagnostics=dict(self.base.last_diagnostics,**{'coherent-hat-sources':diagnostic})
        return colors
