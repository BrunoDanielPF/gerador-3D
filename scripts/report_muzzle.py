from study_region_shape import ROOT, RUN, CASES, OUT, json
from PIL import Image,ImageDraw,ImageFont
from measure_region_shape import seams
import sys
parts="--parts" in sys.argv

dest=ROOT/('docs/images/face-parts' if parts else 'docs/images/muzzle')
dest.mkdir(exist_ok=True)
new=RUN.parent/('face-parts-v1' if parts else 'muzzle-v1')
for name in ['capy','cat']:
    previous=RUN/name/'product'
    if parts:
        previous=RUN.parent/'muzzle-v1'/name/('balanced' if name=='capy' else 'product')
    current=new/name/('balanced' if name=='capy' else 'product')
    if not (current/'front_left.png').exists():
        continue
    if name=='cat':
        for directory in [previous,current]:
            print('LOD2',seams(directory/'model-lod2.glb'))
    canvas=Image.new('RGB',(960,960),'#152237')
    draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('arialbd.ttf',26)
    for i,(folder,title) in enumerate([(ROOT/'data/models'/CASES[name]/'references','Referência'),(previous,'Anterior'),(current,'Atual')]):
        draw.text((160+i*320,35),title,font=font,fill='white',anchor='mm')
        for j,role in enumerate(['front','left','right','front_left']):
            im=Image.open(folder/(role+'.png')).convert('RGBA')
            x0,y0,x1,y1=im.getchannel('A').getbbox()
            size=(y1-y0)*.5
            cx=(x0+x1)/2
            if role!='front':
                evidence=json.loads((OUT/name/'observations.json').read_text())['views'][role]
                boxes=[item for item in evidence if item['label']=='a head' and item['box'][1]<180]
                if boxes:
                    a,_,b,_=max(boxes,key=lambda item:item['score'])['box']
                    ref=Image.open(ROOT/'data/models'/CASES[name]/'references'/(role+'.png'))
                    start,_,end,_=ref.getchannel('A').getbbox()
                    cx=x0+((a+b)/2-start)*(x1-x0)/(end-start)
            box=(cx-size/2,y0-2,cx+size/2,y0-2+size*.68)
            tile=im.crop(box).resize((320,218),Image.Resampling.LANCZOS)
            canvas.paste(tile,(320*i,66+j*222),tile)
    canvas.save(dest/(name+'.jpg'),quality=96)
