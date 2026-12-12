import numpy as np
import trimesh
from PIL import Image
from app.shared_orbit import orbit_views,fit_shared_orbit
from app.coherent_control import CARDINALS
from app.head_projection import project_pixels
from app.texturing import SurfaceRenderer


def test_parallel_calibration_predicts_excluded_oblique_on_known_asymmetric_shape():
    body=trimesh.creation.box([1.1,1.5,.8]);part=trimesh.creation.icosphere(subdivisions=1,radius=.3);part.apply_translation([.6,.6,.25]);mesh=trimesh.util.concatenate([body,part]);truth=orbit_views(mesh,'parallel',[.68,11.,14.,-7.]);renderer=SurfaceRenderer(mesh,clay=True)
    try:images={r:Image.fromarray(np.uint8(np.rint(renderer.render(truth[r]['matrix'],512)*255))) for r in CARDINALS}
    finally:renderer.close()
    images['front_left']=object();views,report=fit_shared_orbit(mesh,images,'parallel',max_evaluations=700)
    assert report['training_loss']<.025 and not report['heldout_used']
    error=np.linalg.norm(project_pixels(mesh.vertices,views['front_left']['matrix'])-project_pixels(mesh.vertices,truth['front_left']['matrix']),axis=1)
    assert np.mean(error)<2 and max(error)<4
