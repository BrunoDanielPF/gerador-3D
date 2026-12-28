"""Export a multiview-conditioned shape using actual named image observations."""
import json,shutil
import numpy as np
import trimesh
from PIL import Image
from app.mesh import export_asset,godot_transform,package_asset
from app.texturing import fit_reference_camera
from app.reference_views import ReferenceSetBaker

CANONICAL_AZIMUTHS={'front':270,'left':0,'back':90,'right':180,
                     'front_left':315,'back_left':45,'back_right':135,'front_right':225}

def export_turnaround(mesh_y_up,references,folder,settings,geometry_stats,notify=lambda p,m:None,original=None):
    if settings.get('export_mode','faithful')=='faithful' and settings.get('regular_wheels'):
        raise ValueError('A malha fiel não aceita substituição geométrica de rodas; escolha otimização para jogos.')
    regional=geometry_stats.get('regional_head',{})
    portrait_game=(original is not None and settings.get('export_mode')=='game'
                   and regional.get('portrait') and regional.get('applied'))
    # Keep camera fitting and the UV atlas independent of local nose changes.
    source=(original if portrait_game else mesh_y_up).copy()
    source.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    source.visual.vertex_colors=[183,123,62,255]
    np.savez_compressed(folder/'reconstruction.npz',vertices=source.vertices,faces=source.faces,colors=source.visual.vertex_colors)
    coarse=source.simplify_quadric_decimation(face_count=8000) if len(source.faces)>8000 else source.copy()
    views={}
    roles=list(CANONICAL_AZIMUTHS) if settings.get('texture_views',4)==8 else ['front','left','back','right']
    for index,role in enumerate(roles):
        notify(60+round(index*18/len(roles)),f'Alinhando a referência {role} com a superfície…')
        image=Image.open(references/f'{role}.png').convert('RGBA')
        options={'retry_profile':True} if settings.get('wheel_atlas') and role in ('left','right') else {}
        camera,matrix=fit_reference_camera(coarse,image,color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role],**options)
        views[role]=(image,camera,matrix);image.save(folder/f'reference-{role}.png')
    views['front'][0].save(folder/'reference.png')
    alignment=None;head_report={'applied':False,'reason':'Part refinement is disabled.'}
    wheel_builder=None;wheel_report={'applied':False,'reason':'Wheel regularization is disabled.'};parts=None
    if settings.get('coherent_parts',False) or settings.get('regular_wheels',False):
        notify(78,'Detectando partes e conferindo as referências na GPU local…')
        from app.parts import detect_reference_parts
        try:
            if (folder/'parts.json').exists():parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'))
            else:parts=detect_reference_parts(references,folder/'diagnostics/parts',notify=lambda s:notify(78,s))
            (folder/'parts.json').write_text(json.dumps(parts,indent=2),encoding='utf-8')
        except (OSError,RuntimeError,ImportError) as error:
            head_report=wheel_report={'applied':False,'reason':'Part detection unavailable: '+str(error)}
        if parts and settings.get('coherent_parts',False):
            from app.head_projection import build_head_alignment
            masks=None;segmentation_report=None
            if settings.get('segmented_head',False):
                from app.parts import detect_head_accessories
                from app.region_masks import segment_head_regions,load_region_masks
                mask_folder=folder/'diagnostics/regions';mask_folder.mkdir(parents=True,exist_ok=True)
                try:
                    accessories=detect_head_accessories(references,parts,mask_folder/'accessories.json',notify=lambda s:notify(78,s))
                    segmentation_report=segment_head_regions(references,parts,mask_folder,accessories=accessories,notify=lambda s:notify(78,s))
                    masks=load_region_masks(mask_folder)
                except (OSError,RuntimeError,ImportError,ValueError) as error:
                    segmentation_report={'applied':False,'reason':'Segmentation unavailable: '+str(error)}
            region,patches,head_report=build_head_alignment(coarse,views,parts,references,notify=lambda s:notify(79,s),region_masks=(masks or {}) if settings.get('segmented_head',False) else None)
            if segmentation_report:head_report['segmentation']=segmentation_report
            if region is not None:
                alignment=(region,patches)
                if settings.get('segmented_head',False) and head_report.get('eye_projection_guard',{}).get('applied'):
                    from app.surface_anchors import analyze_head_correspondences
                    notify(79,'Conferindo correspondências dos traços na superfície 3D…')
                    head_report['surface_anchors']=analyze_head_correspondences(coarse,views,region,patches,parts,head_report,folder/'diagnostics/anchors',region_masks=masks,references=references)
                    notify(79,'Olhos, narinas e contornos conferidos em calibração cruzada; modelo preservado para revisão.')
                for role,(image,_,_) in patches.items():
                    directory=folder/'diagnostics';directory.mkdir(exist_ok=True);image.save(directory/f'head-reference-{role}.png')
        if parts and settings.get('regular_wheels',False):
            if settings['triangles']<1500:wheel_report={'applied':False,'reason':'Use at least 1,500 triangles to preserve regular wheels in all LODs.'}
            else:
                from app.vehicle_structure import make_wheel_builder
                wheel_builder,wheel_report=make_wheel_builder(source,views,parts['detections'],settings['size_m'],preserve_thin_parts=settings.get('preserve_thin_parts',False))
    wheel_paint=None;paint_report={'applied':False,'reason':'Experimental wheel painting not requested.'}
    if settings.get('wheel_paint',False) and wheel_builder and parts:
        from app.wheel_paint import segment_road_wheels
        try:
            wheel_paint,paint_report=segment_road_wheels(references,parts['detections'],folder/'diagnostics/wheel-paint',notify=lambda s:notify(79,s))
        except (OSError,RuntimeError,ImportError,ValueError) as error:
            paint_report={'applied':False,'reason':'Wheel masks unavailable: '+str(error)}
    baker=ReferenceSetBaker(source,views,settings.get('texture_resolution',1024),head_alignment=alignment,wheel_paint=wheel_paint,precise_visibility=settings.get('precise_visibility',False),local_paint_completion=settings.get('local_paint_completion',False))
    if portrait_game:
        from .portrait import transfer_to_lod
        observed=json.loads((folder/'observations.json').read_text())
        baker.regional_master=mesh_y_up.copy()
        baker.regional_master.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
        if not settings.get('normal_maps'):
            baker.depth_transfer=transfer_to_lod(original,mesh_y_up,references,observed['views'])
    if settings.get('head_details') and (folder/'observations.json').exists():
        from app.head_zones import evidence, ANGLES
        from app.rigid_parts import digest
        observed=json.loads((folder/'observations.json').read_text())
        if all(observed['sha256'].get(r)==digest(references/f'{r}.png') for r in ANGLES):
            baker.head_zones=evidence(references,observed.get('head_zones',{}))
            if settings.get('regional_projection'):
                from app.regional_projection import prepare
                baker.projection_inputs=prepare(references,dict(observed,adaptive_paint=settings.get('adaptive_paint',False)),baker.head_zones)
            if baker.head_zones:
                from app.surface_materials import features
                baker.head_zones['features']=features(baker.head_zones,observed)
    baker.full_lod_texture=settings.get('full_lod_texture',False)
    baker.frontal_owner=None
    if settings.get('frontal_owner') and (folder/'observations.json').exists():
        from app.frontal_field import frontal_field
        from app.rigid_parts import digest
        observed=json.loads((folder/'observations.json').read_text())
        if all(observed['sha256'][r]==digest(references/f'{r}.png') for r in ('front','left','right')):
            baker.frontal_owner=frontal_field(mesh_y_up,views['front'][0],observed['views'],{r:views[r][0] for r in ('front','left','right')})
    baker.wheel_atlas=None
    if settings.get('wheel_atlas') and (folder/'observations.json').exists():
        from app.region_shape import wheel_field
        from app.rigid_parts import digest
        observed=json.loads((folder/'observations.json').read_text())
        if all(observed['sha256'][r]==digest(references/f'{r}.png') for r in ('left','right')):
            baker.wheel_atlas=wheel_field(mesh_y_up,references,observed['views'],geometry_stats.get('wheel_plan') or {},settings['size_m'])
    baker.normal_maps=settings.get('normal_maps',False)
    notify(80,f'Aplicando {len(roles)} referências nas faces visíveis e preparando a exportação…')
    metadata=export_asset(source,folder,settings['triangles'],settings['size_m'],settings['flat'],settings,appearance=baker,lod_builder=wheel_builder,notify=notify)
    transform=godot_transform(source,settings['size_m']);cameras={}
    for role,(_,camera,_) in views.items():
        camera=camera.copy()
        for key in ('position','target'):camera[key]=trimesh.transform_points([camera[key]],transform)[0].tolist()
        cameras[role]=camera
    metadata.update(generator=f'{geometry_stats.get("engine","Hunyuan3D-2mv")} + {len(roles)} actual named texture references',geometry_engine=geometry_stats,
                    colors=f'UV texture from {len(roles)} observed references; unobserved surfaces use a neutral prior',
                    reference_cameras=cameras,reference_images={role:f'reference-{role}.png' for role in views},
                    input_contract='4x2-turnaround-v1',geometry_reference_count=4,texture_reference_count=len(roles),hidden_appearance_generated=False,
                    limitations=['Unobserved surfaces remain approximate','View inconsistencies can produce seams','No rig or animation'])
    metadata['wheel_atlas_applied']=baker.wheel_atlas is not None
    metadata['face_regions']=getattr(baker.frontal_owner,'regions',{})
    metadata['eye_anchor_applied']=getattr(baker.frontal_owner,'eye_anchor',False)
    metadata['frontal_owner_applied']=baker.frontal_owner is not None
    metadata.update(head_alignment=head_report,wheel_structure=wheel_report,wheel_paint=paint_report)
    if alignment:metadata['texture_reference_count']=len(set(views)|set(alignment[1]))
    quality={'head_alignment':head_report,'wheel_structure':wheel_report,'projection_quality':metadata['lods'][0].get('projection_quality'),
             'paint_completion':metadata['lods'][0].get('paint_completion'),
             'interpretation':'Automatic regional hypotheses and photometric conflicts; visual review still required.',
             'diagnostic_models':metadata['lods'][0].get('diagnostic_models',{})}
    (folder/'quality-report.json').write_text(json.dumps(quality,indent=2),encoding='utf-8')
    metadata['quality_report']='quality-report.json'
    (folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    if settings.get('head_quality_cycle',False):
        from app.head_cycle import integrate_head_cycle
        metadata=integrate_head_cycle(folder,metadata,notify)
    with (folder/'GODOT.md').open('a',encoding='utf-8') as f:
        f.write(f'\n\nModo multivista: quatro imagens reais condicionam a forma; {len(roles)} vistas pintam a textura. Áreas não observadas permanecem aproximadas. Marcações e projeções não garantem coerência perfeita entre vistas.\n')
    package_asset(folder)
    return metadata
