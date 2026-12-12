"""Shared similarity placement of cached heads, fitted on cardinal masks only."""
import numpy as np
import trimesh
from PIL import Image
from scipy.optimize import minimize
from .master_benchmark import placement_transform
from .texturing import SurfaceRenderer

CARDINALS=('front','left','back','right')


def fit_head_placement(mesh,matrices,masks,max_evaluations=800):
    roles=[r for r in CARDINALS if r in masks and r in matrices]
    if 'front' not in roles or not any(r in roles for r in ('left','right')):raise ValueError('Frontal and lateral cardinal evidence required.')
    if any(np.asarray(masks[r]).shape!=(512,512) or not (np.asarray(masks[r])>128).any() for r in roles):raise ValueError('Nonempty 512px cardinal masks required.')
    extent=float(mesh.extents.max());center=mesh.bounds.mean(0)
    if not np.isfinite(extent) or extent<=1e-7:raise ValueError('Nondegenerate head required.')
    proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy();vertices=proxy.vertices.copy();normals=proxy.vertex_normals.copy();renderer=SurfaceRenderer(proxy,clay=True)
    targets={r:np.asarray(Image.fromarray(np.uint8(np.asarray(masks[r])>128)*255).resize((128,128),Image.Resampling.NEAREST))>128 for r in roles}
    def objective(p):
        moved=trimesh.transform_points(vertices,placement_transform(center,p))
        with renderer.ctx:renderer.buffer.write(np.c_[moved,normals].astype('f4').tobytes())
        losses=[]
        for role in roles:
            predicted=renderer.render(matrices[role],128)[:,:,3]>.5;expected=targets[role];losses.append(1-float((predicted&expected).sum()/max(1,(predicted|expected).sum())))
        return float(np.mean(losses)+.0001*np.sum(np.r_[p[:3]/extent,p[3]-1]**2))
    initial=np.array([0.,0.,0.,1.])
    try:
        before=objective(initial);fit=minimize(objective,initial,method='Powell',bounds=[(-extent*.25,extent*.25)]*3+[(.6,1.4)],options=dict(maxfev=max_evaluations,maxiter=20,xtol=.0002,ftol=.0001));p=fit.x if fit.fun<before else initial;after=objective(p)
    finally:renderer.close()
    matrix=placement_transform(center,p);output=mesh.copy();output.apply_transform(matrix)
    return output,dict(matrix=matrix.tolist(),parameters=p.tolist(),training_roles=roles,heldout_used=False,cameras_changed=False,depth_translation_free=True,loss_before=before,loss_after=after,optimizer_success=bool(fit.success),evaluations=int(fit.nfev),translation_limit=extent*.25,scale_bounds=[.6,1.4],proxy_triangles=len(proxy.faces),surface_deformation=False,
        limitation='Shared similarity only, cameras fixed. Does not resolve source pose inconsistencies or establish anatomy. Accepted mask hypotheses are not ground truth.')
