"""Render frozen paint, protected estimate and exact edit-region diagnostics."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from app.asset_attributes import load_paint_mesh
from app.texturing import SurfaceRenderer,pose_matrix


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('experiment',type=Path);p.add_argument('--review',type=Path,required=True);args=p.parse_args()
    report=json.loads((args.experiment/'report.json').read_text(encoding='utf-8'));meta=json.loads((args.review/'metadata.json').read_text(encoding='utf-8'))
    if meta.get('geometry_reused_from')!=report['source']:raise ValueError('Review cameras do not match the frozen geometry.')
    source=ROOT/'data/models'/report['source'];roles=('back_left','back_right');images={r:[Image.open(source/'references'/f'{r}.png').convert('RGBA')] for r in roles}
    for path in (source/'model.glb',args.experiment/'candidate.glb',args.experiment/'edit-regions.glb'):
        renderer=SurfaceRenderer(load_paint_mesh(path))
        try:
            for role in roles:
                camera=meta['comparison_views'][role]['camera'];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
                images[role].append(Image.fromarray(np.uint8(np.clip(renderer.render(matrix,512),0,1)*255)))
        finally:renderer.close()
    canvas=Image.new('RGB',(1280,1110),'#151923');draw=ImageDraw.Draw(canvas);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    for col,label in enumerate(('Referência','Controle congelado','Composição protegida','Verde: observado · roxo: editado')):draw.text((col*320+5,10),label,font=font,fill='white')
    for row,role in enumerate(roles):
        for col,im in enumerate(images[role]):
            tile=im.resize((310,310));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(col*320+5,55+row*330))
    # Magnify only the actual edited area, using the same rectangle for all columns.
    diagnostic=np.asarray(images['back_right'][3]);rgb=diagnostic[:,:,:3].astype(float)
    edited=(rgb[:,:,2]>rgb[:,:,0]*1.1)&(rgb[:,:,0]>rgb[:,:,1]*1.8)&(rgb[:,:,2]>60)
    yy,xx=np.nonzero(edited)
    if len(xx):
        center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(100,max(np.ptp(xx),np.ptp(yy))+30)
        crop=tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int))
        draw.text((5,715),'Ampliação da área estimada; vermelho identifica regiões protegidas.',font=font,fill='white')
        for col,im in enumerate(images['back_right']):
            tile=im.crop(crop).resize((310,310));bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(col*320+5,755))
    canvas.save(args.experiment/'protected-comparison.jpg',quality=95)


if __name__=='__main__':main()
