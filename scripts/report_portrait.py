from study_region_shape import RUN,ROOT,CASES,OUT,trimesh,json
from compare_painted_levels import known_cameras,SurfaceRenderer,rgba_image
from app.portrait import nose_volume
from PIL import Image,ImageDraw,ImageFont
import numpy as np

src=ROOT/'data/models'/CASES['fisher']
prior=RUN.parent/'paint-detail-v1/production/fisher/single-v2'
new=RUN.parent/'visibility-v1/stable'
views=json.loads((OUT/'fisher/observations.json').read_text())['views']
def load(path):
    return trimesh.load(path,force='mesh',process=False)
raw=load(src/'model-high.glb')
files=['model-high.glb','model.glb','model-lod1.glb','model-lod2.glb']
models={tag+str(i):load(directory/file) for i,file in enumerate(files)
        for tag,directory in [('old',prior),('new',new)]}
stats=nose_volume(raw,src/'references',views,compare=models)
for tag,errors in stats.items():
    print(tag, np.round(list(errors.values()),3))
(new/'depth-validation.json').write_text(json.dumps(stats,indent=2))
from app.texturing import rasterize_uv
for i in range(1,4):
    a,b=models['old'+str(i)],models['new'+str(i)]
    np.testing.assert_array_equal(a.faces,b.faces)
    np.testing.assert_array_equal(a.visual.uv,b.visual.uv)
    np.testing.assert_array_equal(a.vertices[:,:2],b.vertices[:,:2])
    tex=lambda m:np.asarray(m.visual.material.baseColorTexture.convert('RGB'))[::-1].astype(float)
    diff=np.max(abs(tex(a)-tex(b)),axis=2)
    points,_=rasterize_uv(a,a.faces,a.visual.uv,np.arange(len(a.vertices)),len(diff))
    occupied=points[:,:,3]>.5
    near=(abs(points[:,:,0])<.11)&(points[:,:,1]>1.5)&(points[:,:,1]<1.8)&(points[:,:,2]>.06)
    print(i,'outside',int(((diff>1)&occupied&~near).sum()),'inside',int(((diff>1)&occupied&near).sum()))
    print('peak outside',diff[occupied&~near].max())
board=Image.new('RGB',(900,950),'#152237')
draw=ImageDraw.Draw(board)
cam=known_cameras(raw)
for i,(label,tag) in enumerate([('Referência',None),('Anterior','old1'),('Atual','new1')]):
    draw.text((150+i*300,25),label,font=ImageFont.truetype('arialbd.ttf',23),fill='white',anchor='mm')
    rr=SurfaceRenderer(models[tag]) if tag else None
    for j,role in enumerate(['front','left','front_left']):
        if rr:
            image=rgba_image(rr.render(cam[role][1],1536))
        else:
            image=Image.open(src/'references'/(role+'.png'))
        x,y,u,v=image.getbbox()
        f=(v-y)/340
        center=image.width/2
        tile=image.crop((center-f*50,y+18*f,center+50*f,y+118*f)).resize((300,300),Image.Resampling.LANCZOS)
        board.paste(tile,(300*i,50+300*j),tile)
    if rr:rr.close()
board.save(ROOT/'docs/images/visibility/fisher.png')
