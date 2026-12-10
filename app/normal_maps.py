"""Bounded high-to-low tangent normal transfer; no inferred or painted relief."""
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import distance_transform_edt


def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)


def repair_uv_triangles(mesh,vmapping,indices,uvs,resolution):
    """Give collapsed UV faces separate tiny patches in verified empty atlas space."""
    triangles=np.asarray(uvs)[indices]
    delta=triangles[:,1:]-triangles[:,:1]
    bad=np.flatnonzero(np.abs(delta[:,0,0]*delta[:,1,1]-delta[:,0,1]*delta[:,1,0])<1e-12)
    if not len(bad):return vmapping,indices,uvs,0
    from .texturing import rasterize_uv
    positions,_=rasterize_uv(mesh,indices,uvs,vmapping,resolution)
    distance=distance_transform_edt(positions[:,:,3]<.5)
    yy,xx=np.indices(distance.shape)
    slots=np.argwhere((distance>4)&(xx%8==4)&(yy%8==4))
    if len(slots)<len(bad):raise ValueError('No empty atlas space to repair collapsed UV triangles.')
    indices=indices.copy();extra_vertices=[];extra_uv=[];offset=len(vmapping)
    for face,(y,x) in zip(bad,slots):
        extra_vertices.extend(np.asarray(vmapping)[indices[face]])
        extra_uv.extend(np.array([[x-1+.5,y-1+.5],[x+1+.5,y-1+.5],[x-1+.5,y+1+.5]])/resolution)
        indices[face]=np.arange(offset,offset+3);offset+=3
    return np.r_[vmapping,extra_vertices].astype(np.uint32),indices,np.vstack([uvs,extra_uv]),len(bad)


def tangent_mesh(mesh):
    """Explicit per-corner frames avoid implicit engine tangent averaging."""
    if mesh.visual.kind!='texture':
        raise ValueError('Normal transfer requires a UV mesh.')
    vertices=mesh.vertices[mesh.faces].reshape(-1,3)
    normals=unit(mesh.vertex_normals[mesh.faces].reshape(-1,3))
    uv=np.asarray(mesh.visual.uv)[mesh.faces].reshape(-1,2)
    # trimesh flips V when exporting glTF. Frames must use those exported UVs.
    gltf_uv=uv.reshape(-1,3,2).copy();gltf_uv[:,:,1]=1-gltf_uv[:,:,1]
    delta_uv=gltf_uv[:,1:]-gltf_uv[:,:1]
    delta=vertices.reshape(-1,3,3)[:,1:]-vertices.reshape(-1,3,3)[:,:1]
    determinant=delta_uv[:,0,0]*delta_uv[:,1,1]-delta_uv[:,0,1]*delta_uv[:,1,0]
    if np.any(np.abs(determinant)<1e-12):
        raise ValueError('Degenerate UV triangles cannot carry reliable tangent normals.')
    t=(delta[:,0]*delta_uv[:,1,1,None]-delta[:,1]*delta_uv[:,0,1,None])/determinant[:,None]
    b=(delta[:,1]*delta_uv[:,0,0,None]-delta[:,0]*delta_uv[:,1,0,None])/determinant[:,None]
    raw_t=np.repeat(t,3,axis=0);b=np.repeat(b,3,axis=0)
    t=unit(raw_t-normals*np.sum(raw_t*normals,axis=1,keepdims=True))
    sign=np.where(np.sum(np.cross(normals,t)*b,axis=1)<0,-1.,1.)
    repair=(np.ptp(sign.reshape(-1,3),axis=1)>0)|np.any(np.linalg.norm(t.reshape(-1,3,3),axis=2)<.5,axis=1)
    if np.any(repair):
        # UV seams and narrow decimated faces can inherit smooth normals that
        # cross their own tangent plane. Use geometric normals only there.
        normals.reshape(-1,3,3)[repair]=mesh.face_normals[repair,None,:]
        t=unit(raw_t-normals*np.sum(raw_t*normals,axis=1,keepdims=True))
        sign=np.where(np.sum(np.cross(normals,t)*b,axis=1)<0,-1.,1.)
        if np.any(np.ptp(sign.reshape(-1,3),axis=1)>0) or not np.isfinite(t).all():
            raise ValueError('Invalid geometry cannot carry a consistent tangent frame.')
    result=trimesh.Trimesh(vertices=vertices,faces=np.arange(len(vertices)).reshape(-1,3),vertex_normals=normals,process=False)
    result.visual=trimesh.visual.TextureVisuals(uv=uv,material=mesh.visual.material.copy())
    result.vertex_attributes['_TANGENT']=np.column_stack([t,sign]).astype('f4')
    result.metadata['normal_frame_repaired_faces']=int(repair.sum())
    for name,values in mesh.vertex_attributes.items():
        if name!='_TANGENT':result.vertex_attributes[name]=np.asarray(values)[mesh.faces].reshape((-1,)+np.asarray(values).shape[1:])
    return result


class DetailNormalSampler:
    def __init__(self,high,max_distance):
        from trimesh.ray.ray_pyembree import RayMeshIntersector
        if max_distance<=0:raise ValueError('Positive projection distance required.')
        self.high=high;self.rays=RayMeshIntersector(high);self.distance=float(max_distance)

    def sample(self,points,normals):
        normals=unit(normals);answer=normals.copy();accepted=np.zeros(len(points),bool)
        nearest=np.full(len(points),np.inf)
        for sign in (1.,-1.):
            hits,rays,faces=self.rays.intersects_location(points+normals*(sign*self.distance),-sign*normals,multiple_hits=False)
            if not len(hits):continue
            distance=np.linalg.norm(hits-points[rays],axis=1)
            bary=trimesh.triangles.points_to_barycentric(self.high.triangles[faces],hits)
            detail=unit(np.sum(self.high.vertex_normals[self.high.faces[faces]]*bary[:,:,None],axis=1))
            valid=(distance<=self.distance)&(distance<nearest[rays])&(np.sum(detail*normals[rays],axis=1)>.35)
            selected=rays[valid];nearest[selected]=distance[valid];answer[selected]=detail[valid];accepted[selected]=True
        return answer,accepted


def raster_frames(mesh,resolution):
    import moderngl
    ctx=moderngl.create_standalone_context();resources=[]
    try:
        program=ctx.program(vertex_shader='''#version 330
            in vec2 uv;in vec3 position;in vec3 normal;in vec4 tangent;in float part;
            out vec3 p;out vec3 n;out vec4 t;out float id;
            void main(){gl_Position=vec4(uv*2-1,0,1);p=position;n=normal;t=tangent;id=part;}
        ''',fragment_shader='''#version 330
            in vec3 p;in vec3 n;in vec4 t;in float id;
            layout(location=0)out vec4 positions;layout(location=1)out vec4 normals;layout(location=2)out vec4 tangents;
            void main(){positions=vec4(p,id+1);normals=vec4(normalize(n),1);tangents=t;}
        ''');resources.append(program)
        ids=np.asarray(mesh.vertex_attributes.get('_PART_ID',np.zeros(len(mesh.vertices)))).reshape(-1)
        data=np.column_stack([mesh.visual.uv,mesh.vertices,mesh.vertex_normals,mesh.vertex_attributes['_TANGENT'],ids]).astype('f4')
        buffer=ctx.buffer(data.tobytes());resources.append(buffer)
        vao=ctx.vertex_array(program,[(buffer,'2f 3f 3f 4f 1f','uv','position','normal','tangent','part')]);resources.append(vao)
        textures=[ctx.texture((resolution,resolution),4,dtype='f4') for _ in range(3)];resources.extend(textures)
        frame=ctx.framebuffer(textures);resources.append(frame);frame.use();frame.clear();vao.render()
        return [np.frombuffer(texture.read(),dtype='f4').reshape(resolution,resolution,4).copy() for texture in textures]
    finally:
        for resource in reversed(resources):resource.release()
        ctx.release()


def bake_normal_map(high,low,resolution=512,max_distance_fraction=.02,sampler=None):
    mesh=tangent_mesh(low)
    positions,normals,tangents=raster_frames(mesh,resolution)
    occupied=positions[:,:,3]>.5
    # Replaced wheels have positive IDs: the neural master is not their source.
    eligible=occupied&(positions[:,:,3]<1.5)
    pixels=np.zeros((resolution,resolution,3),float);pixels[:,:,2]=1
    sampler=sampler or DetailNormalSampler(high,float(high.extents.max())*max_distance_fraction)
    flat_indices=np.flatnonzero(eligible);accepted_count=0
    for start in range(0,len(flat_indices),32768):
        indices=flat_indices[start:start+32768]
        p=positions.reshape(-1,4)[indices,:3];n=unit(normals.reshape(-1,4)[indices,:3])
        tangent=tangents.reshape(-1,4)[indices];t=unit(tangent[:,:3]-n*np.sum(tangent[:,:3]*n,axis=1,keepdims=True))
        b=np.cross(n,t)*tangent[:,3,None]
        detail,accepted=sampler.sample(p,n)
        mapped=unit(np.column_stack([np.sum(detail*t,axis=1),np.sum(detail*b,axis=1),np.sum(detail*n,axis=1)]))
        mapped[~accepted]=[0,0,1]
        pixels.reshape(-1,3)[indices]=mapped;accepted_count+=int(accepted.sum())
    distance,nearest=distance_transform_edt(~occupied,return_indices=True)
    gutter=(~occupied)&(distance<=8);pixels[gutter]=pixels[nearest[0][gutter],nearest[1][gutter]]
    image=Image.fromarray(np.uint8(np.clip((pixels[::-1]+1)*127.5,0,255).round()))
    return mesh,image,dict(source='bounded rays to original dense geometry',resolution=resolution,
                           eligible_texels=len(flat_indices),matched_texels=accepted_count,
                           frame_repaired_faces=mesh.metadata['normal_frame_repaired_faces'],
                           matched_fraction=accepted_count/max(1,len(flat_indices)),
                           excluded_part_texels=int((occupied&~eligible).sum()),
                           max_distance_fraction=max_distance_fraction,unmatched='neutral tangent normal',
                           tangents='explicit per-corner, using exported glTF UV orientation')


def export_normal_glb(mesh,path):
    def promote(tree):
        for item in tree['meshes']:
            for primitive in item['primitives']:
                attributes=primitive['attributes']
                if '_TANGENT' in attributes:attributes['TANGENT']=attributes.pop('_TANGENT')
    path.write_bytes(trimesh.exchange.gltf.export_glb(mesh,include_normals=True,tree_postprocessor=promote))
