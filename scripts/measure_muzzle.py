from study_region_shape import RUN, trimesh, json
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from scipy.ndimage import label, find_objects
import numpy as np


def strokes(folder):
    # Fixed evaluation windows for the capybara benchmark, at 512 px.
    # No detection windows or pixel thresholds are used to generate the mesh.
    cams=known_cameras(trimesh.load(folder/'model-high.glb',force='mesh',process=False))
    results=[]
    for file in ['model.glb','model-lod1.glb','model-lod2.glb']:
        renderer=SurfaceRenderer(trimesh.load(folder/file,force='mesh',process=False))
        widths={}
        try:
            for role in ('front','left','right'):
                a=np.asarray(rgba_image(renderer.render(cams[role][1],512)))
                mask=(a[:,:,0]<105)&(a[:,:,3]>200)
                widths[role]=[x.stop-x.start for y,x in find_objects(label(mask)[0])
                              if 149<=y.start<159 and x.stop-x.start>=3]
        finally:
            renderer.close()
        results.append(widths)
    return results


if __name__=='__main__':
    dest=RUN.parent/'muzzle-v1'
    data=dict(previous=strokes(RUN/'capy/product'),current=strokes(dest/'capy/balanced'))
    print(data)
    (dest/'eyes.json').write_text(json.dumps(data))
