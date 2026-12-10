import numpy as np
import trimesh
from PIL import Image
from app.reference_views import ReferenceSetSampler
from app.texturing import pose_matrix

def test_named_reference_projection_keeps_front_and_back_appearance_separate():
    mesh=trimesh.creation.box();mesh.visual.vertex_colors=[160,160,160,255]
    views={}
    for role,eye,color in [('front',[3,0,0],(255,0,0,255)),('back',[-3,0,0],(0,0,255,255))]:
        views[role]=(Image.new('RGBA',(512,512),color),{'position':eye},pose_matrix(eye,[0,0,0]))
    sampler=ReferenceSetSampler(mesh,views,fallback=(.2,.2,.2))
    colors=sampler.sample_surface(np.array([[.5,0,0],[-.5,0,0],[0,0,0]]),np.array([[1,0,0],[-1,0,0],[1,0,0]]))
    assert np.allclose(colors,[[1,0,0],[0,0,1],[.2,.2,.2]])
