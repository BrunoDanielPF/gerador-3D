"""Crop real local pipeline artifacts for the README; do not synthesize outputs."""
import argparse,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh
from app.texturing import SurfaceRenderer,pose_matrix


def comparison_report(job,path,comparison=None):
    report=json.loads(Path(path).read_text(encoding='utf-8'))
    if report.get('job')!=Path(job).name:raise ValueError('Head comparison report belongs to another model.')
    if comparison is not None and Path(comparison).resolve().parent!=Path(path).resolve().parent:raise ValueError('Comparison image and report must belong to the same experiment.')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--head-comparison',type=Path,required=True);p.add_argument('--head-report',type=Path);p.add_argument('--output',type=Path,default=ROOT/'docs/images/pipeline');args=p.parse_args()
    folder=args.job;head_report=comparison_report(folder,args.head_report,args.head_comparison) if args.head_report else None
    out=args.output;out.mkdir(parents=True,exist_ok=True);sources={};font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    def save(image,name,source):
        image.convert('RGB').save(out/name,'WEBP',quality=86,method=6)
        paths=[source] if isinstance(source,Path) else source
        sources[name]=[dict(file=str(f.relative_to(ROOT) if f.is_absolute() else f).replace('\\','/'),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in paths]
    roles=('front','front_left','left','back_left','back','back_right','right','front_right');labels=('Frente','Frente 3/4 esquerda','Lateral esquerda','Traseira 3/4 esquerda','Traseira','Traseira 3/4 direita','Lateral direita','Frente 3/4 direita');sheet=Image.new('RGB',(960,552),'#f5f2ec');draw=ImageDraw.Draw(sheet)
    for i,r in enumerate(roles):
        im=Image.open(folder/'references'/f'{r}.png').convert('RGBA');box=im.getchannel('A').getbbox();im=im.crop(box);im.thumbnail((228,235));x=i%4*240;y=i//4*276;tile=Image.new('RGB',(240,240),'#f5f2ec');tile.paste(im,((240-im.width)//2,(240-im.height)//2),im);sheet.paste(tile,(x,y));draw.text((x+8,y+244),labels[i],font=font,fill='#252b37')
    save(sheet,'01-referencias.webp',[folder/'references'/f'{r}.png' for r in roles])
    analysis=folder/'process/contours-colors.png';im=Image.open(analysis)
    save(im.crop((0,24,1024,280)),'02-bordas.webp',analysis);save(im.crop((0,282,1024,560)),'03-paleta.webp',analysis)
    depth=folder/'process/volume-depth.png';im=Image.open(depth)
    for name,offset in [('04-volume.webp',0),('05-profundidade.webp',256)]:
        canvas=Image.new('RGB',(512,256),'#151923')
        for i in range(2):canvas.paste(im.crop((i*512+offset,30,i*512+offset+256,286)),(i*256,0))
        save(canvas,name,depth)
    masks=folder/'diagnostics/regions/region-masks.png';im=Image.open(masks);save(im.crop((0,0,min(1024,im.width),min(550,im.height))),'06-regioes.webp',masks)
    meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));camera=meta.get('comparison_views',{}).get('back_right',{}).get('camera') or meta['reference_cameras']['front'];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov']);mesh=load_paint_mesh(folder/'model.glb');canvas=Image.new('RGB',(1024,512),'#eee9df')
    for col,clay in enumerate((True,False)):
        renderer=SurfaceRenderer(mesh,clay=clay)
        try:im=Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255))
        finally:renderer.close()
        canvas.paste(im,(col*512,0),im.getchannel('A'))
    save(canvas,'07-pintura.webp',[folder/'model.glb',folder/'metadata.json'])
    im=Image.open(args.head_comparison).crop((0,0,1300,900));comparison_sources=[args.head_comparison]
    if args.head_report:
        comparison_sources.append(args.head_report)
        if not head_report.get('attempts'):
            painter=ImageDraw.Draw(im);painter.rectangle((0,0,1300,32),fill='#151923')
            for col,label in enumerate(('Referência','Mestre cinza','LOD cinza','Pintura atual','Controle mantido')):painter.text((col*260+4,10),label,font=font,fill='white')
    save(im,'08-avaliacao.webp',comparison_sources)
    (out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8');print(json.dumps({f.name:f.stat().st_size for f in out.glob('*.webp')}),flush=True)

if __name__=='__main__':main()
