"""Compare textured renders to the nearest triangle sampled on the CPU."""
from study_region_shape import RUN,ROOT,CASES,trimesh,json
from compare_painted_levels import known_cameras,SurfaceRenderer,rgba_image
from scipy.ndimage import map_coordinates
from PIL import Image,ImageDraw,ImageFont
import numpy as np

OUT=RUN.parent/'visibility-v1'
DEST=ROOT/'docs/images/visibility'


def sample(mesh,matrix,pixels,size):
    xyz=np.c_[mesh.vertices,np.ones(len(mesh.vertices))]@matrix.T
    ndc=xyz[:,:3]/xyz[:,3:]
    screen=(ndc[:,:2]*[1,-1]+1)*size/2
    tri=screen[mesh.faces]
    lo,hi=tri.min(1),tri.max(1)
    texture=np.asarray(mesh.visual.material.baseColorTexture.convert('RGB'))[::-1]/255.
    results=[]
    for y,x in pixels:
        q=np.array([x+.5,y+.5])
        ids=np.flatnonzero((lo[:,0]<=q[0])&(hi[:,0]>=q[0])&(lo[:,1]<=q[1])&(hi[:,1]>=q[1]))
        if not len(ids):
            continue
        a,b,c=tri[ids].transpose(1,0,2)
        cross=lambda u,v:u[:,0]*v[:,1]-u[:,1]*v[:,0]
        area=cross(b-a,c-a)
        valid=abs(area)>1e-7
        area[~valid]=1
        w=np.column_stack([cross(b-q,c-q),cross(c-q,a-q),cross(a-q,b-q)])/area[:,None]
        valid&=w.min(axis=1)>1e-5
        if not valid.any():
            continue
        faces=mesh.faces[ids]
        z=(w*ndc[faces,2]).sum(1)
        idx=np.argmin(np.where(valid,z,np.inf))
        weights=w[idx]/xyz[faces[idx],3]
        uv=(weights/weights.sum())@mesh.visual.uv[faces[idx]]
        coords=(uv[::-1]*texture.shape[:2]-.5)[:,None]
        color=[map_coordinates(ch,coords,order=1,mode='wrap')[0] for ch in texture.transpose(2,0,1)]
        results.append((y,x,color))
    return results


def compare(folder,name):
    mesh=trimesh.load(folder/'model.glb',force='mesh',process=False)
    raw=trimesh.load(folder/'model-high.glb',force='mesh',process=False)
    rr=SurfaceRenderer(mesh)
    assert rr.depth_prepass
    errors=[]
    changed=0
    silhouettes=0
    try:
        for role,(_,cam) in known_cameras(raw).items():
            size=1024 if role=='front' else 512
            frames=[]
            for enabled in (False,True):
                rr.depth_prepass=enabled
                frames.append(rr.render(cam,size))
            old,new=frames
            silhouettes+=int(((old[:,:,3]>.5)!=(new[:,:,3]>.5)).sum())
            pixels=np.argwhere((np.max(abs(old[:,:,:3]-new[:,:,:3]),axis=2)>.1)&(old[:,:,3]>.5)&(new[:,:,3]>.5))
            changed+=len(pixels)
            for y,x,color in sample(mesh,cam,pixels,size):
                errors.append([float(np.mean(abs(img[y,x,:3]-color))*255) for img in frames])
            if role=='front' and name=='capy':
                board=Image.new('RGB',(920,340),'#152237')
                draw=ImageDraw.Draw(board)
                for i,label in enumerate(['Anterior','Atual']):
                    draw.text((230+i*460,26),label,fill='white',anchor='mm',font=ImageFont.truetype('arialbd.ttf',24))
                    tile=rgba_image(frames[i]).crop((417,276,607,396)).resize((456,288),Image.Resampling.NEAREST)
                    board.paste(tile,(2+460*i,50),tile)
                board.save(DEST/'capy.png')
    finally:
        rr.close()
    e=np.array(errors).reshape(-1,2)
    return dict(changed=changed,checked=len(e),silhouette=silhouettes,
                improved=int((e[:,0]>e[:,1]+1).sum()),worse=int((e[:,1]>e[:,0]+1).sum()),
                mae=e.mean(0).tolist() if len(e) else [])


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    DEST.mkdir(exist_ok=True,parents=True)
    results={}
    for name in ['capy','cat','fisher','chest']:
        folder=RUN.parent/'face-parts-v1'/name/('balanced' if name=='capy' else 'product')
        if name in ('fisher','chest'):
            folder=RUN.parent/'paint-detail-v1/production'/name/'single-v2'
        results[name]=compare(folder,name)
        print(name,results[name],flush=True)
    (OUT/'report.json').write_text(json.dumps(results,indent=2))
