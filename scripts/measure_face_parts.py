"""Measure the two visible strokes in each cheek window of the cat benchmark."""
from study_region_shape import RUN, json, trimesh
from compare_painted_levels import known_cameras, SurfaceRenderer, rgba_image
from scipy.ndimage import label, find_objects
import numpy as np


def widths(image, role):
    dark=(image[:,:,0]<120)&(image[:,:,3]>180)
    boxes=find_objects(label(dark,np.ones((3,3)))[0])
    start,end=(194,223) if role=='left' else (289,318)
    return [x.stop-x.start for y,x in boxes if 166<=y.start<=187 and
            start<(x.start+x.stop)/2<end and x.stop-x.start>=3 and y.stop-y.start<12]


def measure(folder):
    cams=known_cameras(trimesh.load(folder/'model-high.glb',force='mesh',process=False))
    result=[]
    for file in ['model.glb','model-lod1.glb','model-lod2.glb']:
        mesh=trimesh.load(folder/file,force='mesh',process=False)
        renderer=SurfaceRenderer(mesh)
        try:
            result.append({r:widths(np.asarray(rgba_image(renderer.render(cams[r][1],512))),r)
                           for r in ('left','right')})
        finally:
            renderer.close()
    return result


if __name__=='__main__':
    out=RUN.parent/'face-parts-v1'
    metrics=dict(previous=measure(RUN.parent/'muzzle-v1/cat/product'),
                 current=measure(out/'cat/product'))
    print(metrics)
    (out/'strokes.json').write_text(json.dumps(metrics))
