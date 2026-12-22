"""Independent ray/triangle check of eye visibility, with convex ground truth."""
from audit_eye_shared import (ROOT, CASES, SurfaceRenderer, load_paint_mesh, np,
                              json, sha)
import trimesh
from PIL import Image, ImageDraw
from app.eye_visibility import camera, gap, pixel
from app.texturing import pose_matrix


def raster(m,frame,p,extent):
    x,y=np.rint(pixel(m,p)).astype(int)
    return bool(0<=x<512 and 0<=y<512 and frame[y,x,3]>.5 and
                np.linalg.norm(frame[y,x,:3]-p)<extent*.008)


def control():
    mesh=trimesh.creation.icosphere(subdivisions=2)
    rr=SurfaceRenderer(mesh,clay=True)
    counts=dict(samples=0,visible=0,ray_errors=0,pixel_false_visible=0,pixel_false_hidden=0)
    try:
        for angle in np.arange(8)*np.pi/4:
            eye=3.2*np.array([np.cos(angle),np.sin(angle),.1])
            m=pose_matrix(eye,np.zeros(3))
            np.testing.assert_allclose(camera(m),eye)
            frame=rr.render(m,512,positions=True)
            for p,n in zip(mesh.triangles_center,mesh.face_normals):
                expected=bool(n@(eye-p)>0)
                ray=gap(mesh.triangles,eye,p)<1e-6
                approx=raster(m,frame,p,mesh.extents.max())
                counts['samples']+=1
                counts['visible']+=int(expected)
                counts['ray_errors']+=int(ray!=expected)
                counts['pixel_false_visible']+=int(approx and not expected)
                counts['pixel_false_hidden']+=int(expected and not approx)
    finally:
        rr.close()
    return counts


def main():
    dest=ROOT/'docs/images/eight-input'
    landmarks=json.loads((ROOT/'docs/annotations/head-landmarks-v1.json').read_text())['cases']
    shared=json.loads((dest/'eye-shared.json').read_text())
    results={'control':control(),'cases':{}}
    sheet=Image.new('RGB',(720,40+3*180),'#202331')
    draw=ImageDraw.Draw(sheet)
    draw.text((110,10),'3/4 esq.                        3/4 dir.                Verde = visível      Vermelho = oculto')
    for j,(case,ident) in enumerate(CASES.items()):
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text())
        if any(sha(ROOT/p)!=d for p,d in stage['input_sha256'].items()):
            raise ValueError('Source drift')
        records=results['cases'][case]={}
        if not shared[case]:
            continue
        mesh=load_paint_mesh(ROOT/'data/models'/ident/'model.glb')
        mats={k:np.array(v) for k,v in stage['fixed_matrices'].items()}
        extent=mesh.extents.max()
        views=landmarks[case]['views']
        rr=SurfaceRenderer(mesh,clay=True)
        try:
            front=rr.render(mats['front'],512,positions=True)
            for i,r in enumerate(('front_left','front_right')):
                m=mats[r]
                frame=rr.render(m,512,positions=True)
                img=Image.fromarray(np.clip(rr.render(m,512)*255,0,255).astype('uint8'))
                overlay=ImageDraw.Draw(img)
                for role,obs in shared[case].items():
                    name=next(k for k in views[role]['points'] if k.startswith('eye'))
                    x,y=obs['front']
                    p=front[y,x,:3].astype(float)
                    assert front[y,x,3]>.5
                    depth=float(gap(mesh.triangles,camera(m),p)/extent)
                    visible=depth<1e-4
                    records[r+'/'+name]=dict(ray=visible,pixel=raster(m,frame,p,extent),
                        depth_fraction=depth,annotated=name in views[r]['points'])
                    u,v=pixel(m,p)
                    overlay.ellipse((u-4,v-4,u+4,v+4),fill='#3ee899' if visible else '#ff5050',outline='black')
                cx,cy=np.mean(list(views[r]['points'].values()),axis=0).astype(int)
                tile=img.crop((cx-150,cy-90,cx+150,cy+90))
                sheet.paste(tile,(100+310*i,40+j*180),tile)
            draw.text((5,120+j*180),('Pescador','Gato','Capivara')[j])
        finally:
            rr.close()
    sheet.save(dest/'eye-rays.png')
    (dest/'eye-rays.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)


if __name__=='__main__':
    main()
