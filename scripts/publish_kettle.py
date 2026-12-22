"""Check the recorded kettle assets and publish a compact board."""
from benchmark_kettle import WORK, DEST, RESERVED, trial, Image, np, json, trimesh, known_cameras, sha, save, rgba_image
from app.texturing import SurfaceRenderer
from PIL import ImageDraw
import shutil


def main():
    trial.OUT=WORK
    protocol=trial.check()
    shape=json.loads((WORK/'shape.json').read_text())
    stats=json.loads((DEST/'levels.json').read_text())
    godot=json.loads((DEST/'godot.json').read_text())
    assert all(sha(WORK/k)==v for k,v in godot['input_sha256'].items())
    assert len(godot['input_sha256'])==13 and godot['passed']
    assert shape['aligned']==sha(WORK/'aligned.glb')
    assert all(sha(WORK/(r+'.png'))==h for r,h in shape['references'].items())
    for i,count in enumerate(protocol['levels']):
        row=stats['levels'][str(i)]
        name='model.glb' if not i else f'model-lod{i}.glb'
        for key,asset in row['assets'].items():
            assert sha(WORK/key/name)==asset['sha256']
        a,b=np.array([[x['rgb'] for x in v] for v in row['refs'].values()]).T
        print(count,row['gate'],row['summary']['rgb']['gain_percent'],
              100*(1-b.mean()/a.mean()),row['assets']['preserve']['topology'])
    sheet=Image.new('RGB',(900,1240),'#202331')
    draw=ImageDraw.Draw(sheet)
    target=trimesh.load(WORK/'source.glb',force='mesh',process=False)
    cams=known_cameras(target)
    for i,(title,filename) in enumerate([('Referência','source.glb'),('Mestre sem pintura','aligned.glb'),('LOD2 candidato','preserve/model-lod2.glb')]):
        draw.text((80+300*i,14),title)
        mesh=trimesh.load(WORK/filename,force='mesh',process=False)
        rr=SurfaceRenderer(mesh,clay=i==1)
        try:
            for j,r in enumerate(RESERVED):
                img=rgba_image(rr.render(cams[r][1],512)).resize((300,300),Image.Resampling.LANCZOS)
                sheet.paste(img,(300*i,40+300*j),img)
        finally:
            rr.close()
    sheet.save(DEST/'mobile.png')
    for filename in ('shape.json','paint.json','sheet.png'):
        shutil.copyfile(WORK/filename,DEST/filename)
    shutil.copyfile(WORK/'comparison.jpg',DEST/'paint.jpg')


if __name__=='__main__':
    main()
