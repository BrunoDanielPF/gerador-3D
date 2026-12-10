"""Portable OpenGL replacement for the paint model's normal/position rasterizer."""
import importlib.util
from pathlib import Path
import moderngl
import numpy as np
from PIL import Image
import trimesh

ROOT=Path(__file__).resolve().parent.parent


def prepare_paint_mesh(mesh_y_up):
    mesh=mesh_y_up.copy()
    vertices=mesh.vertices.copy()
    # Same coordinate conversion used by official MeshRender.set_mesh.
    vertices[:,[0,1]]*=-1
    vertices[:,[1,2]]=vertices[:,[2,1]]
    center=(vertices.max(axis=0)+vertices.min(axis=0))/2
    scale=1.15/(2*np.linalg.norm(vertices-center,axis=1).max())
    mesh.vertices=(vertices-center)*scale
    return mesh,{'center':center.tolist(),'scale':float(scale),'scale_factor':1.15}


def orthographic_camera(elevation,azimuth):
    path=ROOT/'vendor/Hunyuan3D-2/hy3dgen/texgen/differentiable_renderer/camera_utils.py'
    spec=importlib.util.spec_from_file_location('local_paint_camera_utils',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    view=module.get_mv_matrix(elevation,azimuth,1.45)
    projection=module.get_orthographic_projection_matrix(-.6,.6,-.6,.6,.1,100)
    return projection@view,np.linalg.inv(view)[:3,3]


def render_controls(mesh,resolution=512,include_poles=False):
    context=moderngl.create_standalone_context()
    program=context.program(vertex_shader='''#version 330
        uniform mat4 mvp;in vec3 position;in vec3 normal;
        out vec3 surface_position;out vec3 surface_normal;
        void main(){gl_Position=mvp*vec4(position,1);surface_position=position;surface_normal=normal;}
    ''',fragment_shader='''#version 330
        in vec3 surface_position;in vec3 surface_normal;
        layout(location=0)out vec4 normal_map;layout(location=1)out vec4 position_map;
        void main(){normal_map=vec4((surface_normal+1)*0.5,1);position_map=vec4(0.5-surface_position/1.15,1);}
    ''')
    buffer=context.buffer(np.column_stack([mesh.vertices,mesh.vertex_normals]).astype('f4').tobytes())
    indices=context.buffer(np.asarray(mesh.faces,dtype='i4').tobytes())
    vao=context.vertex_array(program,[(buffer,'3f 3f','position','normal')],indices)
    textures=[context.texture((resolution,resolution),4,dtype='f4') for _ in range(2)]
    depth=context.depth_renderbuffer((resolution,resolution));frame=context.framebuffer(textures,depth)
    views=[]
    try:
        cameras=[(0,a) for a in (0,90,180,270)]+([(90,0),(-90,180)] if include_poles else [])
        for elevation,azimuth in cameras:
            matrix,eye=orthographic_camera(elevation,azimuth)
            frame.use();frame.clear(1,1,1,0,depth=1);context.enable(moderngl.DEPTH_TEST)
            program['mvp'].write(np.asarray(matrix.T,dtype='f4').tobytes());vao.render()
            # Official paint rasterization uses framebuffer row order as image
            # order. Its reflected coordinate conversion already inverts vertical.
            arrays=[np.frombuffer(t.read(),dtype='f4').reshape(resolution,resolution,4).copy() for t in textures]
            images=[Image.fromarray(np.uint8(np.clip(a[:,:,:3],0,1)*255)) for a in arrays]
            camera_id=((azimuth//30+9)%12)//(3 if abs(elevation)==90 else 1)+{0:12,90:40,-90:36}[elevation]
            tag=str(azimuth) if elevation==0 else f'{azimuth}-e{elevation}'
            views.append({'azimuth':azimuth,'elevation':elevation,'tag':tag,'camera_id':camera_id,
                          'matrix':matrix.tolist(),'eye':eye.tolist(),'normal':images[0],'position':images[1],
                          'mask':arrays[0][:,:,3]>.5})
    finally:
        frame.release();depth.release()
        for resource in [*textures,vao,indices,buffer,program]:resource.release()
        context.release()
    return views
