"""Conservative component winding audit using first-hit camera observations."""
import numpy as np
import trimesh
from .projection_visibility import FirstHitVisibility


def orient_visible_components(mesh,eyes,max_samples=4096):
    if not eyes or max_samples<20:raise ValueError('Training cameras and sufficient sampling budget required.')
    output=mesh.copy();labels=trimesh.graph.connected_component_labels(mesh.face_adjacency,node_count=len(mesh.faces));area=mesh.area_faces
    rng=np.random.default_rng(12345);count=min(len(mesh.faces),max_samples);indices=np.sort(rng.choice(len(mesh.faces),count,replace=False,p=area/area.sum()))
    visibility=FirstHitVisibility(mesh);points=mesh.triangles_center[indices];normals=mesh.face_normals[indices];positive=np.zeros(count,int);negative=np.zeros(count,int)
    for eye in eyes:
        eye=np.asarray(eye,float)
        if eye.shape!=(3,) or not np.isfinite(eye).all():raise ValueError('Finite camera position required.')
        delta=eye-points;delta/=np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),1e-12);dot=np.sum(normals*delta,axis=1);visible=visibility.visible(points,eye)
        positive+=visible&(dot>.2);negative+=visible&(dot<-.2)
    records=[];flip=np.zeros(len(mesh.faces),bool)
    for label in np.unique(labels):
        subset=labels[indices]==label;pos=int(positive[subset].sum());neg=int(negative[subset].sum());total=pos+neg
        reversed_winding=total>=20 and neg/max(1,total)>=.9
        if reversed_winding:flip|=labels==label
        records.append(dict(component=int(label),positive_observations=pos,negative_observations=neg,reversed=reversed_winding,abstained=total<20 or (min(pos,neg)/max(1,total)>.1)))
    faces=output.faces.copy();faces[flip]=faces[flip,::-1];output.faces=faces
    if not np.array_equal(output.vertices,mesh.vertices) or not np.array_equal(np.sort(output.faces,axis=1),np.sort(mesh.faces,axis=1)):raise ValueError('Orientation audit changed surface geometry.')
    return output,dict(sampled_faces=count,reversed_faces=int(flip.sum()),components=records,geometry_surface_exact=True,closed_before=bool(mesh.is_watertight),closed_after=bool(output.is_watertight),limitation='Orientation only, not hole closure, anatomy or shape repair. Ambiguous components are unchanged.')
