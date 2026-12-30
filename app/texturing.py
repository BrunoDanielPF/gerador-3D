"""UV baking with visibility-aware reference projection and camera fitting."""
import math

import moderngl
import numpy as np
import trimesh
import xatlas
from PIL import Image
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.optimize import minimize


def pose_matrix(eye,target,up_axis=(0,0,1),fov=40):
    eye=np.asarray(eye);target=np.asarray(target)
    forward=(target-eye)/np.linalg.norm(target-eye)
    right=np.cross(forward,up_axis);right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    view=np.eye(4);view[:3,:3]=np.stack([right,up,-forward]);view[:3,3]=-view[:3,:3]@eye
    f=1/math.tan(math.radians(fov)/2)
    projection=np.zeros((4,4));projection[0,0]=projection[1,1]=f
    projection[2,2]=-(20+.01)/(20-.01);projection[2,3]=-2*20*.01/(20-.01);projection[3,2]=-1
    return projection@view


def camera_matrices(parameters, center, fov=40):
    azimuth,elevation,distance,horizontal,vertical=parameters
    azimuth,elevation=np.radians([azimuth,elevation])
    radial=np.array([math.cos(elevation)*math.cos(azimuth),math.cos(elevation)*math.sin(azimuth),math.sin(elevation)])
    right=np.array([-math.sin(azimuth),math.cos(azimuth),0.0])
    target=np.asarray(center)+right*horizontal+np.array([0,0,vertical])
    eye=target+radial*distance
    return pose_matrix(eye,target,fov=fov),eye,target


class SurfaceRenderer:
    def __init__(self,mesh,clay=False,normal_pass=False,normal_mapped=False,uv_pass=False):
        self.ctx=moderngl.create_standalone_context()
        self.texture=None
        self.depth_prepass=False
        if normal_mapped:
            from .normal_maps import tangent_mesh
            mesh=tangent_mesh(mesh)
            self.setup_normal_clay(mesh)
            layout='3f 3f 2f 4f';attributes=('position','normal','uv','tangent')
        elif normal_pass:
            self.setup_normals(mesh)
            layout='3f 3f';attributes=('position','normal')
        elif clay:
            self.setup_clay(mesh)
            layout='3f 3f';attributes=('position','normal')
        elif mesh.visual.kind=='texture':
            # Resolve depth before shading. Overlapping triangles can leave
            # stale color in one attachment even when depth is correct.
            if not getattr(mesh.visual.material,'doubleSided',False):
                vertices,weld=np.unique(mesh.vertices,axis=0,return_inverse=True)
                welded=trimesh.Trimesh(vertices,weld.reshape(-1)[mesh.faces],process=False)
                self.depth_prepass=bool(welded.is_volume)
            self.program=self.ctx.program(vertex_shader='''#version 330
                uniform mat4 mvp;in vec3 position;in vec2 uv;
                out vec2 texture_uv;out vec3 vposition;
                void main(){gl_Position=mvp*vec4(position,1);texture_uv=uv;vposition=position;}
            ''',fragment_shader='''#version 330
                uniform sampler2D albedo;uniform bool uv_pass;in vec2 texture_uv;in vec3 vposition;
                layout(location=0)out vec4 appearance;layout(location=1)out vec4 world_position;
                void main(){appearance=vec4(texture(albedo,texture_uv).rgb,1);world_position=uv_pass?vec4(texture_uv,0,1):vec4(vposition,1);}
            ''')
            self.program['uv_pass']=uv_pass
            image=mesh.visual.material.baseColorTexture.convert('RGB')
            self.texture=self.ctx.texture(image.size,3,np.asarray(image)[::-1].copy().tobytes())
            self.texture.filter=(moderngl.LINEAR,moderngl.LINEAR);self.program['albedo']=0
            vertices=np.column_stack([mesh.vertices,mesh.visual.uv]).astype('f4')
            self.buffer=self.ctx.buffer(vertices.tobytes());layout='3f 2f';attributes=('position','uv')
        else:
            self.setup_vertex_colors(mesh)
            layout='3f 3f';attributes=('position','color')
        self.indices=self.ctx.buffer(np.asarray(mesh.faces,dtype='i4').tobytes())
        self.vao=self.ctx.vertex_array(self.program,[(self.buffer,layout,*attributes)],self.indices)
        self.frames={}

    def setup_normal_clay(self,mesh):
        image=mesh.visual.material.normalTexture
        if image is None:raise ValueError('A normal texture is required for detail rendering.')
        self.program=self.ctx.program(vertex_shader='''#version 330
            uniform mat4 mvp;in vec3 position;in vec3 normal;in vec2 uv;in vec4 tangent;
            out vec3 n;out vec4 t;out vec2 vuv;out vec3 vposition;
            void main(){gl_Position=mvp*vec4(position,1);n=normal;t=tangent;vuv=uv;vposition=position;}
        ''',fragment_shader='''#version 330
            uniform mat3 normal_to_view;uniform sampler2D detail;
            in vec3 n;in vec4 t;in vec2 vuv;in vec3 vposition;
            layout(location=0)out vec4 appearance;layout(location=1)out vec4 world_position;
            void main(){vec3 N=normalize(n);vec3 T=normalize(t.xyz-N*dot(N,t.xyz));
                vec3 B=cross(N,T)*t.w;vec3 d=normalize(texture(detail,vuv).rgb*2-1);
                vec3 normal=normal_to_view*normalize(T*d.x+B*d.y+N*d.z);
                float light=0.25+0.55*max(dot(normal,normalize(vec3(1,2,3))),0)+0.2*max(dot(normal,normalize(vec3(-2,-1,1))),0);
                appearance=vec4(vec3(.72,.79,.88)*light,1);world_position=vec4(vposition,1);}
        ''')
        image=image.convert('RGB');self.texture=self.ctx.texture(image.size,3,np.asarray(image)[::-1].copy().tobytes())
        self.texture.filter=(moderngl.LINEAR,moderngl.LINEAR);self.program['detail']=0
        vertices=np.column_stack([mesh.vertices,mesh.vertex_normals,mesh.visual.uv,mesh.vertex_attributes['_TANGENT']]).astype('f4')
        self.buffer=self.ctx.buffer(vertices.tobytes())

    def setup_normals(self,mesh):
        self.program=self.ctx.program(vertex_shader='''#version 330
            uniform mat4 mvp;in vec3 position;in vec3 normal;
            out vec3 vnormal;out vec3 vposition;
            void main(){gl_Position=mvp*vec4(position,1);vnormal=normal;vposition=position;}
        ''',fragment_shader='''#version 330
            in vec3 vnormal;in vec3 vposition;
            layout(location=0)out vec4 appearance;layout(location=1)out vec4 world_position;
            void main(){appearance=vec4(normalize(vnormal),1);world_position=vec4(vposition,1);}
        ''')
        self.buffer=self.ctx.buffer(np.column_stack([mesh.vertices,mesh.vertex_normals]).astype('f4').tobytes())

    def setup_clay(self,mesh):
        self.program=self.ctx.program(vertex_shader='''#version 330
            uniform mat4 mvp;in vec3 position;in vec3 normal;
            out vec3 vnormal;out vec3 vposition;
            void main(){gl_Position=mvp*vec4(position,1);vnormal=normal;vposition=position;}
        ''',fragment_shader='''#version 330
            uniform mat3 normal_to_view;in vec3 vnormal;in vec3 vposition;
            layout(location=0)out vec4 appearance;layout(location=1)out vec4 world_position;
            void main(){vec3 n=normal_to_view*(vnormal/max(length(vnormal),0.000001));
                float light=0.25+0.55*max(dot(n,normalize(vec3(1,2,3))),0)+0.2*max(dot(n,normalize(vec3(-2,-1,1))),0);
                appearance=vec4(vec3(0.72,0.79,0.88)*light,1);world_position=vec4(vposition,1);}
        ''')
        self.buffer=self.ctx.buffer(np.column_stack([mesh.vertices,mesh.vertex_normals]).astype('f4').tobytes())

    def setup_vertex_colors(self,mesh):
        self.program=self.ctx.program(vertex_shader='''#version 330
            uniform mat4 mvp;
            in vec3 position; in vec3 color; in vec3 normal;
            out vec3 vcolor; out vec3 vnormal; out vec3 vposition;
            void main(){gl_Position=mvp*vec4(position,1);vcolor=color;vnormal=normal;vposition=position;}
        ''',fragment_shader='''#version 330
            in vec3 vcolor; in vec3 vnormal; in vec3 vposition;
            layout(location=0) out vec4 appearance;
            layout(location=1) out vec4 world_position;
            void main(){appearance=vec4(vcolor,1);world_position=vec4(vposition,1);}
        ''')
        colors=np.asarray(mesh.visual.vertex_colors[:,:3],dtype=np.float32)/255
        vertices=np.column_stack([mesh.vertices,colors,mesh.vertex_normals]).astype('f4')
        # The compiler removes normals because this pass intentionally renders unlit colors.
        self.buffer=self.ctx.buffer(vertices[:,:6].copy().tobytes())

    def frame(self,resolution):
        if resolution not in self.frames:
            textures=[self.ctx.texture((resolution,resolution),4,dtype='f4') for _ in range(2)]
            self.frames[resolution]=self.ctx.framebuffer(textures,self.ctx.depth_renderbuffer((resolution,resolution)))
        return self.frames[resolution]

    def render(self,matrix,resolution=128,positions=False):
        # A standalone GL context is thread-current. Explicitly activate this
        # renderer so comparisons cannot accidentally draw the other mesh.
        with self.ctx:return self._render_current(matrix,resolution,positions)

    def _render_current(self,matrix,resolution,positions):
        frame=self.frame(resolution);frame.use();frame.clear(0,0,0,0,depth=1)
        self.ctx.enable(moderngl.DEPTH_TEST)
        if self.texture is not None:self.texture.use(0)
        if 'normal_to_view' in self.program:
            rotation=np.array(matrix[:3,:3],dtype=float)
            rotation[2]*=-1
            rotation/=np.linalg.norm(rotation,axis=1,keepdims=True)
            self.program['normal_to_view'].write(np.asarray(rotation.T,dtype='f4').tobytes())
        self.program['mvp'].write(np.asarray(matrix.T,dtype='f4').tobytes())
        try:
            if self.depth_prepass:
                self.ctx.enable(moderngl.CULL_FACE)
                self.vao.render()
                self.ctx.depth_func='=='
                frame.depth_mask=False
            self.vao.render()
        finally:
            if self.depth_prepass:
                frame.depth_mask=True
                self.ctx.depth_func='<'
                self.ctx.disable(moderngl.CULL_FACE)
        index=1 if positions else 0
        return np.frombuffer(frame.color_attachments[index].read(),dtype='f4').reshape(resolution,resolution,4)[::-1].copy()

    def close(self):
        with self.ctx:
            for frame in self.frames.values():
                for texture in frame.color_attachments:texture.release()
                frame.depth_attachment.release();frame.release()
            self.vao.release();self.indices.release();self.buffer.release();self.program.release()
            if self.texture is not None:self.texture.release()
        self.ctx.release()


def fit_reference_camera(mesh,reference,resolution=96,color_weight=.25,azimuth_hint=None,landmarks=None,edge_weight=0,retry_profile=False):
    if not np.isfinite(edge_weight) or edge_weight<0:raise ValueError('Edge weight must be finite and nonnegative.')
    renderer=SurfaceRenderer(mesh)
    ref=np.asarray(reference.resize((resolution,resolution),Image.Resampling.LANCZOS),dtype=float)/255
    mask=ref[:,:,3]>.5
    edge_renderer=None;edge_evidence=None
    if edge_weight:
        from app.edge_alignment import InteriorEdgeEvidence
        edge_evidence=InteriorEdgeEvidence(ref)
        if edge_evidence.available:edge_renderer=SurfaceRenderer(mesh,normal_pass=True)
    center=mesh.bounds.mean(axis=0)
    extent=float(mesh.extents.max())
    bounds=[(0,360),(-15,55),(extent*1.1,extent*3.2),(-extent*.18,extent*.18),(-extent*.18,extent*.18)]
    if azimuth_hint is not None:bounds[0]=(azimuth_hint-12,azimuth_hint+12)
    def score(parameters,details=False):
        matrix,_,_=camera_matrices(parameters,center)
        rendered=renderer.render(matrix,resolution)
        predicted=rendered[:,:,3]>.5
        intersection=mask&predicted;union=mask|predicted
        iou=float(intersection.sum()/max(1,union.sum()))
        color=float(np.abs(rendered[:,:,:3][intersection]-ref[:,:,:3][intersection]).mean()) if intersection.any() else 1
        cost=(1-iou)*(1-color_weight)+color*color_weight
        if edge_renderer is not None:
            edge_cost,_=edge_evidence.score(edge_renderer.render(matrix,resolution))
            cost+=edge_weight*edge_cost
        if landmarks is not None:
            points,pixels=landmarks;clip=np.column_stack([points,np.ones(len(points))])@matrix.T
            projected=clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5
            cost+=4*float(np.linalg.norm(projected-np.asarray(pixels)/np.array(reference.size),axis=1).mean())
        return (cost,iou,color) if details else cost
    try:
        candidates=[]
        azimuths=range(0,360,15) if azimuth_hint is None else (azimuth_hint-10,azimuth_hint,azimuth_hint+10)
        for azimuth in azimuths:
            for elevation in (-10,10,30,50):
                for distance in (extent*1.15,extent*1.55,extent*2.1):
                    parameters=[azimuth,elevation,distance,0,0]
                    candidates.append((score(parameters),parameters))
        best=sorted(candidates,key=lambda p:p[0])[:5]
        for _,parameters in best.copy():
            result=minimize(score,parameters,method='Powell',bounds=bounds,options={'maxiter':8,'maxfev':450,'xtol':.005,'ftol':.0003})
            best.append((float(result.fun),result.x.tolist()))
        _,parameters=min(best,key=lambda p:p[0])
        cost,iou,color=score(parameters,True)
        # Silhouettes can have a second minimum below the horizon.
        # Probe centered profiles before accepting a tilted projection.
        if retry_profile and azimuth_hint is not None and abs(parameters[0]-azimuth_hint)>5 and parameters[1]<0:
            for elevation in (4,9,14):
                seed=[azimuth_hint,elevation,parameters[2],0,parameters[4]]
                trial=minimize(score,seed,method='Powell',bounds=bounds,options={'maxiter':8,'maxfev':450,'xtol':.005,'ftol':.0003})
                if trial.fun<cost-.008 and abs(trial.x[0]-azimuth_hint)<5:
                    parameters=trial.x.tolist()
                    cost,iou,color=score(parameters,True)
        matrix,eye,target=camera_matrices(parameters,center)
        camera={'fit_version':'grid-v2' if azimuth_hint is None else 'canonical-view-v1','azimuth_hint':azimuth_hint,
                'parameters':list(parameters),'center':center.tolist(),'position':eye.tolist(),'target':target.tolist(),'fov':40,
                'silhouette_iou':round(iou,4),'coarse_color_error':round(color,4),'fit_cost':round(cost,4),'projection_enabled':iou>=.55}
        if edge_weight:
            edge_cost,edge_pixels=edge_evidence.score(edge_renderer.render(matrix,resolution)) if edge_renderer is not None else (.08,0)
            camera['edge_alignment']={'weight':edge_weight,'available':edge_renderer is not None,'distance':edge_cost,'pixels':edge_pixels,
                                      'limitation':'Geometric normal boundaries versus image lines; not semantic correspondences or a camera ground truth.'}
        if landmarks is not None:
            points,pixels=landmarks;clip=np.column_stack([points,np.ones(len(points))])@matrix.T
            projected=(clip[:,:2]/clip[:,3:4]*np.array([.5,-.5])+.5)*np.array(reference.size)
            camera.update(fit_version='canonical-landmark-v1',landmark_error_pixels=float(np.linalg.norm(projected-pixels,axis=1).mean()))
        return camera,matrix
    finally:
        if edge_renderer is not None:edge_renderer.close()
        renderer.close()


def rasterize_uv(mesh,indices,uvs,vmapping,resolution,record_faces=False):
    context=moderngl.create_standalone_context()
    resources=[]
    try:
        program=context.program(vertex_shader='''#version 330
            in vec2 uv; in vec3 position; in vec3 normal; in float part;
            out vec3 surface_position; out vec3 surface_normal; out float surface_part;
            void main(){gl_Position=vec4(uv*2-1,0,1);surface_position=position;surface_normal=normal;surface_part=part;}
        ''',fragment_shader='''#version 330
            uniform bool record_faces;
            in vec3 surface_position;in vec3 surface_normal;in float surface_part;
            layout(location=0)out vec4 positions;layout(location=1)out vec4 normals;
            void main(){positions=vec4(surface_position,surface_part+1);normals=vec4(surface_normal,record_faces?float(gl_PrimitiveID+1):1.0);}
        ''');resources.append(program)
        program['record_faces']=record_faces
        part_ids=np.asarray(mesh.vertex_attributes.get('_PART_ID',np.zeros(len(mesh.vertices))),dtype=float).reshape(-1)
        if len(part_ids)!=len(mesh.vertices) or not np.isfinite(part_ids).all() or np.any(part_ids<0) or np.any(part_ids!=np.rint(part_ids)):
            raise ValueError('Invalid surface part IDs.')
        if np.any(np.ptp(part_ids[np.asarray(vmapping)[indices]],axis=1)>0):raise ValueError('A UV triangle crosses part identities.')
        data=np.column_stack([uvs,mesh.vertices[vmapping],mesh.vertex_normals[vmapping],part_ids[vmapping]]).astype('f4')
        buffer=context.buffer(data.tobytes());ibo=context.buffer(np.asarray(indices,dtype='i4').tobytes());resources.extend([buffer,ibo])
        vao=context.vertex_array(program,[(buffer,'2f 3f 3f 1f','uv','position','normal','part')],ibo);resources.append(vao)
        textures=[context.texture((resolution,resolution),4,dtype='f4') for _ in range(2)];resources.extend(textures)
        frame=context.framebuffer(textures);resources.append(frame);frame.use();frame.clear();vao.render()
        return tuple(np.frombuffer(t.read(),dtype='f4').reshape(resolution,resolution,4).copy() for t in textures)
    finally:
        for resource in reversed(resources):resource.release()
        context.release()


class TextureBaker:
    def __init__(self,source,reference,color_sampler,resolution=1024,projection_strength=.95,calibration=None):
        self.source=source;self.reference=np.asarray(reference,dtype=np.float32)/255
        self.color_sampler=color_sampler;self.resolution=resolution;self.projection_strength=projection_strength
        self.normal_maps=False
        self.local_paint_completion=False
        # Color anchors and silhouette drive calibration; no claim of geometric ground truth.
        coarse=source.simplify_quadric_decimation(face_count=8000) if len(source.faces)>8000 else source
        from scipy.spatial import cKDTree
        nearest=cKDTree(source.vertices).query(coarse.vertices)[1]
        coarse.visual.vertex_colors=source.visual.vertex_colors[nearest]
        self.camera,self.matrix=calibration if calibration is not None else fit_reference_camera(coarse,reference)
        renderer=SurfaceRenderer(source)
        try:self.visible_surface=renderer.render(self.matrix,512,positions=True)
        finally:renderer.close()
        self.last_stats={}

    def __call__(self,mesh,filename,folder):
        level=0 if filename=='model.glb' else int(filename.split('lod')[1].split('.')[0])
        resolution=self.resolution if getattr(self,'full_lod_texture',False) else max(256,self.resolution//(2**level))
        atlas=xatlas.Atlas();atlas.add_mesh(np.asarray(mesh.vertices,dtype='f4'),np.asarray(mesh.faces,dtype='u4'))
        options=xatlas.PackOptions();options.resolution=resolution;options.padding=4;options.bilinear=True
        atlas.generate(pack_options=options)
        vmapping,indices,uvs=atlas[0]
        repaired_uv=0
        if self.normal_maps:
            from .normal_maps import repair_uv_triangles
            vmapping,indices,uvs,repaired_uv=repair_uv_triangles(mesh,vmapping,indices,uvs,resolution)
        positions,normals=rasterize_uv(mesh,indices,uvs,vmapping,resolution,record_faces=self.local_paint_completion)
        # Visibility must match the exported LOD, not the dense reconstruction.
        # Otherwise legitimate decimation deviations become false occlusions.
        renderer=SurfaceRenderer(mesh)
        try:self.visible_surface=renderer.render(self.matrix,512,positions=True)
        finally:renderer.close()
        occupied=positions[:,:,3]>.5
        points=positions[occupied,:3];surface_normals=normals[occupied,:3]
        surface_normals=np.nan_to_num(surface_normals,nan=0,posinf=0,neginf=0)
        surface_normals/=np.maximum(np.linalg.norm(surface_normals,axis=1,keepdims=True),1e-8)
        part_ids=np.rint(positions[occupied,3]-1).astype(int)
        if hasattr(self.color_sampler,'sample_surface_parts'):
            colors=np.clip(self.color_sampler.sample_surface_parts(points,surface_normals,part_ids),0,1)
        else:
            colors=np.clip(self.color_sampler.sample_surface(points,surface_normals)
                           if hasattr(self.color_sampler,'sample_surface') else self.color_sampler(points),0,1)
        if not np.isfinite(colors).all():
            raise ValueError('A avaliação de cores produziu valores inválidos; o modelo não foi exportado.')
        projected,weights=self.project(points,surface_normals)
        colors=colors*(1-weights[:,None])+projected*weights[:,None]
        completion_report=None
        if self.local_paint_completion:
            from .local_paint import complete_local_paint
            if not hasattr(self.color_sampler,'last_observed'):raise ValueError('Local completion requires recorded surface observations.')
            observed=self.color_sampler.last_observed|(weights>.1)
            protected=getattr(self.color_sampler,'last_protected',np.zeros(len(points),bool))
            surface=trimesh.Trimesh(mesh.vertices[vmapping],indices,process=False)
            if '_PART_ID' in mesh.vertex_attributes:surface.vertex_attributes['_PART_ID']=np.asarray(mesh.vertex_attributes['_PART_ID'])[vmapping]
            proposals,filled,completion_report=complete_local_paint(surface,points,surface_normals,colors,observed,np.rint(normals[occupied,3]-1).astype(int))
            prior=np.array([.65,.42,.22]);eligible=(~observed)&(~protected)&(np.max(np.abs(colors-prior),axis=1)<1e-6)
            selected=filled&eligible;colors[selected]=proposals[selected]
            completion_report.update(applied_texels=int(selected.sum()),applied_fraction=float(selected.mean()),protected_texels=int(protected.sum()))
            diagnostic=np.tile([.22,.25,.3],(len(points),1));diagnostic[observed]=[.15,.65,.35];diagnostic[selected]=[.7,.2,.95]
            self.color_sampler.last_diagnostics['paint-completion']=diagnostic
        owner=getattr(self,'frontal_owner',None)
        if owner is not None:
            # The baker uses Z-up coordinates until export.
            colors=owner(points[:,[0,2,1]]*[1,1,-1],colors)
        wheels=getattr(self,'wheel_atlas',None)
        if wheels is not None:
            colors=wheels(points[:,[0,2,1]]*[1,1,-1],colors)
        from .paint_origin import capture
        self.paint_origin=capture(self.color_sampler,colors,weights,occupied)
        pixels=np.zeros((resolution,resolution,3),dtype=np.float32);pixels[occupied]=colors
        # Fill a small gutter around UV islands to avoid dark seams under filtering.
        distance,nearest=distance_transform_edt(~occupied,return_indices=True)
        gutter=(~occupied)&(distance<=8);pixels[gutter]=pixels[nearest[0][gutter],nearest[1][gutter]]
        texture=Image.fromarray(np.uint8(np.clip(pixels[::-1],0,1)*255))
        texture_name=filename.replace('.glb','-texture.png');texture.save(folder/texture_name)
        material=trimesh.visual.material.PBRMaterial(name='ReferenceColor',baseColorTexture=texture,roughnessFactor=1.0,metallicFactor=0.0)
        result=trimesh.Trimesh(vertices=mesh.vertices[vmapping],faces=indices,process=False)
        result.visual=trimesh.visual.TextureVisuals(uv=uvs,material=material)
        if '_PART_ID' in mesh.vertex_attributes:result.vertex_attributes['_PART_ID']=np.asarray(mesh.vertex_attributes['_PART_ID'])[vmapping]
        normal_stats=None;normal_baseline=None
        if self.normal_maps:
            from .normal_maps import bake_normal_map
            result.vertex_normals=mesh.vertex_normals[vmapping]
            result,normal_texture,normal_stats=bake_normal_map(self.source,result,resolution)
            normal_name=filename.replace('.glb','-normal.png');normal_texture.save(folder/normal_name)
            result.visual.material.normalTexture=normal_texture
            normal_stats['texture']=normal_name
            normal_stats['repaired_uv_triangles']=repaired_uv
            if filename=='model.glb':
                from .normal_maps import export_normal_glb
                baseline=result.copy(include_cache=True);baseline.visual.material=result.visual.material.copy();baseline.visual.material.normalTexture=None
                path=folder/'diagnostics/normal-transfer/baseline.glb';path.parent.mkdir(parents=True,exist_ok=True)
                export_normal_glb(baseline,path);normal_baseline='diagnostics/normal-transfer/baseline.glb'
        diagnostic_files={}
        if normal_baseline:diagnostic_files['normal-baseline']=normal_baseline
        for label,values in getattr(self.color_sampler,'last_diagnostics',{}).items():
            diagnostic=np.zeros_like(pixels);diagnostic[occupied]=values
            diagnostic[gutter]=diagnostic[nearest[0][gutter],nearest[1][gutter]]
            diagnostic_image=Image.fromarray(np.uint8(np.clip(diagnostic[::-1],0,1)*255))
            diagnostic_dir=folder/'diagnostics';diagnostic_dir.mkdir(exist_ok=True)
            diagnostic_image.save(diagnostic_dir/f'{filename[:-4]}-{label}.png')
            if filename=='model.glb':
                diagnostic_mesh=result.copy(include_cache=True);diagnostic_mesh.visual=trimesh.visual.TextureVisuals(uv=result.visual.uv.copy(),
                    material=trimesh.visual.material.PBRMaterial(baseColorTexture=diagnostic_image,roughnessFactor=1,metallicFactor=0))
                path=diagnostic_dir/f'{label}.glb';diagnostic_mesh.export(path,include_normals=True)
                diagnostic_files[label]='diagnostics/'+path.name
        self.last_stats={'texture':texture_name,'resolution':resolution,'projected_texel_fraction':round(float((weights>.1).mean()),4),
                         'uv_vertices':len(result.vertices),'camera_fit':self.camera,'appearance_revision':'uv-lod-angle-v3'}
        if diagnostic_files:self.last_stats['diagnostic_models']=diagnostic_files
        if normal_stats:self.last_stats['normal_map']=normal_stats
        if completion_report:self.last_stats['paint_completion']=completion_report
        return result

    def project(self,points,normals):
        homogeneous=np.column_stack([points,np.ones(len(points))])
        clip=homogeneous@self.matrix.T;ndc=clip[:,:3]/clip[:,3:4]
        u=ndc[:,0]*.5+.5;v=.5-ndc[:,1]*.5
        inside=(u>=0)&(u<=1)&(v>=0)&(v<=1)&(clip[:,3]>0)
        coordinates=np.array([v*(self.reference.shape[0]-1),u*(self.reference.shape[1]-1)])
        projected=np.column_stack([map_coordinates(self.reference[:,:,c],coordinates,order=1,mode='nearest') for c in range(3)])
        alpha=map_coordinates(self.reference[:,:,3],coordinates,order=1,mode='constant',cval=0)
        depth_coordinates=np.array([v*511,u*511])
        visible=np.column_stack([map_coordinates(self.visible_surface[:,:,c],depth_coordinates,order=0,mode='nearest') for c in range(3)])
        valid_depth=map_coordinates(self.visible_surface[:,:,3],depth_coordinates,order=0,mode='nearest')>.5
        eye=np.array(self.camera['position']);direction=eye-points;direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-8)
        facing=np.sum(normals*direction,axis=1)
        # Visibility already rejects hidden surfaces. Keep full reference detail
        # on observed slanted panels; fade only close to grazing incidence.
        angle=np.clip((facing-.05)/.25,0,1)
        tolerance=float(self.source.extents.max())*.015
        occlusion=np.linalg.norm(visible-points,axis=1)<tolerance
        weight=inside*valid_depth*occlusion*angle*np.clip((alpha-.7)/.25,0,1)*self.projection_strength
        if not self.camera['projection_enabled']:weight[:]=0
        return projected,np.asarray(weight,dtype=np.float32)
