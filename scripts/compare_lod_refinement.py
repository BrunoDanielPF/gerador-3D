"""Compare two real LOD exports and their shared master without refitting cameras."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer,pose_matrix

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('control',type=Path);parser.add_argument('candidate',type=Path);parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
def load(path):return next(iter(trimesh.load(path,force='scene',process=False).geometry.values()))
models=[load(args.control/'model-high.glb'),load(args.control/'model-lod2.glb'),load(args.candidate/'model-lod2.glb')]
target=models[0].bounds.mean(axis=0);eye=target+np.array([3,.7,3]);matrix=pose_matrix(eye,target,(0,1,0),40)
images=[]
for i,mesh in enumerate(models):
    mapped=mesh.visual.kind=='texture' and getattr(mesh.visual.material,'normalTexture',None) is not None
    renderer=SurfaceRenderer(mesh,clay=True,normal_mapped=mapped)
    try:images.append(renderer.render(matrix,768))
    finally:renderer.close()
    Image.fromarray(np.uint8(np.clip(images[-1],0,1)*255),'RGBA').save(args.output/f'render-{i}.png')
canvas=Image.new('RGB',(1080,1220),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
draw.text((12,12),'Acessórios finos · renderizações reais na mesma câmera',font=font,fill='white')
labels=['Mestre detalhado',f'Anterior · {len(models[1].faces)} tris',f'Proteção · {len(models[2].faces)} tris']
for col,(image,label) in enumerate(zip(images,labels)):
    draw.text((col*360+10,55),label,font=font,fill='white')
    for row,crop in enumerate((None,(170,140,460,600))):
        im=Image.fromarray(np.uint8(np.clip(image,0,1)*255),'RGBA')
        if crop:im=im.crop(crop)
        im.thumbnail((345,530));tile=Image.new('RGB',(345,530),'#eee9df');tile.paste(im,((345-im.width)//2,(530-im.height)//2),im.getchannel('A'));canvas.paste(tile,(col*360+5,95+row*545))
canvas.save(args.output/'comparison-mobile.jpg',quality=94)
(args.output/'comparison.json').write_text(json.dumps(dict(control=args.control.name,candidate=args.candidate.name,triangles=[len(m.faces) for m in models],camera=dict(position=eye.tolist(),target=target.tolist()),limitations='Both LODs may contain normal maps. Shape preservation is assessed separately by the reducer ablation.'),indent=2),encoding='utf-8')
