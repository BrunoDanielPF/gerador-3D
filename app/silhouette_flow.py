"""Research-only smooth 3D displacement from first-hit silhouette correspondences."""
import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt, gaussian_filter, map_coordinates
from .texturing import SurfaceRenderer


def residual_motion(xy, normals, offsets, keep):
    """Remove a bounded global image shift and zoom from normal displacements."""
    from scipy.optimize import least_squares
    if keep.sum() < 40:
        return offsets, None
    centered = xy - 255.5
    design = np.column_stack((normals, (normals*centered).sum(1)))
    observed = (normals*offsets).sum(1)
    if np.linalg.matrix_rank(design[keep]) < 3:
        return offsets, None
    limits = np.array([6., 6., .035])
    fit = least_squares(lambda p: design[keep] @ p - observed[keep],
                        np.zeros(3), bounds=(-limits, limits), loss="soft_l1", f_scale=1.5)
    if not fit.success:
        return offsets, None
    motion = design @ fit.x
    return offsets - normals * motion[:, None], fit.x.tolist()


def agreement_weight(votes):
    """Two distinct views must support motion. Opposing evidence vetoes it."""
    strength = np.zeros(len(votes[0]))
    conflict = np.zeros_like(strength)
    for i, a in enumerate(votes):
        for b in votes[:i]:
            lengths = np.linalg.norm(a[:,:3], axis=1)*np.linalg.norm(b[:,:3], axis=1)
            cosine = (a[:,:3]*b[:,:3]).sum(1)/np.maximum(lengths,1e-20)
            support = np.minimum(a[:,3], b[:,3])
            reliability = np.clip((support-.02)/.10,0,1)
            strength = np.maximum(strength, reliability*np.clip((cosine-.25)/.5,0,1))
            conflict = np.maximum(conflict, reliability*np.clip(-cosine*2,0,1))
    return strength*(1-conflict)


def region_support(vertices, matrix, pos, region, tolerance):
    """Count projected membership separately from a visible first surface hit."""
    clip = vertices @ matrix[:,:3].T + matrix[:,3]
    xy = clip[:,:2] / np.maximum(clip[:,3:],1e-9)
    uv = np.floor((xy*[1,-1]+1)*256).astype(int)
    inside = (clip[:,3]>0) & ((uv>=0)&(uv<512)).all(1)
    x,y = np.clip(uv,0,511).T
    hit = pos[y,x]
    visible = inside & (hit[:,3]>.5) & (np.linalg.norm(hit[:,:3]-vertices,axis=1)<=tolerance)
    member = inside & (region[y,x]>128)
    return member, visible & member, visible & ~member


def refine(mesh, matrices, refs, *, compensate=False, consensus=False, regions=None):
    origin = mesh.bounds[0]
    extent = mesh.extents.max()
    scale = 40 / extent
    field = np.zeros((49,49,49,4))
    votes = []
    coords = ((mesh.vertices-origin)*scale+4).T
    counts = {}
    framing = {}
    evidence = np.zeros((3,len(mesh.vertices)),dtype=int)
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        for role, matrix in matrices.items():
            if regions is not None and role not in regions:
                continue
            pos = renderer.render(matrix,512,positions=True)
            if regions is not None:
                evidence += np.asarray(region_support(mesh.vertices,matrix,pos,regions[role],extent*.008))
            mask = pos[:,:,3] > .5
            expected = np.asarray(refs[role].getchannel("A")) > 128
            if not mask.any() or not expected.any():
                raise ValueError("Empty silhouette")
            edge = expected & ~binary_erosion(expected)
            distance, nearest = distance_transform_edt(~edge,return_indices=True)
            y,x = np.nonzero(mask & ~binary_erosion(mask))
            ty,tx = nearest[:,y,x]
            def normal(m):
                dy,dx = np.gradient(gaussian_filter(m.astype(float),1.5))
                g = np.stack([dx,dy],axis=-1)
                return g / np.maximum(np.linalg.norm(g,axis=-1,keepdims=True),1e-6)
            n = normal(mask)[y,x]
            agree = (n*normal(expected)[ty,tx]).sum(1) > .8
            keep = agree & (distance[y,x] <= 12)
            if regions is not None:
                keep &= regions[role][ty,tx]>128
            counts[role] = [int(keep.sum()),len(x)]
            p = pos[y,x,:3]
            w = p @ matrix[3,:3] + matrix[3,3]
            offsets = np.column_stack((tx-x,ty-y))
            if compensate:
                offsets, framing[role] = residual_motion(np.column_stack((x,y)),n,offsets,keep)
            step = offsets * [1,-1] * w[:,None] / 256
            basis = matrix[:2,:3]
            delta = step @ (basis / np.sum(basis*basis,axis=1)[:,None])
            nodes = np.rint((p[keep]-origin)*scale+4).astype(int)
            layer = np.zeros_like(field)
            np.add.at(layer,tuple(nodes.T),np.column_stack((delta[keep],np.ones(keep.sum()))))
            field += layer
            if consensus:
                layer = gaussian_filter(layer,(1.25,1.25,1.25,0),truncate=3)
                votes.append(layer.reshape(-1,4))
    finally:
        renderer.close()
    field = gaussian_filter(field,(1.25,1.25,1.25,0),truncate=3)
    flow = field[:,:,:,:3] / (field[:,:,:,3:]+.15)
    supported = None
    if consensus:
        grid = agreement_weight(votes).reshape(field.shape[:3])
        flow *= grid[:,:,:,None]
        weights = map_coordinates(grid,coords,order=1)
        supported = int((weights>0).sum())
    # Bound each spatial derivative, including between adjacent grid samples.
    slope = max(np.linalg.norm(np.diff(flow,axis=i),axis=-1).max() for i in range(3))*scale
    gain = min(.85,.45/max(slope,1e-9))
    change = gain*np.column_stack([map_coordinates(v,coords,order=1) for v in np.moveaxis(flow,-1,0)])
    regional = None
    if regions is not None:
        from scipy.spatial import cKDTree
        eligible = (evidence[0]>=2)&(evidence[1]>=1)&(evidence[2]==0)
        taper = eligible.astype(float)
        if eligible.any() and not eligible.all():
            distances = cKDTree(mesh.vertices[~eligible]).query(mesh.vertices[eligible])[0]
            taper[eligible] = np.clip(distances/(extent*.025),0,1)
        regional = dict(eligible=int(eligible.sum()),visible_two=int((evidence[1]>=2).sum()),
                        conflicting=int(((evidence[1]>0)&(evidence[2]>0)).sum()),
                        outside_moving_before=int((~eligible & (np.linalg.norm(change,axis=1)>0)).sum()))
        change *= taper[:,None]
    output = mesh.copy()
    output.vertices = mesh.vertices + change
    if not np.array_equal(mesh.faces,output.faces) or not np.isfinite(output.vertices).all():
        raise ValueError("Invalid surface")
    def cross(points):
        a,b,c = points[mesh.faces].transpose(1,0,2)
        return np.cross(b-a,c-a)
    original = cross(mesh.vertices)
    valid = np.linalg.norm(original,axis=1)>0
    def invalid(points):
        normals = cross(points)
        return valid & ((normals*original).sum(1)<=0)
    def check(points):
        return int(invalid(points).sum())
    # Nearly collinear triangles can invert even under bounded grid gradients.
    # Translate each affected triangle rigidly, then recheck its neighbours.
    repairs = []
    for _ in range(4):
        bad = invalid(output.vertices) | invalid(output.vertices.astype('f4').astype(float))
        if not bad.any():
            break
        repairs.append(int(bad.sum()))
        for ids in mesh.faces[bad]:
            locked = (consensus and (weights[ids]==0).any()) or (regions is not None and not eligible[ids].all())
            change[ids] = 0 if locked else change[ids].mean(axis=0)
        output.vertices = mesh.vertices + change
    flipped = check(output.vertices)
    serialized = check(output.vertices.astype('f4').astype(float))
    rejected = bool(flipped or serialized)
    if rejected:
        output = mesh.copy()
        change.fill(0)
    lengths = np.linalg.norm(change,axis=1)
    if regional is not None:
        regional["outside_moving_after"] = int((lengths[~eligible]>0).sum())
    return output, dict(matches_total=counts,framing=framing,gain=float(gain),flipped=flipped,repair_counts=repairs,
                        supported_vertices=supported,region=regional,
                        returned_original=rejected, invalid_counts_before_fallback=True,
                        original_zero_area=int((~valid).sum()),float32_invalid=serialized,
                        baseline_float32_invalid=check(mesh.vertices.astype('f4').astype(float)),
                        stationary=int((lengths==0).sum()),vertices=len(change),
                        max_relative=float(lengths.max()/extent))
