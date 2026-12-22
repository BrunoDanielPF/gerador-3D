"""Render the three actual ZIP levels in the original camera frame."""
from benchmark_kettle import WORK, DEST, Image, np, trimesh, known_cameras, sha, json, rgba_image
from app.mesh import godot_transform
from app.texturing import SurfaceRenderer
from PIL import ImageDraw


def main():
    report=json.loads((DEST/'integrated.json').read_text())
    master=trimesh.load(WORK/'aligned.glb',force='mesh',process=False)
    rot=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0])
    master.apply_transform(rot)
    transform=godot_transform(master,2.)@rot
    cams=known_cameras(trimesh.load(WORK/'source.glb',force='mesh',process=False))
    sheet=Image.new('RGB',(900,940),'#edece6')
    draw=ImageDraw.Draw(sheet)
    for i,name in enumerate(('model.glb','model-lod1.glb','model-lod2.glb')):
        path=WORK/'game-option/unpacked'/name
        assert sha(path)==report['input_sha256'][name]
        mesh=trimesh.load(path,force='mesh',process=False)
        draw.text((80+i*300,14),f'LOD{i}    {len(mesh.faces)} triângulos',fill='#202331')
        rr=SurfaceRenderer(mesh)
        try:
            for j,r in enumerate(('front_left','back_right','front_right')):
                m=cams[r][1]@np.linalg.inv(transform)
                img=rgba_image(rr.render(m,512)).resize((300,300),Image.Resampling.LANCZOS)
                sheet.paste(img,(300*i,40+300*j),img)
        finally:
            rr.close()
    sheet.save(DEST/'export.png')


if __name__=='__main__':
    main()
