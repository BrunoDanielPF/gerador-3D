from study_articulation import OUT,ROOT,CASES
from PIL import Image,ImageDraw,ImageFont
import json
items=json.loads((OUT/'fisher/observations.json').read_text())['views']
canvas=Image.new('RGB',(1024,596),'#111827')
draw=ImageDraw.Draw(canvas)
try:
    font=ImageFont.truetype('arial.ttf',21)
except OSError:
    font=ImageFont.truetype('DejaVuSans.ttf',21)
for col,(role,labels,color) in enumerate([
        ('front',{'arm','leg','hand'},'#117a9e'),
        ('front_right',{'fishing rod','bag'},'#ba4714'),
        ('left',{'nose','mouth'},'#8138d1')]):
    image=Image.open(ROOT/'data/models'/CASES['fisher']/'references'/f'{role}.png').convert('RGBA')
    tile=Image.new('RGB',(512,512),'#f8f8f4')
    tile.paste(image,mask=image.getchannel('A'))
    marker=ImageDraw.Draw(tile)
    for label in labels:
        options=sorted((d for d in items[role] if d['label']==label),key=lambda d:-d['score'])
        if options:
            marker.rectangle(options[0]['box'],outline=color,width=2)
    crop=[(128,30,384,480),(128,30,384,480),(154,85,340,236)][col]
    target=tile.crop(crop)
    target.thumbnail((320,490))
    if col==2:
        target=target.resize((392,318),Image.Resampling.LANCZOS)
    x=[162,462,812][col]
    canvas.paste(target,(x-target.width//2,286-target.height//2))
    draw.text((x,552),['Braço, mão e perna','Vara e bolsa','Nariz e boca'][col],font=font,fill='white',anchor='mm')
canvas.save(ROOT/'docs/images/articulation/features.png')
