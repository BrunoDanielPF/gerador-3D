from study_paint_detail import *
from app.frontal_field import frontal_field
from app.texturing import rasterize_uv
from PIL import Image
from scipy.ndimage import distance_transform_edt

for n,ident in CASES.items():
    folder=ROOT/'data/experiments/articulation-v1'/n
    views=json.loads((folder/'observations.json').read_text())['views']
    front=Image.open(ROOT/'data/models'/ident/'references/front.png').convert('RGBA')
    master=trimesh.load(ROOT/'data/experiments/master-atlas-v1'/n/'master/model.glb',force='mesh',process=False)
    field=frontal_field(master,front,views)
    print(n,bool(field))
    if field is None:continue
    d=RUN/n/'2'
    mesh=trimesh.load(d/'model.glb',force='mesh',process=False)
    tex=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1].astype(float)/255
    pos,_=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),len(tex))
    mask=pos[:,:,3]>.5
    tex[mask]=field(pos[mask,:3],tex[mask])
    dist,near=distance_transform_edt(~mask,return_indices=True)
    fill=(~mask)&(dist<8)
    tex[fill]=tex[near[0][fill],near[1][fill]]
    mesh.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(tex[::-1]*255,0,255)))
    mesh.export(d/'field.glb')
    for role,(img,_) in passes(mesh,known_cameras(master)).items():
        rgba_image(img).save(d/(role+'-field.png'))
