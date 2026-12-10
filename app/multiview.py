"""Visibility-aware sampling of geometry-conditioned generated paint views."""
import json
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import map_coordinates
from app.paint_controls import prepare_paint_mesh
from app.texturing import SurfaceRenderer

class MultiviewSampler:
    def __init__(self,mesh_y_up,folder,fallback=None):
        metadata=json.loads((folder/'cameras.json').read_text())
        if metadata.get('image_y')!='framebuffer':raise ValueError('Paint guide coordinate convention is missing.')
        self.rotation=np.array([[-1,0,0],[0,0,1],[0,-1,0]],float)
        self.center=np.asarray(metadata['transform']['center']);self.scale=metadata['transform']['scale']
        mesh,_=prepare_paint_mesh(mesh_y_up);renderer=SurfaceRenderer(mesh)
        self.views=[];self.extent=float(mesh.extents.max());self.coverage=[];self.fallback=fallback
        try:
            for view in metadata['views']:
                matrix=np.asarray(view['matrix']);image=np.asarray(Image.open(folder/f'paint-{view.get("tag",str(view["azimuth"]))}.png').convert('RGB'),float)/255
                # SurfaceRenderer returns top-down; paint uses framebuffer row order.
                depth=renderer.render(matrix,512,positions=True)[::-1].copy()
                self.views.append((matrix,np.asarray(view['eye']),image,depth))
        finally:renderer.close()

    def sample_surface(self,points,normals):
        original_points=points
        points=(points@self.rotation.T-self.center)*self.scale
        normals=normals@self.rotation.T
        total=np.zeros((len(points),3));weight_sum=np.zeros(len(points));covered=np.zeros(len(points),bool)
        for matrix,eye,image,depth in self.views:
            clip=np.column_stack([points,np.ones(len(points))])@matrix.T
            ndc=clip[:,:3]/clip[:,3:4];u=ndc[:,0]*.5+.5;v=ndc[:,1]*.5+.5
            coordinates=np.array([v*511,u*511]);inside=(u>=0)&(u<=1)&(v>=0)&(v<=1)
            visible=np.column_stack([map_coordinates(depth[:,:,c],coordinates,order=0,mode='nearest') for c in range(3)])
            valid=map_coordinates(depth[:,:,3],coordinates,order=0,mode='nearest')>.5
            # Orthographic cameras have parallel rays.
            direction=eye/np.linalg.norm(eye);facing=np.maximum(normals@direction,0)
            weight=inside*valid*(np.linalg.norm(visible-points,axis=1)<self.extent*.02)*facing**6
            color=np.column_stack([map_coordinates(image[:,:,c],coordinates,order=1,mode='nearest') for c in range(3)])
            total+=color*weight[:,None];weight_sum+=weight;covered|=weight>.01
        self.coverage.append(float(covered.mean()))
        # Horizontal top/bottom faces may be unobserved by the four cardinal views.
        fallback=self.fallback(original_points) if self.fallback is not None else np.tile([.65,.40,.19],(len(points),1))
        return np.where((weight_sum>1e-7)[:,None],total/np.maximum(weight_sum[:,None],1e-7),fallback)
