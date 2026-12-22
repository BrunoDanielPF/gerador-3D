"""Bake actual named turnaround images, with visibility and canonical-view bounds."""
import numpy as np
from scipy.ndimage import map_coordinates
from app.texturing import SurfaceRenderer,TextureBaker

class ReferenceSetSampler:
    def __init__(self,mesh,views,fallback=(.65,.42,.22),blend_compatible=False,precise_visibility=False):
        self.blend_compatible=blend_compatible
        self.visibility=None;self.visibility_counts={}
        if precise_visibility:
            from app.projection_visibility import FirstHitVisibility
            self.visibility=FirstHitVisibility(mesh)
        self.views=[];self.coverage=[];self.fallback=fallback;self.extent=float(mesh.extents.max())
        renderer=SurfaceRenderer(mesh)
        try:
            for role,(image,camera,matrix) in views.items():
                depth=renderer.render(matrix,512,positions=True)
                self.views.append((role,np.asarray(image.resize((512,512)),float)/255,camera,np.asarray(matrix),depth))
        finally:renderer.close()

    def sample_surface(self,points,normals):
        colors=np.tile(np.asarray(self.fallback,dtype=float),(len(points),1));best=np.zeros(len(points));labels=np.full(len(points),-1)
        count=np.zeros(len(points),int);minimum=np.ones((len(points),3));maximum=np.zeros((len(points),3))
        samples=[]
        for index,(role,color,weight,facing) in enumerate(self.observations(points,normals)):
            if self.blend_compatible:samples.append((color,weight))
            usable=weight>.002;count+=usable
            minimum=np.minimum(minimum,np.where(usable[:,None],color,1));maximum=np.maximum(maximum,np.where(usable[:,None],color,0))
            selected=(weight>best)&(weight>.0001)
            colors[selected]=color[selected];best[selected]=weight[selected];labels[selected]=index
        if self.blend_compatible:
            # Blend only projections that agree in RGB. Incompatible features
            # keep the winner, so eyes/logos are not averaged into ghost images.
            total=np.zeros(len(points));accumulated=np.zeros_like(colors);blended=np.zeros(len(points),int)
            for color,weight in samples:
                compatible=(np.max(np.abs(color-colors),axis=1)<.10)&(weight>.002)&(weight>best*.2)
                weight=weight*compatible;accumulated+=color*weight[:,None];total+=weight;blended+=compatible
            use=blended>1;colors[use]=accumulated[use]/np.maximum(total[use,None],1e-8)
        overlap=count>=2;disagreement=np.mean(maximum-minimum,axis=1)
        conflict=overlap&(disagreement>.18)
        self.last_labels=labels
        self.last_observed=labels>=0;self.last_protected=np.zeros(len(points),bool)
        self.last_report={'observed_fraction':float((best>0).mean()),'overlap_fraction':float(overlap.mean()),
                          'photometric_conflict_fraction':float(conflict.mean()),
                          'conflict_fraction_of_overlap':float(conflict.sum()/max(1,overlap.sum())),
                          'interpretation':'RGB disagreement between visible projections; not a semantic face-error detector.'}
        if self.blend_compatible:self.last_report['compatible_blended_fraction']=float(use.mean())
        if getattr(self,'visibility',None) is not None:self.last_report['first_hit_visibility']=dict(views=self.visibility_counts.copy(),tolerance=self.visibility.tolerance,
            limitation='Rejects occluded projections on this LOD; does not identify parts or correct camera/geometry errors.')
        diagnostic=np.tile([.22,.25,.3],(len(points),1));diagnostic[best>0]=[.15,.65,.35];diagnostic[conflict]=[1,.12,.08]
        self.last_diagnostics={'conflicts':diagnostic}
        self.coverage.append(float((best>0).mean()))
        return colors

    def observations(self,points,normals,*,registration=None,pixel_centers=False):
        for role,image,camera,matrix,depth in self.views:
            if camera.get('projection_enabled') is False:continue
            clip=np.column_stack([points,np.ones(len(points))])@matrix.T;ndc=clip[:,:3]/clip[:,3:4]
            u=ndc[:,0]*.5+.5;v=.5-ndc[:,1]*.5;coordinates=np.array([v*511,u*511])
            if pixel_centers:
                coordinates=np.array([v*512-.5,u*512-.5])
            valid=(u>=0)&(u<=1)&(v>=0)&(v<=1)&(clip[:,3]>0)
            visible=np.column_stack([map_coordinates(depth[:,:,c],coordinates,order=0,mode='nearest') for c in range(3)])
            valid&=map_coordinates(depth[:,:,3],coordinates,order=0,mode='nearest')>.5
            direction=np.asarray(camera['position'])-points;direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-8)
            facing=np.maximum(np.sum(normals*direction,axis=1),0)
            if registration is not None:
                coordinates=coordinates+np.stack([map_coordinates(axis,coordinates,order=1,mode='nearest')
                                                  for axis in registration[role]])
            alpha=map_coordinates(image[:,:,3],coordinates,order=1,mode='constant',cval=0)
            weight=valid*(np.linalg.norm(visible-points,axis=1)<self.extent*.02)*facing**4*(alpha>.9)
            if getattr(self,'visibility',None) is not None:
                candidates=np.flatnonzero(weight>.0001)
                exact=self.visibility.visible(points[candidates],camera['position'])
                weight[candidates[~exact]]=0
                self.visibility_counts[role]={'raster_candidates':len(candidates),'ray_rejected':int((~exact).sum()),'ray_visible':int(exact.sum())}
            color=np.column_stack([map_coordinates(image[:,:,channel],coordinates,order=1,mode='nearest') for channel in range(3)])
            yield role,color,weight,facing

class CoherentHeadSampler(ReferenceSetSampler):
    def __init__(self,mesh,views,region,patches,blend_compatible=False,precise_visibility=False):
        super().__init__(mesh,views,blend_compatible=blend_compatible,precise_visibility=precise_visibility);self.region=region
        self.local=ReferenceSetSampler(mesh,patches,precise_visibility=precise_visibility)

    def sample_surface(self,points,normals):
        colors=super().sample_surface(points,normals);baseline=colors.copy();head=self.region.mask(points);indices=np.flatnonzero(head)
        from app.head_projection import project_pixels
        frontal=next(v for v in self.views if v[0]=='front')
        pixel=project_pixels(points[head],frontal[3]);box=self.region.nose_box
        in_nose=np.all((pixel>=box[:2])&(pixel<=box[2:]),axis=1)
        front_color=front_weight=front_facing=None
        for role,color,weight,facing in self.observations(points[head],normals[head]):
            if role=='front':front_color,front_weight,front_facing=color,weight,facing;break
        nose_allowed=in_nose&(front_weight>.002)&(front_facing>.45)
        def in_boxes(pixels,boxes):
            inside=np.zeros(len(pixels),bool)
            for box in boxes:
                box=np.array(box);inside|=np.all((pixels>=box[:2])&(pixels<=box[2:]),axis=1)
            return inside
        front_pixel=project_pixels(points[head],frontal[3])
        eye_allowed=in_boxes(front_pixel,getattr(self.region,'eye_boxes',[]))&(front_weight>.0001)&(front_facing>.25)
        assigned=np.zeros(len(indices),bool);rejected=np.zeros(len(indices),bool);eye_rejected=np.zeros(len(indices),bool)
        for patch_index,(role,color,weight,facing) in enumerate(self.local.observations(points[head],normals[head])):
            # Preserve one coherent oblique patch wherever it is confidently visible.
            # A second patch fills its hidden side, not arbitrary high-facing islands.
            local_view=self.local.views[patch_index];pixel=project_pixels(points[head],local_view[3]);box=np.array(local_view[2]['nose_box'])
            nose_pixel=np.all((pixel>=box[:2])&(pixel<=box[2:]),axis=1)
            forbidden_nose=nose_pixel&(~nose_allowed)
            # Reject a duplicate only where the frontal view can also observe
            # the surface. Otherwise a valid side eye would disappear.
            forbidden_eye=in_boxes(pixel,local_view[2].get('eye_boxes',[]))&(~eye_allowed)&(front_weight>.002)&(front_facing>.45)
            eye_rejected|=forbidden_eye&(~assigned)&(weight>.0001)
            forbidden_feature=forbidden_nose|forbidden_eye
            # A muzzle observed in an oblique image must not create another muzzle
            # on the side of the skull. Fill rejected duplication with local fur.
            reject=forbidden_feature&(~assigned)&(weight>.0001)
            rejected|=forbidden_nose&(~assigned)&(weight>.0001)
            colors[indices[reject]]=self.region.fur_color
            selected=(~assigned)&(~forbidden_feature)&(weight>.0001)&(facing>.25)
            colors[indices[selected]]=color[selected];self.last_labels[indices[selected]]=len(self.views)+patch_index
            assigned|=selected
        preserve_front=((front_weight>.002)&((front_facing>.65)|nose_allowed))|eye_allowed
        colors[indices[preserve_front]]=front_color[preserve_front];self.last_labels[indices[preserve_front]]=0
        assigned|=preserve_front
        source_map=np.tile([.12,.4,.75],(len(points),1));source_map[head]=[1,.45,.05]
        for i in range(len(self.local.views)):source_map[self.last_labels==len(self.views)+i]=[.8,.15,.75] if i==0 else [.35,.1,.7]
        self.last_diagnostics['head-sources']=source_map
        self.last_observed=self.last_labels>=0;self.last_protected=head.copy()
        rejection_map=np.tile([.15,.3,.5],(len(points),1));rejection_map[head]=[.15,.65,.35];rejection_map[indices[rejected]]=[1,.12,.08]
        self.last_diagnostics['muzzle-rejections']=rejection_map
        if getattr(self.region,'eye_boxes',[]):
            eye_map=np.tile([.15,.3,.5],(len(points),1));eye_map[head]=[.15,.65,.35];eye_map[indices[eye_rejected]]=[1,.12,.08]
            self.last_diagnostics['eye-rejections']=eye_map
        self.last_report.update(head_fraction=float(head.mean()),head_corrected_fraction=float(assigned.mean()) if len(assigned) else 0,
                                frontal_muzzle_preserved=True,
                                changed_fraction=float((np.abs(colors-baseline).max(axis=1)>1/255).mean()),
                                rejected_muzzle_projection_fraction_of_head=float(rejected.mean()) if len(rejected) else 0,
                                rejected_eye_projection_fraction_of_head=float(eye_rejected.mean()) if len(eye_rejected) else 0)
        return colors

class ReferenceSetBaker(TextureBaker):
    def __init__(self,source,views,resolution=1024,head_alignment=None,blend_compatible=False,wheel_paint=None,precise_visibility=False,local_paint_completion=False):
        self.views=views;self.head_alignment=head_alignment;self.blend_compatible=blend_compatible;self.wheel_paint=wheel_paint
        self.precise_visibility=precise_visibility
        front=views['front']
        super().__init__(source,front[0],lambda points:np.tile([.65,.42,.22],(len(points),1)),
                         resolution,0,calibration=(front[1],front[2]))
        if local_paint_completion and not precise_visibility:raise ValueError('Local completion requires first-hit visibility.')
        self.local_paint_completion=local_paint_completion

    def __call__(self,mesh,filename,folder):
        sampler=CoherentHeadSampler(mesh,self.views,*self.head_alignment,blend_compatible=self.blend_compatible,precise_visibility=self.precise_visibility) if self.head_alignment else ReferenceSetSampler(mesh,self.views,blend_compatible=self.blend_compatible,precise_visibility=self.precise_visibility)
        if self.wheel_paint:
            from app.wheel_paint import WheelPaintSampler
            sampler=WheelPaintSampler(sampler,*self.wheel_paint)
        self.color_sampler=sampler
        result=super().__call__(mesh,filename,folder)
        self.last_stats.update(reference_view_coverage=round(sampler.coverage[-1],4),
                               reference_views=list(self.views),appearance_revision=('coherent-head-eyes-v2' if getattr(self.head_alignment[0],'eye_boxes',[]) else 'coherent-head-v1') if self.head_alignment else 'named-reference-views-v1',
                               projection_quality=sampler.last_report)
        return result
