"""Supplement frozen lantern trial with first-surface distance and a mobile board."""
from benchmark_lantern import (OUT, ROOT, check, known_cameras, trimesh, np, Image, sha,
    save, SurfaceRenderer, RESERVED, rgba_image)
from PIL import ImageDraw
from scipy.ndimage import binary_erosion


def main():
    check()
    dest=ROOT/'docs/images/lantern'
    target=trimesh.load(OUT/'source.glb',force='mesh',process=False)
    cameras=known_cameras(target)
    results={}
    sheet=Image.new('RGB',(900,1240),'#202331')
    draw=ImageDraw.Draw(sheet)
    positions={}
    for i,(title,path) in enumerate([('Referência','source.glb'),('Direta','direct/model.glb'),
        ('Transferência','transfer/model.glb'),('Mestre','master/model.glb'),
        ('LOD1','transfer/model-lod1.glb'),('LOD2','transfer/model-lod2.glb')]):
        mesh=trimesh.load(OUT/path,force='mesh',process=False)
        rr=SurfaceRenderer(mesh)
        report=results[path]=dict(sha256=sha(OUT/path),views={})
        if i<3:
            draw.text((i*300+110,12),title)
        try:
            for j,r in enumerate(RESERVED):
                m=cameras[r][1]
                p=rr.render(m,512,positions=True)
                if i==0:
                    positions[r]=p
                else:
                    q=positions[r]
                    mask=binary_erosion((q[:,:,3]>.5)&(p[:,:,3]>.5),iterations=2)
                    d=np.linalg.norm(p[mask,:3]-q[mask,:3],axis=1)/target.extents.max()
                    report['views'][r]=dict(pixels=len(d),mean=float(d.mean()),p95=float(np.percentile(d,95)))
                if i<3:
                    tile=rgba_image(rr.render(m,512)).resize((300,300),Image.Resampling.LANCZOS)
                    sheet.paste(tile,(300*i,40+j*300),tile)
        finally:
            rr.close()
    sheet.save(dest/'mobile.png')
    save(dest/'surface.json',results)


if __name__=='__main__':
    main()
