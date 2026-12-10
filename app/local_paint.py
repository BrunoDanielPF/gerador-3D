"""Conservative estimated color for small unobserved surface patches."""
import numpy as np
import trimesh
from scipy.spatial import cKDTree


def recorded_paint_masks(conflicts,head_sources=None,wheel_sources=None):
    """Read existing diagnostic provenance; unknown map colors are protected."""
    image=np.asarray(conflicts,dtype=float)
    if image.ndim!=3 or image.shape[2]!=3:raise ValueError('Expected an RGB observation diagnostic.')
    def matches(values,color):return np.max(np.abs(values-np.uint8(np.array(color)*255)),axis=2)<=1
    observed=matches(image,[.15,.65,.35])|matches(image,[1,.12,.08])
    unobserved=matches(image,[.22,.25,.3]);protected=~(observed|unobserved)
    for sources,background in [(head_sources,[.12,.4,.75]),(wheel_sources,[.2,.25,.35])]:
        if sources is None:continue
        if np.shape(sources)!=image.shape:raise ValueError('Diagnostic dimensions do not match.')
        protected|=~matches(np.asarray(sources,dtype=float),background)
    return observed,unobserved,protected


def surface_patches(mesh):
    """Exact-position connectivity within normal-direction bins and part IDs.

    Normal bins are geometric barriers, not semantic part segmentation.
    """
    vertices,remap=np.unique(np.asarray(mesh.vertices),axis=0,return_inverse=True)
    surface=trimesh.Trimesh(vertices,remap[mesh.faces],process=False)
    directions=np.array([(x,y,z) for x in (-1,0,1) for y in (-1,0,1) for z in (-1,0,1) if x or y or z],float)
    directions/=np.linalg.norm(directions,axis=1,keepdims=True)
    bins=np.argmax(surface.face_normals@directions.T,axis=1)
    part=np.asarray(mesh.vertex_attributes.get('_PART_ID',np.zeros(len(mesh.vertices)))).reshape(-1)
    if len(part)!=len(mesh.vertices) or np.any(np.ptp(part[mesh.faces],axis=1)>0):raise ValueError('Invalid face part identities.')
    parts=part[mesh.faces[:,0]];parent=np.arange(len(mesh.faces))
    def root(index):
        while parent[index]!=index:
            parent[index]=parent[parent[index]];index=parent[index]
        return index
    for a,b in surface.face_adjacency:
        if bins[a]==bins[b] and parts[a]==parts[b]:parent[root(a)]=root(b)
    return np.array([root(i) for i in range(len(parent))])


def complete_local_paint(mesh,points,normals,colors,observed,face_ids,radius_fraction=.01,color_range=.08):
    if not 0<radius_fraction<=.02 or not 0<color_range<=.15:raise ValueError('Completion limits are outside conservative bounds.')
    points=np.asarray(points);normals=np.asarray(normals);colors=np.asarray(colors);observed=np.asarray(observed,bool);face_ids=np.asarray(face_ids)
    if points.shape!=normals.shape or points.shape!=colors.shape or points.shape!=(len(observed),3) or face_ids.shape!=(len(points),):raise ValueError('Mismatched surface samples.')
    if not np.isfinite(points).all() or not np.isfinite(normals).all() or not np.isfinite(colors).all() or np.any(face_ids<0) or np.any(face_ids>=len(mesh.faces)) or np.any(face_ids!=face_ids.astype(int)):raise ValueError('Invalid surface samples.')
    patches=surface_patches(mesh)[face_ids.astype(int)];result=colors.copy();filled=np.zeros(len(points),bool)
    radius=float(mesh.extents.max())*radius_fraction
    for patch in np.unique(patches[~observed]):
        sources=np.flatnonzero((patches==patch)&observed);targets=np.flatnonzero((patches==patch)&~observed)
        if len(sources)<8:continue
        tree=cKDTree(points[sources]);distance,indices=tree.query(points[targets],k=8,distance_upper_bound=radius)
        near=np.all(np.isfinite(distance),axis=1)
        targets=targets[near];indices=sources[indices[near]]
        if not len(targets):continue
        agreement=np.max(np.ptp(colors[indices],axis=1),axis=1)<=color_range
        facing=np.all(np.sum(normals[indices]*normals[targets,None],axis=2)>.95,axis=1)
        use=agreement&facing;selected=targets[use]
        result[selected]=np.median(colors[indices[use]],axis=1);filled[selected]=True
    report=dict(method='local consensus on connected normal-direction patches; estimated, not observed',
                radius_fraction=radius_fraction,color_range=color_range,required_neighbors=8,
                estimated_texels=int(filled.sum()),estimated_fraction=float(filled.mean()) if len(filled) else 0,
                unobserved_before=int((~observed).sum()),unobserved_after=int((~observed&~filled).sum()),
                observed_unchanged=bool(np.array_equal(result[observed],colors[observed])),
                limitation='Geometric patches are not semantic identities. Only small gaps with local color consensus are filled; no hidden detail is recovered.')
    return result,filled,report
