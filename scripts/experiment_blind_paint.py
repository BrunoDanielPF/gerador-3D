
"""A/B for unchanged exported UVs: projection, first hit, and unsupported paint."""
import argparse, hashlib, io, json, struct, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
import trimesh
from app.local_paint import complete_local_paint, recorded_paint_masks
from app.reference_views import ReferenceSetSampler
from app.texturing import rasterize_uv,pose_matrix

PRIOR=np.array([165,107,56])
def read_glb(p):
    b=p.read_bytes()
    magic,version,size=struct.unpack_from('<4sII',b)
    if (magic,version,size)!=(b'glTF',2,len(b)):raise ValueError('Expected GLB 2.0')
    l,k=struct.unpack_from('<I4s',b,12)
    if k!=b'JSON':raise ValueError('Missing JSON chunk')
    doc=json.loads(b[20:20+l]); l2,k2=struct.unpack_from('<I4s',b,20+l)
    if k2!=b'BIN\0' or 28+l+l2!=len(b):raise ValueError('Expected one BIN chunk')
    return doc,b[28+l:]

def texture_only_glb(source,destination,texture):
    doc,buf=read_glb(source)
    if len(doc['materials'])!=1 or len(doc['buffers'])!=1:raise ValueError('Only single-material GLB in this experiment')
    j=doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
    image=doc['images'][doc['textures'][j]['source']]
    tex=io.BytesIO();texture.save(tex,format='PNG')
    png=tex.getvalue()
    offset=len(buf)
    doc['bufferViews'].append(dict(buffer=0,byteOffset=offset,byteLength=len(png)))
    image.update(bufferView=len(doc['bufferViews'])-1,mimeType='image/png')
    buf2=buf+png+b'\0'*(-len(png)%4)
    doc['buffers'][0]['byteLength']=len(buf2)
    d=json.dumps(doc,separators=(',',':')).encode();d+=b' '*(-len(d)%4)
    destination.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(d)+len(buf2))+struct.pack('<I4s',len(d),b'JSON')+d+struct.pack('<I4s',len(buf2),b'BIN\0')+buf2)
    new_doc,new_bin=read_glb(destination)
    old_doc,old_bin=read_glb(source)
    assert new_bin.startswith(old_bin) and all(new_doc[k]==old_doc[k] for k in ('meshes','nodes','accessors','materials'))
    return destination.name

def stats(weights,labels,eligible):
    return {str(k):int((eligible&(labels==k)).sum()) for k in weights}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('job',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--raster',type=int,default=1024)
    a=p.parse_args(); folder=a.output; folder.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter(); source=a.job/'model.glb'
    source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    meta=json.loads((a.job/'metadata.json').read_text(encoding='utf-8'))
    mesh=next(iter(trimesh.load(source,force='scene',process=False).geometry.values()))
    texture=mesh.visual.material.baseColorTexture.convert('RGB')
    diagnostic=Image.open(a.job/'diagnostics/model-conflicts.png').convert('RGB')
    if texture.size!=diagnostic.size:raise ValueError('Expected original-resolution provenance')
    original=np.asarray(texture)[::-1].copy()
    recorded,unobserved,unknown=recorded_paint_masks(np.asarray(diagnostic)[::-1])
    original_prior=(np.max(np.abs(original.astype(np.int16)-PRIOR),axis=2)<=1)&unobserved&~unknown
    resolution=a.raster
    views={r:(Image.open(a.job/meta['reference_images'][r]).convert('RGBA'),c,pose_matrix(c['position'],c['target'],(0,1,0),c['fov'])) for r,c in meta['reference_cameras'].items()}
    positions,normals=rasterize_uv(mesh,mesh.faces,mesh.visual.uv,np.arange(len(mesh.vertices)),resolution,record_faces=True)
    occupied=positions[:,:,3]>.5
    points=positions[occupied,:3]; n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
    ids=np.rint(normals[occupied,3]-1).astype(int)
    rr=np.asarray(diagnostic.resize((resolution,resolution),Image.Resampling.NEAREST))[::-1]
    o,prior,_=recorded_paint_masks(rr)
    low_original=np.asarray(texture.resize((resolution,resolution),Image.Resampling.NEAREST))[::-1]
    eligible=(np.max(np.abs(low_original[occupied].astype(np.int16)-PRIOR),axis=1)<=1)&prior[occupied]
    distance,nearest=distance_transform_edt(~occupied,return_indices=True); gutter=(~occupied)&(distance<=8)
    report=dict(job=a.job.name,source_sha256=source_hash,resolution=resolution,modes={},original_prior_texels=int(original_prior.sum()),
                original_prior_fraction=float(eligible.mean()),original_support_fraction=float(o[occupied].mean()),
                label_order=['unobserved']+list(views),guard='Do not treat estimated paint as observed. Original exported mesh, UV and cameras are preserved.')
    labels={}; colors={}
    def atlas(v,pad=False):
        out=np.zeros((resolution,resolution,3),np.uint8);out[occupied]=(np.clip(v,0,1)*255).astype(np.uint8)
        if pad:out[gutter]=out[nearest[0][gutter],nearest[1][gutter]]
        return Image.fromarray(out[::-1])
    for name,exact in [('raster',False),('rays',True)]:
        sampling=ReferenceSetSampler(mesh,views,precise_visibility=exact)
        col=sampling.sample_surface(points,n);lab=sampling.last_labels.copy(); labels[name]=lab;colors[name]=col
        report['modes'][name]=sampling.last_report
        original_low=low_original[occupied].astype(float)/255
        report['modes'][name]['replay_mae_original']=float(np.abs(col-original_low).mean())
        report['modes'][name]['original_prior_provenance']=stats(range(-1,len(views)),lab,eligible)
        source_color=np.array([[.63,.20,.86],[.20,.66,1],[.22,.76,.52],[.95,.58,.25],[.98,.87,.23],[.4,.6,.7],[.4,.4,.9],[.86,.43,.63],[.84,.66,.44]])
        atlas(source_color[lab+1]).save(folder/f'{name}-sources.png')
        if exact:
            atlas(col,True).save(folder/'rays.png')
            texture_only_glb(source,folder/'rays.glb',atlas(col,True))
    ray_seen=labels['rays']>=0
    # Existing observed colors are eligible as donors only if a ray and original provenance agree that they had a source.
    donor=ray_seen&o[occupied]
    estimates,filled,local=complete_local_paint(mesh,points,n,low_original[occupied].astype(float)/255,donor,ids)
    fill_only=eligible&filled
    local.update(eligible_prior=int(eligible.sum()),filled_prior=int(fill_only.sum()))
    report['small_local']=local
    def apply_mask(mode, neutral=False):
        patch=np.zeros((resolution,resolution),np.uint8);patch[occupied]=fill_only*255
        support=np.asarray(Image.fromarray(patch[::-1]).resize(texture.size,Image.Resampling.NEAREST))[::-1]>0
        values=np.asarray(atlas(estimates).resize(texture.size,Image.Resampling.NEAREST))[::-1]
        out=original.copy()
        replace=original_prior&support
        out[replace]=values[replace]
        if neutral:
            # Diagnostic alternative: color-neutral unknown areas. No palette learned from the answer key.
            out[original_prior&~replace]=[88,88,88]
        assert np.array_equal(out[~original_prior],original[~original_prior])
        img=Image.fromarray(out[::-1]);img.save(folder/f'{mode}.png');texture_only_glb(source,folder/f'{mode}.glb',img)
        return int((np.any(out!=original,axis=2)).sum())
    report['changed_full_resolution']={name:apply_mask(name,neutral) for name,neutral in [('local',False),('neutral',True)]}
    report['seconds']=round(time.perf_counter()-start,2)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
    (folder/'diagnostico.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)
if __name__=='__main__': main()

