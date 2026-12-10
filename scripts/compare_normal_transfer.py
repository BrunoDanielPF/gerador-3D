"""Actual high/low/normal-mapped renders with fixed geometry, camera and light."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job',type=Path);parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--lod',choices=(0,1,2),type=int,default=2)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
filename='model.glb' if args.lod==0 else f'model-lod{args.lod}.glb'
def load_surface(path):
    # force='mesh' concatenation drops authored normals in this trimesh version.
    scene=trimesh.load(path,force='scene',process=False)
    if len(scene.geometry)!=1:raise ValueError('Expected a single exported surface.')
    return next(iter(scene.geometry.values()))
high=load_surface(args.job/'model-high.glb')
low=load_surface(args.job/filename)
camera=dict(position=[3,1.7,3],target=[0,1,0],fov=40)
matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
images=[]
for index,(mesh,mapped) in enumerate(((high,False),(low,False),(low,True))):
    renderer=SurfaceRenderer(mesh,clay=True,normal_mapped=mapped)
    try:result=renderer.render(matrix,768)
    finally:renderer.close()
    images.append(result)
    Image.fromarray(np.uint8(np.clip(result,0,1)*255),'RGBA').save(args.output/f'clay-{index}.png')
np.testing.assert_array_equal(images[1][:,:,3],images[2][:,:,3])
shared=(images[0][:,:,3]>.5)&(images[1][:,:,3]>.5)
errors=[float(np.abs(images[i][shared,:3]-images[0][shared,:3]).mean()) for i in (1,2)]
report=dict(job=args.job.name,lod=filename,triangles=len(low.faces),camera=camera,
            silhouette_preserved=True,clay_rgb_mae_without=errors[0],clay_rgb_mae_with=errors[1],
            interpretation='One camera and fixed clay lighting against the reconstructed master, not a score against the reference photo. Normal maps do not restore silhouette.')
(args.output/'comparison.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
canvas=Image.new('RGB',(1080,1200),'#151923');draw=ImageDraw.Draw(canvas)
font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24);small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
draw.text((18,14),f'Relevo preservado · LOD de {len(low.faces):,} triângulos'.replace(',','.'),font=font,fill='white')
labels=['Volume detalhado','LOD sem mapa','Mesmo LOD com mapa']
for row,crop in enumerate((None,(180,80,600,420))):
    for col,array in enumerate(images):
        image=Image.fromarray(np.uint8(np.clip(array,0,1)*255),'RGBA')
        if crop:image=image.crop(crop)
        image.thumbnail((340,490))
        tile=Image.new('RGB',(340,490),'#eee9df');tile.paste(image,((340-image.width)//2,(490-image.height)//2),image.getchannel('A'))
        x=10+col*360;y=105+row*535
        canvas.paste(tile,(x,y))
        if row==0:draw.text((x,67),labels[col],font=small,fill='white')
draw.text((18,1160),'Renderizações reais · a silhueta do LOD permanece igual.',font=small,fill='white')
canvas.save(args.output/'comparison-mobile.jpg',quality=94)
print(json.dumps(report,indent=2))
