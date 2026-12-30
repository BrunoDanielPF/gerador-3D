"""Mesh reduction and engine-neutral GLB packaging; no AI dependencies here."""
import json
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree


def package_asset(folder):
    metadata_path=folder/'metadata.json'
    faithful=metadata_path.exists() and json.loads(metadata_path.read_text(encoding='utf-8')).get('export_mode')=='faithful'
    with zipfile.ZipFile(folder/"godot-asset.zip","w",zipfile.ZIP_DEFLATED) as archive:
        for path in folder.iterdir():
            if faithful and path.name in {f'model-lod{i}{suffix}' for i in (1,2) for suffix in ('.glb','-texture.png','-normal.png')}:continue
            if path.is_file() and (path.name in ("motion_body.gd","motion-0.tscn","motion-1.tscn","motion-2.tscn") or path.suffix == ".glb" or path.name.endswith(('-texture.png','-normal.png')) or (path.name.startswith('reference-') and path.suffix=='.png') or path.name in ("metadata.json","GODOT.md","model.tscn","godot_vertex_colors.gd","reference.png","quality-report.json","head-alignment.json","parts.json","process.json")):
                archive.write(path,path.name)
        for name in ('diagnostics','process'):
            diagnostics=folder/name
            if diagnostics.exists():
                for path in diagnostics.rglob('*'):
                    if path.is_file() and path.suffix in ('.glb','.png','.jpg','.jpeg','.json'):archive.write(path,path.relative_to(folder))
        for name in ('prepared-sheet.png','references.json'):
            path=folder/'references'/name
            if path.is_file():archive.write(path,path.relative_to(folder))


def simplify_colored(source, triangles,reducer=None):
    if source.is_watertight and source.is_winding_consistent:
        from app.solid_lod import closed_body_lod
        reduced,report=closed_body_lod(source,triangles,reducer=reducer)
        reduced.metadata['reduction_validation']=report
    else:
        if reducer:raise ValueError('Thin-part reduction requires a closed oriented source.')
        reduced=source.copy() if len(source.faces)<=triangles else source.simplify_quadric_decimation(face_count=triangles)
        reduced.metadata['reduction_validation']={'after_closed':False,'reason':'Source is not closed and oriented; no speculative repair.'}
    if source.visual.kind == "vertex":
        indices = cKDTree(source.vertices).query(reduced.vertices)[1]
        reduced.visual.vertex_colors = source.visual.vertex_colors[indices]
    return reduced


def godot_transform(mesh,size_m):
    # TripoSR uses Z-up; glTF and Godot use Y-up.
    rotation=trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0])
    rotated=trimesh.transform_points(mesh.vertices,rotation)
    extent=float(np.ptp(rotated,axis=0).max())
    if not np.isfinite(extent) or extent < 1e-6:
        raise ValueError("A reconstrução não produziu geometria válida.")
    scaled=rotated*(size_m/extent)
    bounds=np.array([scaled.min(axis=0),scaled.max(axis=0)])
    transform=rotation.copy();transform[:3,:3]*=size_m/extent
    transform[:3,3]=[-bounds[:,0].mean(),-bounds[0,1],-bounds[:,2].mean()]
    return transform


def normalize_for_godot(mesh, size_m):
    mesh=mesh.copy();mesh.apply_transform(godot_transform(mesh,size_m))
    return mesh


def collision_hull(source):
    original=source.convex_hull
    if len(original.faces)<=128:return original
    points=np.asarray(original.vertices)
    chosen=[int(np.argmax(np.linalg.norm(points-points.mean(axis=0),axis=1)))]
    distance=np.full(len(points),np.inf)
    for _ in range(min(64,len(points))-1):
        distance=np.minimum(distance,np.sum((points-points[chosen[-1]])**2,axis=1))
        distance[chosen]=-1
        chosen.append(int(np.argmax(distance)))
    hull=trimesh.convex.convex_hull(points[chosen])
    center=hull.vertices.mean(axis=0)
    normals=hull.face_normals
    support=np.einsum('ij,ij->i',hull.triangles_center-center,normals)
    scale=max(1.0,float(np.max(((points-center)@normals.T)/np.maximum(support,1e-8))))
    hull.apply_translation(-center);hull.apply_scale(scale*1.00001);hull.apply_translation(center)
    return hull


def export_asset(source, folder: Path, budget: int, size_m: float, flat: bool, settings=None, appearance=None,lod_builder=None,notify=lambda p,m:None):
    mode=(settings or {}).get('export_mode','faithful')
    if mode not in ('faithful','game'):raise ValueError('Modo de exportação inválido.')
    faithful=mode=='faithful'
    topology_mode=(settings or {}).get('preserve_topology',False)
    if topology_mode and (faithful or lod_builder or settings.get('regular_wheels') or settings.get('preserve_thin_parts')):
        raise ValueError('Preservar topologia exige redução de jogos sem outros redutores.')
    if faithful and (flat or lod_builder or (settings or {}).get('preserve_thin_parts')):
        raise ValueError('Faces marcadas, redução e substituição de rodas exigem otimização explícita para jogos.')
    if flat and getattr(appearance,'normal_maps',False):
        raise ValueError('Preservar relevo exige normais suaves; desative Faces marcadas.')
    folder.mkdir(parents=True, exist_ok=True)
    source=source.copy()
    source.fix_normals()
    transform=godot_transform(source,size_m)
    normalized=getattr(appearance,'regional_master',source).copy()
    normalized.apply_transform(transform)
    normalized.export(folder/'model-high.glb',file_type='glb',include_normals=True)
    if topology_mode:
        from .collapsed_faces import closed_reduction_source
        reduction_source, collapsed_count = closed_reduction_source(source)
        if collapsed_count:
            notify(80, f'{collapsed_count} faces sem área excluídas apenas da cópia para redução.')
    thin_reducer=None
    if not faithful and (settings or {}).get('preserve_thin_parts') and not lod_builder:
        from .thin_parts import ThicknessReducer
        notify(80,'Medindo espessura e protegendo regiões finas na redução…')
        thin_reducer=ThicknessReducer(source)
    lods = [];collision_source=normalized
    diagonals=None
    targets=(len(source.faces),) if faithful else (budget,max(100,budget//2),max(100,budget//4))
    for index, target in enumerate(targets):
        notify(81+index*4,f'Preparando geometria e textura do nível {index}…')
        if topology_mode:
            from .topology_lod import reduce_closed
            mesh=reduce_closed(reduction_source,target)
            if source.visual.kind=='vertex':
                mesh.visual.vertex_colors=source.visual.vertex_colors[cKDTree(source.vertices).query(mesh.vertices)[1]]
            mesh.metadata['reduction_validation']=dict(method='topology-preserving quadrics',after_closed=True,
                removed_collapsed_faces=collapsed_count,
                components=int(mesh.body_count),euler=int(mesh.euler_number),after_triangles=len(mesh.faces))
        else:
            mesh = source.copy() if faithful else (lod_builder(source,target,index) if lod_builder else simplify_colored(source, target,reducer=thin_reducer))
        reduction_validation=mesh.metadata.get('reduction_validation')
        name = "model.glb" if index == 0 else f"model-lod{index}.glb"
        if appearance is not None:
            mesh=appearance(mesh,name,folder)
            if getattr(appearance,'depth_transfer',None) is not None:
                appearance.last_stats['portrait_depth']=appearance.depth_transfer(mesh)
        if faithful and len(mesh.faces)!=len(source.faces):
            raise ValueError('A pintura alterou a contagem de faces da malha densa.')
        mesh.apply_transform(transform)
        if getattr(appearance,'head_zones',None):
            from .head_zones import apply_zones
            details=apply_zones(mesh,appearance.head_zones)
            appearance.last_stats['head_details']=details
            if any(details.get(k,{}).get('applied') for k in ('seams','materials','surface')):
                mesh.visual.material.baseColorTexture.save(folder/name.replace('.glb','-texture.png'))
        origin=getattr(appearance,'paint_origin',None)
        if origin is not None:
            from .paint_origin import before_projection,record as record_origin
            origin=before_projection(origin,mesh.visual.material.baseColorTexture)
        if getattr(appearance,'projection_inputs',None):
            from .regional_projection import select_projection
            report=select_projection(mesh,*appearance.projection_inputs)
            appearance.last_stats['regional_projection']=report
            if report['applied']:
                mesh.visual.material.baseColorTexture.save(folder/name.replace('.glb','-texture.png'))
        if origin is not None:
            projected=np.array(mesh.visual.material.baseColorTexture)
        if (settings or {}).get('part_geometry') and appearance is not None:
            from .paint_guard import guarded_fit
            appearance.last_stats['part_geometry']=guarded_fit(mesh,getattr(appearance,'head_zones',None),getattr(appearance,'projection_inputs',None))
        if (settings or {}).get('body_seams') and appearance is not None:
            from .body_seams import repair
            inputs=getattr(appearance,'projection_inputs',None)
            seams=repair(mesh,*inputs) if inputs else dict(applied=False,reason="missing evidence")
            appearance.last_stats['body_seams']=seams
            if seams['applied']:
                mesh.visual.material.baseColorTexture.save(folder/name.replace('.glb','-texture.png'))
        if (settings or {}).get('diagonal_views') and appearance is not None:
            from .diagonal_views import diagnose, refine
            inputs=getattr(appearance,'projection_inputs',None)
            if inputs and index==0:
                diagonals=diagnose(mesh,inputs[0])
            result=refine(mesh,*inputs,diagonals) if inputs and diagonals else dict(applied=False,reason="missing evidence")
            appearance.last_stats['diagonal_paint']=result
            if result['applied']:
                mesh.visual.material.baseColorTexture.save(folder/name.replace('.glb','-texture.png'))
        if origin is not None:
            appearance.last_stats['paint_origin']=record_origin(folder,name[:-4],origin,projected,mesh.visual.material.baseColorTexture)
            del projected
        if '_TANGENT' in mesh.vertex_attributes:
            tangent=mesh.vertex_attributes['_TANGENT'].copy()
            tangent[:,:3]=trimesh.util.unitize(tangent[:,:3]@transform[:3,:3].T)
            mesh.vertex_attributes['_TANGENT']=tangent
        if lod_builder and index==0:collision_source=mesh.copy()
        if appearance is not None:
            for relative in appearance.last_stats.get('diagnostic_models',{}).values():
                diagnostic=next(iter(trimesh.load(folder/relative,force='scene').geometry.values()))
                diagnostic.apply_transform(transform);diagnostic.export(folder/relative)
        if flat:
            # Split corners for hard face normals while retaining vertex colors.
            mesh.unmerge_vertices()
        if '_TANGENT' in mesh.vertex_attributes:
            from .normal_maps import export_normal_glb
            export_normal_glb(mesh,folder/name)
        else:
            mesh.export(folder/name, file_type="glb", include_normals=True)
        if topology_mode:
            from .topology_lod import verify_export
            verify_export(reduction_source,folder/name,target)
        record={"file":name,"triangles":len(mesh.faces),"vertices":len(mesh.vertices),"bytes":(folder/name).stat().st_size}
        if reduction_validation:record['reduction_validation']=reduction_validation
        if appearance is not None:record.update(appearance.last_stats)
        if lod_builder:record['structure']=lod_builder.last_stats
        lods.append(record)
        notify(84+index*4,f'Nível {index} exportado: {len(mesh.faces):,} triângulos.')
    notify(96,'Calculando colisão e empacotando os arquivos para Godot…')
    hull = collision_hull(collision_source)
    # Collision is an intentionally coarse convex approximation, exported separately.
    hull.export(folder/"collision.glb")
    metadata = {"format":"glTF 2.0 / GLB", "generator":"Local image reconstruction", "up_axis":"Y", "units":"meters",
                "export_mode":mode,"mesh_reduction_applied":not faithful and any(lod['triangles']<len(source.faces) for lod in lods),"triangle_budget":None if faithful else budget,
                "size_m":size_m, "source_triangles":len(source.faces),"bounds":normalized.bounds.tolist(),"flat_shading":flat,
                "lods":lods,"collision":{"file":"collision.glb","type":"convex approximation","triangles":len(hull.faces)},
                "colors":"UV texture + visible reference projection" if appearance is not None else "vertex colors (COLOR_0), no texture atlas",
                "high_mesh":"model-high.glb", "godot_scene":"model.tscn", "rigged":False, "animations":[], "settings":settings or {}}
    if diagonals:
        metadata['diagonal_views']=diagonals
    if appearance is not None:
        camera=appearance.camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],transform)[0].tolist()
        metadata['reference_camera']=camera
    if lod_builder:metadata['high_mesh_stage']='neural source before constrained wheel replacement'
    from .godot_delivery import write_godot_delivery
    write_godot_delivery(folder)
    (folder/"metadata.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding="utf-8")
    (folder/"GODOT.md").write_text("""# Importar no Godot 4

1. Extraia o pacote na pasta de assets do seu projeto, mantendo model.glb, model.tscn e godot_vertex_colors.gd juntos. O Godot importa glTF automaticamente.
2. Arraste model.tscn para uma cena 3D ou instancie essa PackedScene pelo código. A cena prepara os materiais com cores por vértice; o GLB original permanece disponível.
3. As dimensões estão em metros, com Y para cima e a base no chão. Ajuste a rotação Y ao escolher a direção frontal do jogo.
4. model-lod1.glb e model-lod2.glb são alternativas mais leves. A seleção automática de LOD precisa ser configurada no projeto; estes arquivos não a ativam sozinhos.
5. collision.glb é uma aproximação convexa separada. Gere uma colisão convexa no editor a partir dessa malha, e adicione-a ao corpo físico correto.
6. No modo refinado, os GLBs incorporam a textura UV; os PNGs também são fornecidos separadamente. A cena fornecida ativa Vertex Color > Use As Albedo nas superfícies com cores por vértice. Ao importar diretamente um GLB colorido ou substituir seu material, confira essa opção.

O arquivo model.glb é estático. As versões animadas opcionais usam arquivos motion separados. Revise a silhueta, as costas e a topologia antes de usá-lo no jogo. A imagem única não define as partes ocultas.
Para mobile e web, comece com a versão menor e o renderizador Compatibility. O orçamento de triângulos é uma meta de redução, não garantia de desempenho do jogo inteiro.
""",encoding="utf-8")
    if faithful:
        guide=folder/'GODOT.md'
        text=guide.read_text(encoding='utf-8')
        text=text.replace('4. model-lod1.glb e model-lod2.glb são alternativas mais leves. A seleção automática de LOD precisa ser configurada no projeto; estes arquivos não a ativam sozinhos.','4. O modelo principal preserva os triângulos da reconstrução. Este modo não cria LODs reduzidos. A otimização para jogos é uma exportação opcional separada.')
        text=text.replace('Para mobile e web, comece com a versão menor e o renderizador Compatibility. O orçamento de triângulos é uma meta de redução, não garantia de desempenho do jogo inteiro.','A malha densa pode ser pesada para mobile e web. A redução exige seleção explícita do modo de otimização para jogos; ela não melhora a reconstrução neural.')
        guide.write_text(text,encoding='utf-8')
    package_asset(folder)
    return metadata
