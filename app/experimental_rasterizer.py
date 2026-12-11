"""Inference-only GL adapter for the Hunyuan paint raster contract.

Not the native CUDA renderer: clipping/edge/depth tie rules may differ. Keep
experimental; no gradients or depth-prior support. Constructor import shim
is temporary and restored immediately; do not use concurrently in one process.
"""
import numpy as np
import moderngl


class PaintRasterizer:
    def rasterize(self,pos,tri,resolution,clamp_depth=None,use_depth_prior=0):
        import torch
        if use_depth_prior:raise ValueError('Depth-prior rasterization is unsupported.')
        if pos.ndim!=3 or pos.shape[0]!=1 or pos.shape[-1]!=4:
            raise ValueError('Expected one batch of clip-space vertices.')
        height,width=map(int,resolution)
        if min(height,width)<2 or max(height,width)>4096:raise ValueError('Invalid raster size.')
        vertices=pos[0].detach().float().cpu().numpy()
        faces=tri.detach().cpu().numpy().astype(np.int64)
        if faces.ndim!=2 or faces.shape[1]!=3 or len(faces)==0:raise ValueError('Expected triangles.')
        if faces.min()<0 or faces.max()>=len(vertices) or not np.isfinite(vertices).all():raise ValueError('Invalid geometry.')
        corners=vertices[faces].reshape(-1,4).copy()
        # Native kernel samples (ndc*.5+.5)*(size-1)+.5; GL uses size.
        corners[:,0]*=(width-1)/width;corners[:,1]*=(height-1)/height
        data=np.column_stack((corners,np.tile(np.eye(3,dtype='f4'),(len(faces),1)),np.repeat(np.arange(1,len(faces)+1),3))).astype('f4')
        ctx=moderngl.create_standalone_context();resources=[]
        try:
            program=ctx.program(vertex_shader='''#version 330
                in vec4 clip;in vec3 bary;in float face;
                out vec3 weights;flat out float face_id;
                void main(){gl_Position=clip;weights=bary;face_id=face;}
            ''',fragment_shader='''#version 330
                in vec3 weights;flat in float face_id;out vec4 pixel;
                void main(){pixel=vec4(weights,face_id);}
            ''');resources.append(program)
            buffer=ctx.buffer(data.tobytes());resources.append(buffer)
            vao=ctx.vertex_array(program,[(buffer,'4f 3f 1f','clip','bary','face')]);resources.append(vao)
            color=ctx.texture((width,height),4,dtype='f4');resources.append(color)
            depth=ctx.depth_renderbuffer((width,height));resources.append(depth)
            framebuffer=ctx.framebuffer([color],depth);resources.append(framebuffer)
            framebuffer.use();framebuffer.clear(0,0,0,0,depth=1)
            ctx.enable(moderngl.DEPTH_TEST);ctx.disable(moderngl.CULL_FACE)
            vao.render(moderngl.TRIANGLES)
            # Native row zero is negative NDC Y: preserve GL bottom-up rows.
            pixels=np.frombuffer(framebuffer.read(components=4,dtype='f4'),dtype='f4').reshape(height,width,4).copy()
        finally:
            for resource in reversed(resources):resource.release()
            ctx.release()
        ids=torch.from_numpy(pixels[:,:,3].astype('i4')).to(pos.device)
        # Recompute weights from original vertices to avoid GL subpixel vertex
        # quantization leaking into normal/position control maps.
        points=pos[0,tri.long()[(ids.long()-1).clamp_min(0)]].float()
        screen=(points[...,:2]/points[...,3:]*.5+.5)*torch.tensor([width-1,height-1],device=pos.device)+.5
        yy,xx=torch.meshgrid(torch.arange(height,device=pos.device),torch.arange(width,device=pos.device),indexing='ij')
        p=torch.stack((xx+.5,yy+.5),-1)
        a,b,c=screen.unbind(-2)
        denominator=(b[...,1]-c[...,1])*(a[...,0]-c[...,0])+(c[...,0]-b[...,0])*(a[...,1]-c[...,1])
        denominator=torch.where(denominator.abs()>1e-12,denominator,torch.ones_like(denominator))
        w0=((b[...,1]-c[...,1])*(p[...,0]-c[...,0])+(c[...,0]-b[...,0])*(p[...,1]-c[...,1]))/denominator
        w1=((c[...,1]-a[...,1])*(p[...,0]-c[...,0])+(a[...,0]-c[...,0])*(p[...,1]-c[...,1]))/denominator
        weights=torch.stack((w0,w1,1-w0-w1),-1)/points[...,3]
        weights=weights/weights.sum(-1,keepdim=True).clamp_min(1e-12)
        weights=torch.where((ids>0).unsqueeze(-1),weights,torch.zeros_like(weights))
        return ids,weights

    def interpolate(self,col,findices,barycentric,tri):
        indices=(findices.long()-1).clamp_min(0)
        values=col[0,tri.long()[indices]]
        return (values*barycentric.unsqueeze(-1)).sum(-2).unsqueeze(0)


def make_paint_renderer(**kwargs):
    """Initialize upstream settings using an explicitly temporary import shim."""
    import sys
    from unittest.mock import patch
    from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
    adapter=PaintRasterizer()
    with patch.dict(sys.modules,{'custom_rasterizer':adapter}):
        renderer=MeshRender(**kwargs)
    return renderer
